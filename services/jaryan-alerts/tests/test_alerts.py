"""
Pytest Unit Test Suite for Jaryan Alerts Engine
Covers Task T143:
- Matching: criteria matching, negative keyword/employer filtering, normalized matching
- Quiet Hours: midnight boundary calculation, Asia/Tehran timezone offset, suppression behavior
- Rate limiting, per-person deduplication, digests and honest delivery, on PostgreSQL
"""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from jaryan_common.clock import utcnow
from jaryan_common.core_client import get_core_client
from jaryan_common.matching import JobFilters, conditions, job_matches
from jaryan_common.models import Alert, AlertDelivery, CanonicalJob, DismissedJob, OutboxEvent, User, UserSettings
from jaryan_common.text import normalize, search_text
from sqlalchemy import select

from app.delivery import notifier
from app.delivery.notifier import deliver_all
from app.delivery.schedule import in_quiet_hours, last_digest
from app.matcher import match_all


def job(title, company, description="", **fields):
    empty = dict.fromkeys(
        (
            "employer_id location_city is_remote remote_mode seniority_level employment_type skills "
            "salary_min salary_max"
        ).split()
    )
    text = search_text(title, company, description)
    return SimpleNamespace(
        **{**empty, "title": title, "company": company, "search_text": text, "published_at": utcnow(), **fields}
    )


# matching --------------------------------------------------------------------------


def test_persian_text_normalizer():
    """Arabic Yeh/Kaf and outer spaces are cleaned"""
    assert normalize("  مهندس پايتون و جنگو در شركت  ") == "مهندس پایتون و جنگو در شرکت"


def test_matches_positive_criteria():
    """Job matching all query words and filter criteria passes"""
    filters = JobFilters(location_city="تهران", is_remote=True, salary_min=40000000)
    posting = job(
        "توسعه‌دهنده پایتون و جنگو",
        "اسنپ",
        "استخدام برنامه‌نویس ارشد جنگو در تهران با حقوق بالا",
        location_city="تهران",
        is_remote=True,
        salary_min=50000000,
    )
    assert job_matches(posting, "پایتون جنگو", filters)
    assert not job_matches(posting, "پایتون جاوا", filters)
    assert not job_matches(posting, "پایتون", JobFilters(salary_min=60000000))
    assert not job_matches(posting, "پایتون", JobFilters(location_city=["شیراز"]))


def test_negative_title_exclusion():
    filters = JobFilters(negative_titles=["کارآموز", "junior"])
    intern = job("کارآموز پایتون", "دیجی‌کالا", "فرصت کارآموزی پایتون و لینوکس")
    assert not job_matches(intern, "پایتون", filters)
    assert job_matches(job("پایتون", "دیجی‌کالا"), "پایتون", filters)


def test_negative_employer_exclusion():
    filters = JobFilters(negative_employers=["شرکت نمونه نامناسب"])
    excluded = job("Senior React Developer", "شرکت نمونه نامناسب", "Fast-paced team in Tehran")
    assert not job_matches(excluded, "React", filters)


async def test_memory_and_database_decide_alike(session, add_job):
    """An alert must match exactly the jobs that a search with the same words and filters finds."""
    stored = [
        await add_job("توسعه‌دهنده پايتون", skills=["Python"], salary_min=300, salary_max=500, remote_mode="remote"),
        await add_job("Java Developer", company=None, location_city="شیراز", skills=["Java"]),
        await add_job("JavaScript 100% Lead", skills=["JavaScript"], seniority_level="lead", salary_min=100),
    ]
    asked = [
        ("پایتون", JobFilters()),
        ("java", JobFilters()),
        ("100%", JobFilters()),
        (None, JobFilters(skills=["java"])),
        (None, JobFilters(salary_min=400)),
        (None, JobFilters(salary_max=200)),
        (None, JobFilters(location_city=["شيراز"])),
        (None, JobFilters(company="example")),
        (None, JobFilters(negative_employers=["example"])),
        (None, JobFilters(negative_titles=["lead"])),
        (None, JobFilters(remote_mode=["remote"])),
        (None, JobFilters(seniority_level=["lead", "senior"])),
        (None, JobFilters(posted_within="24h")),
    ]
    for query, filters in asked:
        rows = await session.execute(select(CanonicalJob.id).where(*conditions(query, filters)))
        assert set(rows.scalars()) == {j.id for j in stored if job_matches(j, query, filters)}, (query, filters)


# quiet hours and digests -----------------------------------------------------------------


def test_quiet_hours_over_midnight_detection():
    """02:00 in Tehran is quiet with 23:00-07:30, 14:00 is not"""
    night = datetime(2026, 10, 15, 22, 30, tzinfo=UTC)
    day = datetime(2026, 10, 15, 10, 30, tzinfo=UTC)
    assert in_quiet_hours("23:00", "07:30", "Asia/Tehran", night)
    assert not in_quiet_hours("23:00", "07:30", "Asia/Tehran", day)
    assert not in_quiet_hours(None, None, "Asia/Tehran", night)


def test_quiet_hours_daytime_window():
    nap = datetime(2026, 10, 15, 10, 30, tzinfo=UTC)
    after = datetime(2026, 10, 15, 12, 30, tzinfo=UTC)
    assert in_quiet_hours("13:00", "15:00", "Asia/Tehran", nap)
    assert not in_quiet_hours("13:00", "15:00", "Asia/Tehran", after)
    assert not in_quiet_hours("13:00", "15:00", "Europe/London", nap)


def test_digest_moments():
    now = datetime(2026, 10, 15, 6, 0)  # Thursday 09:30 in Tehran
    assert last_digest("daily", "09:00", None, "Asia/Tehran", now) == datetime(2026, 10, 15, 5, 30)
    assert last_digest("daily", "10:00", None, "Asia/Tehran", now) == datetime(2026, 10, 14, 6, 30)
    assert last_digest("weekly", "09:00", "saturday", "Asia/Tehran", now) == datetime(2026, 10, 10, 5, 30)
    assert last_digest("weekly", "10:00", "thursday", "Asia/Tehran", now) == datetime(2026, 10, 8, 6, 30)


# the worker -----------------------------------------------------------------------------


@pytest.fixture
async def person(session):
    user = User(core_user_id="usr_a")
    session.add(user)
    await session.flush()
    session.add(UserSettings(user_id=user.id, quiet_hours_start=None, quiet_hours_end=None))
    await session.commit()
    return user


@pytest.fixture
def add_alert(session, person):
    async def add(query="python", **fields):
        alert = Alert(user_id=person.id, **{"name": f"alert {query}", "query": query, **fields})
        session.add(alert)
        await session.commit()
        return alert

    return add


async def deliveries(sessions):
    async with sessions() as s:
        return (await s.execute(select(AlertDelivery).order_by(AlertDelivery.created_at))).scalars().all()


async def test_a_match_is_stored_announced_and_sent(sessions, add_alert, add_job, core):
    alert = await add_alert()
    wanted = await add_job("Python Developer", salary_min=250_000_000)
    await add_job("Accountant")
    await add_job("Python Developer", status="hidden")
    await add_job("Python Developer", published_at=utcnow() - timedelta(days=40))
    assert await match_all(sessions) == 4
    assert await match_all(sessions) == 0
    async with sessions() as s:
        [event] = (await s.execute(select(OutboxEvent))).scalars().all()
    assert event.payload["type"] == "jaryan.alert.matched" and event.payload["subject"] == f"alert/{alert.id}"
    assert event.payload["data"] == {
        "alert_id": str(alert.id),
        "user_id": "usr_a",
        "job_id": str(wanted.id),
        "mode": "instant",
    }
    assert await deliver_all(sessions, get_core_client()) == 1
    assert await deliver_all(sessions, get_core_client()) == 0
    [sent] = core.sent("/notifications")
    assert sent["user_ids"] == ["usr_a"] and "Python Developer" in sent["title"]["fa"]
    assert "۲۵ میلیون تومان" in sent["body"]["fa"] and sent["link"].endswith(f"/jobs/{wanted.id}")
    assert [d.status for d in await deliveries(sessions)] == ["sent"]


async def test_two_alerts_for_one_job_tell_the_person_once(sessions, add_alert, add_job, core):
    await add_alert("python")
    await add_alert("developer")
    await add_job("Python Developer")
    await match_all(sessions)
    assert await deliver_all(sessions, get_core_client()) == 1


async def test_paused_channel_cannot_receive_a_queued_duplicate(session, sessions, add_alert, add_job, core):
    alert = await add_alert(channels=["email", "in_app"])
    listing = await add_job("Python Developer")
    await match_all(sessions)
    alert.channels = ["in_app"]
    await session.commit()
    assert await deliver_all(sessions, get_core_client()) == 1
    assert await deliver_all(sessions, get_core_client()) == 0
    result = {(d.channel, d.status) for d in await deliveries(sessions) if d.job_id == listing.id}
    assert result == {("in_app", "sent"), ("email", "failed")}
    updated = await session.get_one(CanonicalJob, listing.id)
    updated.alerts_checked_at = None
    updated.salary_min = 300_000_000
    updated.version += 1
    await session.commit()
    await match_all(sessions)
    assert await deliver_all(sessions, get_core_client()) == 0
    assert len(core.sent("/notifications")) == 1


async def test_digest_also_waits_until_quiet_hours_end(session, sessions, add_alert, add_job, core, monkeypatch):
    settings = (await session.execute(select(UserSettings))).scalar_one()
    settings.quiet_hours_start, settings.quiet_hours_end, settings.timezone = "23:00", "10:00", "UTC"
    await session.commit()
    await add_alert(frequency="daily", daily_hour="09:00", timezone="UTC")
    await add_job("Python Developer")
    await match_all(sessions)
    tomorrow = (utcnow() + timedelta(days=1)).replace(hour=9, minute=15)
    monkeypatch.setattr(notifier, "utcnow", lambda: tomorrow)
    assert await deliver_all(sessions, get_core_client()) == 0
    monkeypatch.setattr(notifier, "utcnow", lambda: tomorrow.replace(hour=10))
    assert await deliver_all(sessions, get_core_client()) == 1
    assert len(core.sent("/notifications")) == 1


async def test_hourly_cap_enforcement(sessions, add_alert, add_job, core):
    """Exceeding hourly_cap holds further deliveries back, and they go out later instead of being lost"""
    await add_alert(hourly_cap=2)
    for _ in range(3):
        await add_job("Python Developer")
    await match_all(sessions)
    assert await deliver_all(sessions, get_core_client()) == 2
    assert await deliver_all(sessions, get_core_client()) == 0
    async with sessions() as s:
        for row in (await s.execute(select(AlertDelivery).where(AlertDelivery.status == "sent"))).scalars():
            row.sent_at -= timedelta(hours=2)
        await s.commit()
    assert await deliver_all(sessions, get_core_client()) == 1


async def test_quiet_hours_hold_a_message_back(session, sessions, person, add_alert, add_job, core, monkeypatch):
    settings = (await session.execute(select(UserSettings))).scalar_one()
    settings.quiet_hours_start, settings.quiet_hours_end = "23:00", "07:30"
    await session.commit()
    await add_alert()
    await add_job("Python Developer")
    await match_all(sessions)
    real = utcnow().replace(hour=22, minute=30)
    monkeypatch.setattr(notifier, "utcnow", lambda: real)  # 02:00 in Tehran
    assert await deliver_all(sessions, get_core_client()) == 0
    monkeypatch.setattr(notifier, "utcnow", lambda: real.replace(hour=10))
    assert await deliver_all(sessions, get_core_client()) == 1


async def test_a_digest_waits_for_its_hour_and_is_one_message(sessions, add_alert, add_job, core, monkeypatch):
    await add_alert(frequency="daily", daily_hour="09:00", timezone="UTC")
    for n in range(12):
        await add_job(f"Python Developer {n}")
    await match_all(sessions)
    today = utcnow()
    tomorrow = (today + timedelta(days=1)).replace(hour=8, minute=59)
    if today.hour >= 9:
        monkeypatch.setattr(notifier, "utcnow", lambda: tomorrow)
        assert await deliver_all(sessions, get_core_client()) == 0
    monkeypatch.setattr(notifier, "utcnow", lambda: tomorrow.replace(hour=9, minute=1))
    assert await deliver_all(sessions, get_core_client()) == 1
    [message] = core.sent("/notifications")
    assert message["title"]["fa"].startswith("۱۲ آگهی") and "و ۲ آگهی دیگر" in message["body"]["fa"]
    assert {d.status for d in await deliveries(sessions)} == {"sent"}


async def test_instant_alerts_beyond_the_plan_become_daily(session, sessions, person, add_alert, add_job, core):
    settings = (await session.execute(select(UserSettings))).scalar_one()
    settings.instant_alerts_quota = 1
    await session.commit()
    await add_alert("python", created_at=utcnow() - timedelta(days=2))
    late = await add_alert("java", created_at=utcnow() - timedelta(days=1), daily_hour="09:00")
    await add_job("Python Developer")
    await add_job("Java Developer")
    await match_all(sessions)
    assert await deliver_all(sessions, get_core_client()) == 1
    waiting = [d for d in await deliveries(sessions) if d.status == "pending"]
    assert [d.alert_id for d in waiting] == [late.id]


async def test_an_outage_is_not_a_delivery(sessions, add_alert, add_job, core, monkeypatch):
    async def no_wait(_seconds):
        return None

    monkeypatch.setattr("anyio.sleep", no_wait)
    await add_alert()
    await add_job("Python Developer")
    await match_all(sessions)
    core.down = True
    for _ in range(7):
        assert await deliver_all(sessions, get_core_client()) == 0
    [row] = await deliveries(sessions)
    assert row.status == "pending" and row.attempts == 7 and row.error
    core.down = False
    assert await deliver_all(sessions, get_core_client()) == 1


async def test_a_message_core_dropped_is_recorded_as_failed(sessions, add_alert, add_job, core):
    core.accepts = False
    await add_alert()
    await add_job("Python Developer")
    await match_all(sessions)
    for _ in range(5):
        assert await deliver_all(sessions, get_core_client()) == 0
    [row] = await deliveries(sessions)
    assert row.status == "failed" and "does not know" in row.error


async def test_an_unlinked_channel_fails_openly(sessions, add_alert, add_job, core):
    await add_alert(channels=["telegram", "in_app"])
    await add_job("Python Developer")
    await match_all(sessions)
    assert await deliver_all(sessions, get_core_client()) == 1
    by_channel = {d.channel: d for d in await deliveries(sessions)}
    assert by_channel["in_app"].status == "sent"
    assert by_channel["telegram"].sent_at is None and "not linked" in by_channel["telegram"].error


async def test_email_uses_the_address_core_has(sessions, add_alert, add_job, core):
    core.users["usr_a"] = {"id": "usr_a", "email": "a@example.test"}
    await add_alert(channels=["email"])
    await add_job("Python Developer")
    await match_all(sessions)
    assert await deliver_all(sessions, get_core_client()) == 1
    assert core.sent("/messages")[0]["to"] == "a@example.test"


async def test_a_job_that_closed_meanwhile_is_not_sent(session, sessions, add_alert, add_job, core):
    await add_alert()
    await add_job("Python Developer")
    await match_all(sessions)
    stored = (await session.execute(select(CanonicalJob))).scalar_one()
    stored.status = "closed"
    await session.commit()
    assert await deliver_all(sessions, get_core_client()) == 0
    assert [d.status for d in await deliveries(sessions)] == ["failed"]


async def test_a_posting_the_person_did_not_want_is_no_news(session, sessions, person, add_alert, add_job, core):
    await add_alert()
    job = await add_job("Python Developer")
    session.add(DismissedJob(user_id=person.id, job_id=job.id, reason="pay"))
    await session.commit()
    await match_all(sessions)
    assert await deliveries(sessions) == []
