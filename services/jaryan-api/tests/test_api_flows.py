"""The product flows of the API on PostgreSQL."""

import asyncio
import uuid
from datetime import timedelta
from types import SimpleNamespace

import pytest
from jaryan_common.clock import utcnow
from jaryan_common.models import (
    Alert,
    AlertDelivery,
    CanonicalJob,
    JobReport,
    OutboxEvent,
    Reminder,
    ReviewItem,
    UserSettings,
)
from jaryan_testkit import STAFF_SCOPES, auth
from sqlalchemy import select

ME = auth("usr_a")


# search -------------------------------------------------------------------


async def test_search_finds_persian_text_whatever_the_keyboard(api, add_job):
    await add_job("برنامه‌نویس پایتون", skills=["Python"], salary_min=500_000_000)
    await add_job("کارشناس فروش", location_city="شیراز")
    await add_job("برنامه‌نویس پایتون پنهان", status="hidden")
    await add_job("برنامه‌نویس پایتون مشکوک", scam_score=0.9)
    found = (await api.get("/v1/jobs", params={"q": "برنامه نويس پايتون"})).json()
    assert [j["title"] for j in found["jobs"]] == ["برنامه‌نویس پایتون"]
    assert found["total"] == 1
    assert found["facets"]["cities"] == [{"value": "تهران", "count": 1}]
    assert (await api.get("/v1/jobs", params={"location_city": "شيراز"})).json()["total"] == 1
    assert (await api.get("/v1/jobs", params={"skills": "python", "salary_min": 400_000_000})).json()["total"] == 1
    assert (await api.get("/v1/jobs", params={"salary_min": 600_000_000})).json()["total"] == 0
    assert (await api.get("/v1/jobs", params={"q": "100%_"})).json()["total"] == 0


async def test_skill_filter_is_exact(api, add_job):
    await add_job("Frontend", skills=["JavaScript"])
    assert (await api.get("/v1/jobs", params={"skills": "java"})).json()["total"] == 0
    assert (await api.get("/v1/jobs", params={"skills": "javascript"})).json()["total"] == 1


async def test_unknown_filter_is_refused(api):
    response = await api.post("/v1/jobs/search", json={"filters": {"colour": "red"}})
    assert response.status_code == 422


async def test_details_show_a_summary_unless_the_source_allows_more(api, add_job):
    long = "word " * 200
    short = await add_job(description=long)
    full = await add_job(description=long, display_full_text=True)
    body = (await api.get(f"/v1/jobs/{short.id}")).json()
    assert body["description_mode"] == "summary" and len(body["description"]) <= 301
    assert body["sources"][0]["source_name"] == "Example Jobs"
    assert (await api.get(f"/v1/jobs/{full.id}")).json()["description_mode"] == "full"
    assert (await api.get("/v1/jobs/not-an-id")).status_code == 404


async def test_click_out_leads_to_the_real_source(api, add_job):
    job = await add_job()
    out = await api.get(f"/v1/jobs/{job.id}/out")
    assert out.status_code == 307
    assert out.headers["location"] == f"https://jobs.example.test/{job.id}"
    assert (await api.post(f"/v1/jobs/{job.id}/clickout")).json()["redirect_url"] == out.headers["location"]


# saved jobs ----------------------------------------------------------------


async def test_saving_needs_a_real_job(api, add_job):
    missing = "00000000-0000-0000-0000-000000000009"
    assert (await api.post("/v1/me/saved", json={"job_id": missing}, headers=ME)).status_code == 404
    job = await add_job()
    assert (await api.post("/v1/me/saved", json={"job_id": str(job.id)}, headers=ME)).status_code == 201
    again = await api.post("/v1/me/saved", json={"job_id": str(job.id)}, headers=ME)
    assert again.status_code == 409 and again.json()["type"].endswith("/already-saved")
    assert (await api.get("/v1/me/saved", headers=ME)).json()["items"][0]["job"]["title"] == "Backend Developer"
    assert (await api.delete(f"/v1/me/saved/{job.id}", headers=ME)).status_code == 204
    assert (await api.get("/v1/me/saved", headers=ME)).json()["total"] == 0


# alerts --------------------------------------------------------------------


async def test_alert_estimate_counts_real_jobs(api, add_job):
    await add_job("Python Developer")
    await add_job("Python Developer", first_seen_at=utcnow() - timedelta(days=20))
    alert = (await api.post("/v1/alerts", json={"query": "python"}, headers=ME)).json()
    assert alert["estimated_weekly_matches"] == 1
    changed = await api.patch(f"/v1/alerts/{alert['id']}", json={"query": "cobol"}, headers=ME)
    assert changed.json()["estimated_weekly_matches"] == 0


async def test_preview_creates_no_alert_and_only_the_owner_can_remove_it(api, add_job):
    await add_job("Python developer")
    query = {"query": "python"}
    preview = await api.post("/v1/alerts/preview", headers=ME, json=query)
    assert preview.json()["estimated_weekly_matches"] == 1
    assert (await api.get("/v1/alerts", headers=ME)).json() == []
    created = (await api.post("/v1/alerts", headers=ME, json=query)).json()
    path = "/v1/alerts/" + created["id"]
    assert created["active"]
    other = auth("usr_b")
    second = (await api.post("/v1/alerts", headers=other, json=query)).json()
    assert (await api.delete(path, headers=other)).status_code == 404
    assert (await api.patch(path, headers=ME, json={"active": False})).json()["active"] is False
    assert (await api.delete(path, headers=ME)).status_code == 204
    assert (await api.get(path, headers=ME)).status_code == 404
    assert (await api.delete(path, headers=ME)).status_code == 404
    assert (await api.get("/v1/alerts", headers=ME)).json() == []
    [remaining] = (await api.get("/v1/alerts", headers=other)).json()
    assert remaining["id"] == second["id"] and remaining["active"]


async def test_paused_channel_does_not_revive_old_messages(api, session, add_job):
    job = await add_job()
    channels = ["email", "in_app"]
    made = await api.post("/v1/alerts", json={"channels": channels}, headers=ME)
    alert = await session.get_one(Alert, uuid.UUID(made.json()["id"]))
    for channel in channels:
        session.add(AlertDelivery(alert_id=alert.id, user_id=alert.user_id, job_id=job.id, channel=channel))
    await session.commit()
    path = f"/v1/alerts/{alert.id}"
    assert (await api.patch(path, json={"channels": ["in_app"]}, headers=ME)).status_code == 200
    assert (await api.patch(path, json={"channels": channels}, headers=ME)).status_code == 200
    query = select(AlertDelivery.channel, AlertDelivery.status).where(AlertDelivery.alert_id == alert.id)
    assert dict((await session.execute(query)).all()) == {"email": "failed", "in_app": "pending"}
    assert (await api.patch(path, json={"active": False}, headers=ME)).status_code == 200
    assert dict((await session.execute(query)).all()) == {"email": "failed", "in_app": "failed"}


async def test_free_plan_allows_three_instant_alerts_even_at_the_same_moment(api):
    answers = await asyncio.gather(*(api.post("/v1/alerts", json={"query": f"q{i}"}, headers=ME) for i in range(6)))
    assert sorted(a.status_code for a in answers) == [201, 201, 201, 403, 403, 403]
    daily = await api.post("/v1/alerts", json={"query": "x", "frequency": "daily"}, headers=ME)
    assert daily.status_code == 201
    raised = await api.patch(f"/v1/alerts/{daily.json()['id']}", json={"frequency": "instant"}, headers=ME)
    assert raised.status_code == 403 and raised.json()["type"].endswith("/alert-quota-exceeded")


async def test_limits_come_from_core_not_from_a_header(api, core):
    core.users["usr_a"] = {"id": "usr_a", "orgs": [{"id": "org_1"}]}
    core.plans["org_1"] = {"plan": "plus", "limits": {"alerts_instant": None, "tracker_max_items": 200}}
    limits = (await api.get("/v1/me/entitlements", headers=ME | {"X-Resana-Org": "org_rich"})).json()
    assert limits["alerts_instant"] == {"used": 0, "limit": None}
    assert limits["tracker_max_items"] == {"used": 0, "limit": 200}
    assert limits["checked_at"]


async def test_missing_account_does_not_pause_another_members_plan(api, core):
    first = (await api.get("/v1/me/entitlements", headers=auth("usr_missing"))).json()
    assert first["checked_at"] is None
    assert first["alerts_instant"]["limit"] == 3
    core.users["usr_a"] = {"id": "usr_a", "orgs": [{"id": "org_member"}]}
    core.plans["org_member"] = {"limits": {"alerts_instant": None, "tracker_max_items": 200}}
    second = (await api.get("/v1/me/entitlements", headers=ME | {"X-Resana-Org": "org_elsewhere"})).json()
    assert second["checked_at"]
    assert second["alerts_instant"]["limit"] is None
    assert second["tracker_max_items"]["limit"] == 200


async def test_core_outage_keeps_retry_delay_and_then_refreshes(api, core, monkeypatch):
    from app.services import people

    now = 1000.0
    monkeypatch.setattr(people, "time", SimpleNamespace(monotonic=lambda: now))
    core.down = True
    first = (await api.get("/v1/me/entitlements", headers=ME)).json()
    assert first["checked_at"] is None
    core.down = False
    core.users["usr_a"] = {"id": "usr_a", "orgs": [{"id": "org_restored"}]}
    core.plans["org_restored"] = {"limits": {"alerts_instant": 15}}
    now += 59
    cached = (await api.get("/v1/me/entitlements", headers=ME)).json()
    assert cached["checked_at"] is None
    assert cached["alerts_instant"]["limit"] == 3
    now += 1
    refreshed = (await api.get("/v1/me/entitlements", headers=ME)).json()
    assert refreshed["checked_at"]
    assert refreshed["alerts_instant"]["limit"] == 15


@pytest.mark.parametrize("channel", ["telegram", "bale", "push"])
async def test_channels_that_cannot_be_delivered_are_refused(api, channel):
    response = await api.post("/v1/alerts", json={"query": "x", "channels": [channel]}, headers=ME)
    assert response.status_code == 409 and response.json()["type"].endswith("/channel-not-linked")


# tracker -------------------------------------------------------------------


async def test_tracker_card_takes_its_facts_from_the_job(api, add_job):
    job = await add_job("Data Engineer")
    body = {"job_id": str(job.id), "title": "CEO", "company_name": "Mine", "stage": "applied", "origin": "jaryan"}
    card = (await api.post("/v1/me/tracker", json=body, headers=ME)).json()
    assert (card["title"], card["company_name"], card["origin"]) == ("Data Engineer", "Example Co", "jaryan")
    assert card["applied_at"]
    assert (await api.post("/v1/me/tracker", json=body, headers=ME)).status_code == 409


async def test_tracker_versions_stop_lost_updates(api):
    body = {"external_url": "https://jobs.example.test/1", "title": "Designer"}
    created = await api.post("/v1/me/tracker/applications", json=body, headers=ME)
    path, etag = f"/v1/me/tracker/{created.json()['id']}", created.headers["etag"]
    first = await api.patch(path, json={"stage": "applied"}, headers=ME | {"If-Match": etag})
    assert first.status_code == 200 and first.headers["etag"] == '"2"'
    stale = await api.patch(path, json={"stage": "offer"}, headers=ME | {"If-Match": etag})
    assert stale.status_code == 409
    assert stale.json()["current_version"] == 2 and stale.json()["type"].endswith("/version-conflict")
    assert (await api.delete(path, headers=ME | {"If-Match": '"2"'})).status_code == 204
    assert (await api.get("/v1/me/tracker", headers=ME)).json()["total"] == 0
    assert (await api.get("/v1/me/tracker", params={"archived": True}, headers=ME)).json()["total"] == 1


async def test_tracker_limit_and_read_only_cards_after_a_downgrade(api, session):
    for n in range(3):
        body = {"external_url": f"https://jobs.example.test/{n}", "title": f"Card {n}"}
        assert (await api.post("/v1/me/tracker", json=body, headers=ME)).status_code == 201
    settings = (await session.execute(select(UserSettings))).scalar_one()
    settings.tracker_cards_limit = 2
    settings.limits_checked_at = utcnow()
    await session.commit()
    full = await api.post("/v1/me/tracker", json={"external_url": "https://x.example.test", "title": "x"}, headers=ME)
    assert full.status_code == 403 and full.json()["type"].endswith("/tracker-limit-reached")
    cards = {c["title"]: c for c in (await api.get("/v1/me/tracker", headers=ME)).json()["items"]}
    assert [cards[f"Card {n}"]["read_only"] for n in range(3)] == [False, False, True]
    refused = await api.patch(f"/v1/me/tracker/{cards['Card 2']['id']}", json={"stage": "offer"}, headers=ME)
    assert refused.status_code == 403


async def test_moving_an_interview_moves_its_reminders(api, session):
    when = (utcnow() + timedelta(days=3)).replace(microsecond=0)
    body = {"external_url": "https://jobs.example.test/1", "title": "Designer", "interview_at": when.isoformat() + "Z"}
    card = (await api.post("/v1/me/tracker", json=body, headers=ME)).json()
    later = when + timedelta(days=1)
    await api.patch(f"/v1/me/tracker/{card['id']}", json={"interview_at": later.isoformat() + "Z"}, headers=ME)
    rows = (await session.execute(select(Reminder).order_by(Reminder.scheduled_at))).scalars().all()
    assert [r.reminder_type for r in rows] == ["interview_24h", "interview_2h"]
    assert [r.scheduled_at for r in rows] == [later - timedelta(hours=24), later - timedelta(hours=2)]


async def test_reminder_rules(api):
    past = await api.post("/v1/me/reminders", json={"scheduled_at": "2020-01-01T00:00:00Z"}, headers=ME)
    assert past.status_code == 422
    for n in range(5):
        ok = await api.post("/v1/me/reminders", json={"scheduled_at": f"2099-01-0{n + 1}T00:00:00"}, headers=ME)
        assert ok.status_code == 201
    # a time without an offset was read in Tehran
    assert ok.json()["scheduled_at"].startswith("2099-01-04T20:30")
    sixth = await api.post("/v1/me/reminders", json={"scheduled_at": "2099-02-01T00:00:00Z"}, headers=ME)
    assert sixth.status_code == 403


async def test_settings_change_only_what_was_sent(api):
    body = {"theme": "night", "comms_quiet_hours_start": None}
    saved = (await api.patch("/v1/settings", json=body, headers=ME)).json()
    assert saved["theme"] == "night" and saved["comms_quiet_hours_start"] is None
    assert saved["comms_quiet_hours_end"] == "07:30" and saved["locale"] == "fa"
    assert (await api.patch("/v1/settings", json={"timezone": "Asia/Irans"}, headers=ME)).status_code == 422


async def test_quiet_hours_are_private_and_saved_zones_are_valid_for_local_reminders(api):
    preferences = {
        "timezone": "UTC",
        "locale": "en",
        "comms_enabled": False,
        "comms_quiet_hours_start": "21:15",
        "comms_quiet_hours_end": "06:30",
    }
    assert (await api.patch("/v1/settings", json=preferences, headers=ME)).status_code == 200
    for invalid in ({"timezone": ""}, {"comms_quiet_hours_start": "24:00"}):
        assert (await api.patch("/v1/settings", json=invalid, headers=ME)).status_code == 422
    saved = (await api.get("/v1/settings", headers=ME)).json()
    assert {k: saved[k] for k in preferences} == preferences
    for headers, instant in ((ME, "2099-01-05T00:00"), (auth("usr_b"), "2099-01-04T20:30")):
        account = (await api.get("/v1/settings", headers=headers)).json()
        if headers != ME:
            assert account["locale"] == "fa" and account["comms_quiet_hours_end"] == "07:30"
        body = {"scheduled_at": "2099-01-05T00:00:00", "timezone": account["timezone"]}
        result = await api.post("/v1/me/reminders", json=body, headers=headers)
        assert result.status_code == 201
        assert result.json()["scheduled_at"].startswith(instant)


# review --------------------------------------------------------------------


async def test_pending_report_only_replays_the_confirmed_text_and_privacy(api, add_job, session):
    job = await add_job()
    path = f"/v1/jobs/{job.id}/reports"
    for owner, anonymous in (("usr_a", True), ("usr_b", False)):
        headers = auth(owner)
        body = {"reason": "wrong_info", "description": "Friday hours"}
        if anonymous:
            body["anonymous"] = True
        first = await api.post(path, json=body, headers=headers)
        assert first.status_code == 201 and first.json()["status"] == "pending"
        for fields, reason in (
            ({"anonymous": not anonymous}, "report-already-anonymous" if anonymous else "report-not-anonymous"),
            ({"description": "Sunday hours"}, "report-text-changed"),
        ):
            for lang in ("fa", "en"):
                other = await api.post(path, json=body | fields, headers=headers | {"Accept-Language": lang})
                assert other.status_code == 409 and other.json()["type"].endswith("/" + reason)
                assert other.json()["title"].isascii() == (lang == "en")
                assert "Friday" not in other.text and "Sunday" not in other.text
        again = await api.post(path, json=body | {"anonymous": anonymous}, headers=headers)
        assert again.status_code == 201 and again.json() == first.json()
    queue = (await api.get("/v1/review/queue", headers=auth("usr_s", scope=STAFF_SCOPES))).json()
    assert queue["total"] == 1 and queue["items"][0]["reports_count"] == 2
    assert "usr_" not in str(queue["items"][0]["reports"])


async def test_report_to_decision(api, add_job, session):
    job = await add_job()
    staff, colleague = auth("usr_s", scope=STAFF_SCOPES), auth("usr_t", scope=STAFF_SCOPES)
    for person in ("usr_a", "usr_b"):
        body = {"reason": "scam", "description": "asks for money", "anonymous": person == "usr_a"}
        assert (await api.post(f"/v1/jobs/{job.id}/reports", json=body, headers=auth(person))).status_code == 201
    queue = (await api.get("/v1/review/queue", headers=staff)).json()
    item = queue["items"][0]
    assert queue["total"] == 1 and item["reports_count"] == item["unique_reporters"] == 2
    assert "usr_" not in str(item["reports"]) and "user" not in str(item["reports"])
    path = f"/v1/review/queue/{job.id}"
    assert (await api.post(f"{path}/assign", headers=staff)).json()["assigned_to"] == "usr_s"
    decision = {"action": "reject_hide", "reason": "asks for a deposit"}
    assert (await api.post(f"{path}/decision", json=decision, headers=colleague)).status_code == 409
    done = await api.post(f"{path}/decision", json=decision, headers=staff)
    assert done.json() == {
        "job_id": str(job.id),
        "action": "reject_hide",
        "review_status": "resolved",
        "job_status": "hidden",
    }
    assert (await api.get(f"/v1/jobs/{job.id}")).status_code == 404
    assert (await api.get(path, headers=staff)).status_code == 404
    events = (await session.execute(select(OutboxEvent))).scalars().all()
    assert [(e.event_type, e.payload["data"]["reason"]) for e in events] == [("jaryan.job.closed", "scam")]
    assert {r.status for r in (await session.execute(select(JobReport))).scalars()} == {"approved"}
    stats = (await api.get("/v1/review/stats", headers=staff)).json()
    assert stats["total_pending"] == 0 and stats["daily_reviews_completed"] == 1


async def test_approving_a_wrongly_hidden_job_publishes_it(api, add_job, session):
    job = await add_job(status="hidden", scam_score=0.8)
    session.add(ReviewItem(job_id=job.id, origin="scam_score"))
    await session.commit()
    staff = auth("usr_s", scope=STAFF_SCOPES)
    body = {"action": "approve", "reason": "a known employer"}
    done = await api.post(f"/v1/review/queue/{job.id}/decision", json=body, headers=staff)
    assert done.json()["job_status"] == "active"
    assert (await api.get(f"/v1/jobs/{job.id}")).status_code == 200
    assert (await session.scalar(select(OutboxEvent.event_type))) == "jaryan.job.indexed"
    assert (await session.get(CanonicalJob, job.id)).alerts_checked_at is None


async def test_ready_means_the_database_answers(api, monkeypatch):
    assert (await api.get("/readyz")).status_code == 200
    from jaryan_common import db

    await db.dispose()
    monkeypatch.setenv("DATABASE_URL", "postgresql://nobody@127.0.0.1:1/none")
    assert (await api.get("/livez")).status_code == 200
    assert (await api.get("/readyz")).status_code == 503
