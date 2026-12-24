"""Raw postings to canonical jobs on PostgreSQL. Every posting here is made up."""

import subprocess
import sys
from datetime import timedelta
from pathlib import Path

import pytest
from jaryan_common.clock import utcnow
from jaryan_common.closing import withdraw
from jaryan_common.extractor import AIJobExtractor
from jaryan_common.models import CanonicalJob, OutboxEvent, RawPosting, ReviewItem, Source, SourcePolicy
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.pipeline.deduplicator import MinHash, signature
from app.pipeline.expire import expire
from app.pipeline.processor import drain

TEXT = (
    "شرکت: داده‌پرداز نمونه\nمحل کار: تهران\nما به یک برنامه‌نویس پایتون با تجربهٔ جنگو و PostgreSQL نیاز داریم. "
    "همکاری تمام وقت با امکان دورکاری. حقوق ۲۵ تا ۳۰ میلیون تومان. بیمه و مزایا طبق قانون کار پرداخت می‌شود."
)


@pytest.fixture
async def feed(session):
    async def add(slug="one", kind="rss", **policy):
        source = Source(
            slug=slug, name=slug.title(), kind=kind, access_mode="rss", url="https://f.test", status="active"
        )
        source.policy = SourcePolicy(allowed_access_modes=["rss"], **policy)
        session.add(source)
        await session.commit()
        return source

    return add


@pytest.fixture
async def post(session):
    async def add(source, external_id="1", title="برنامه‌نویس پایتون", description=TEXT, **fields):
        raw = RawPosting(
            source_id=source.id,
            external_id=external_id,
            url=f"https://{source.slug}.example.test/{external_id}",
            title=title,
            description=description,
            content_hash="x",
            **fields,
        )
        session.add(raw)
        await session.commit()
        return raw

    return add


async def jobs(sessions):
    async with sessions() as s:
        rows = await s.execute(
            select(CanonicalJob).options(selectinload(CanonicalJob.sources)).order_by(CanonicalJob.first_seen_at)
        )
        return rows.scalars().all()


async def events(sessions):
    async with sessions() as s:
        rows = await s.execute(select(OutboxEvent).order_by(OutboxEvent.created_at))
        return [(e.event_type, e.payload["data"]) for e in rows.scalars()]


async def test_a_posting_becomes_a_job_and_an_event(feed, post, sessions):
    await post(await feed(redistribution=True))
    assert await drain(sessions) == 1
    [job] = await jobs(sessions)
    assert (job.company, job.location_city, job.remote_mode) == ("داده‌پرداز نمونه", "تهران", "hybrid")
    assert (job.salary_min, job.salary_max, job.salary_currency) == (250_000_000, 300_000_000, "IRR")
    assert job.employment_type == "full_time" and set(job.skills) == {"python", "django", "postgresql"}
    assert job.sources[0].source_url == "https://one.example.test/1" and job.alerts_checked_at is None
    [(type_, data)] = await events(sessions)
    assert type_ == "jaryan.job.indexed"
    assert data == {
        "job_id": str(job.id),
        "version": 1,
        "status": "active",
        "employer_id": str(job.employer_id),
        "remote_mode": "hybrid",
        "quality_tier": "standard",
        "redistribution": "allowed",
    }


async def test_the_same_opening_from_two_sources_is_one_job(feed, post, sessions):
    await post(await feed("one"))
    await post(await feed("two"), description=TEXT + " رزومه بفرستید.")
    other = TEXT.replace("داده‌پرداز نمونه", "شرکت دیگر")
    await post(await feed("three"), description=other)
    await drain(sessions)
    found = await jobs(sessions)
    assert sorted(j.source_count for j in found) == [1, 2]
    assert [t for t, _ in await events(sessions)].count("jaryan.job.updated") == 1


async def test_a_changed_posting_updates_its_job(feed, post, session, sessions):
    raw = await post(await feed())
    await drain(sessions)
    await session.refresh(raw)
    raw.description, raw.status = TEXT.replace("۲۵ تا ۳۰", "۴۰ تا ۵۰"), "pending"
    await session.commit()
    await drain(sessions)
    [job] = await jobs(sessions)
    assert job.salary_min == 400_000_000 and job.version == 2
    assert (await events(sessions))[-1][1]["changed_fields"] == ["salary"]


async def test_a_scam_is_hidden_and_reviewed_without_an_event(feed, post, session, sessions):
    text = "درآمد میلیونی تضمینی بدون نیاز به تخصص و پرداخت هزینه اولیه و خرید پکیج آموزشی، درآمد عالی"
    await post(await feed(), title="کار در منزل", description=text)
    await drain(sessions)
    [job] = await jobs(sessions)
    assert job.status == "hidden" and job.scam_score >= 0.7
    assert await events(sessions) == []
    assert (await session.execute(select(ReviewItem.origin))).scalars().all() == ["scam_score"]


async def test_a_bad_posting_fails_alone(feed, post, session, sessions):
    source = await feed()
    bad = await post(source, "1", title="  ")
    await post(source, "2")
    assert await drain(sessions) == 2
    await session.refresh(bad)
    assert bad.status == "failed" and "title" in bad.error
    assert len(await jobs(sessions)) == 1


async def test_postings_of_a_source_that_opted_out_are_not_used(feed, post, session, sessions):
    source = await feed()
    await post(source)
    source.status = "opted_out"
    await session.commit()
    await drain(sessions)
    assert await jobs(sessions) == []


async def test_withdrawing_a_source_closes_only_jobs_without_another(feed, post, session, sessions):
    first = await post(await feed("one"))
    second = await post(await feed("two"))
    await drain(sessions)
    [before] = await jobs(sessions)
    assert await withdraw(session, [first.id], "source_opt_out", source="test", erase_text=True) == 0
    await session.refresh(second)
    assert second.status == "pending" and before.sources[0].source_slug == "one"
    await session.delete(first)
    await session.commit()
    await drain(sessions)  # the job is written again from the other source
    [job] = await jobs(sessions)
    assert job.status == "active" and [s.source_slug for s in job.sources] == ["two"] and job.sources[0].is_canonical
    assert await withdraw(session, [second.id], "source_opt_out", source="test", erase_text=True) == 1
    await session.commit()
    [job] = await jobs(sessions)
    assert job.status == "closed" and job.description is None and job.search_text == ""
    assert (await events(sessions))[-1] == (
        "jaryan.job.closed",
        {"job_id": str(job.id), "version": job.version, "reason": "source_opt_out"},
    )


async def test_an_old_job_expires_and_opens_again_when_reposted(feed, post, session, sessions):
    await post(await feed())
    await drain(sessions)
    job = (await session.execute(select(CanonicalJob))).scalar_one()
    job.last_seen_at = utcnow() - timedelta(days=60)
    await session.commit()
    assert await expire(sessions) == 1
    assert (await events(sessions))[-1][1]["reason"] == "expired"
    await post(await feed("two"))
    await drain(sessions)
    [job] = await jobs(sessions)
    assert job.status == "active" and job.closed_reason is None
    assert (await events(sessions))[-1][1]["reposted"] is True


# rules -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("حقوق: از ۲۵ تا ۳۰ میلیون تومان", (250_000_000, 300_000_000)),
        ("حقوق ۴۰۰٬۰۰۰٬۰۰۰ ریال", (400_000_000, None)),
        ("حقوق ۲۵,۰۰۰,۰۰۰ تا ۳۰,۰۰۰,۰۰۰ تومان", (250_000_000, 300_000_000)),
        ("Salary: 35 million toman", (350_000_000, None)),
        ("حقوق تا سقف ۵۰ میلیون تومان", (None, 500_000_000)),
        ("حقوق توافقی", (None, None)),
        ("سرمایهٔ شرکت ۵۰۰ میلیون تومان است", (None, None)),
        ("حقوق روزانه ۳ میلیون تومان", (None, None)),
        ("حقوق ۲۵ تومان", (None, None)),
        ("تلفن 02112345678 حقوق طبق قانون کار", (None, None)),
    ],
)
def test_salary_rules(text, expected):
    assert AIJobExtractor().salary(text) == expected


def test_skills_are_whole_words():
    read = AIJobExtractor().skills
    assert read("JavaScript developer, C++ and C#") == ["JavaScript", "C++", "C#"]
    assert read("You will go to customers") == []
    assert read("Go and Kubernetes") == ["Go", "Kubernetes"]


def test_nothing_is_guessed():
    draft = AIJobExtractor().extract(title="Designer", description="We design things. Our clients are in Shiraz.").draft
    assert draft.city is None and draft.company is None and draft.remote_mode is None and draft.published_at is None


def test_remote_mode_reads_a_refusal():
    read = AIJobExtractor().remote_mode
    assert read("بدون امکان دورکاری") == "onsite"
    assert read("fully remote") == "remote"
    assert read("هیبرید") == "hybrid"


def test_signatures_are_the_same_in_every_process():
    code = "from app.pipeline.deduplicator import signature; print(signature('one two three four five'))"
    # Each service uses "app" as its import root. The child must load the normalizer
    # even when pytest starts at the workspace root alongside another service.
    out = subprocess.run(  # noqa: S603
        [sys.executable, "-c", code],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        check=True,
    )
    assert out.stdout.strip() == str(signature("one two three four five"))
    assert MinHash(16).compute_signature([]) == []
