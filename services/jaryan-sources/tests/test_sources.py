"""
Pytest Unit Test Suite for Jaryan Sources Service
Covers Task T144:
- SourcePolicy Gates: access mode verification, suspension checks, terms reviews, rate limits
- Opt-out SLAs: the source's jobs close at once, with their events, and never twice
"""

from datetime import timedelta

import pytest
from jaryan_common.clock import utcnow
from jaryan_common.models import CanonicalJob, JobSource, OutboxEvent, RawPosting, Source, SourceOptOut
from jaryan_testkit import auth
from sqlalchemy import select

from app.policy.gate import AccessMode, PolicyDecision, SourcePolicyEvaluator

# -------------------------------------------------------------------------
# SourcePolicy Gate Tests
# -------------------------------------------------------------------------


@pytest.fixture
def ask(session):
    async def evaluate(slug, mode, locale="fa"):
        return await SourcePolicyEvaluator(session).evaluate_policy(source_slug=slug, access_mode=mode, locale=locale)

    return evaluate


CRAWL = {"access_mode": "robots_crawl", "policy": {"robots_allowed": True}}


async def test_policy_gate_allow_valid_source_and_mode(add_source, ask):
    """Active source with matching access mode is ALLOWED"""
    await add_source("board", **CRAWL)
    assert await ask("board", AccessMode.ROBOTS_CRAWL) == (PolicyDecision.ALLOW, None)


async def test_policy_gate_deny_mismatched_mode(add_source, ask):
    """Source accessed via wrong mode is DENIED"""
    await add_source("board", **CRAWL)
    decision, message = await ask("board", AccessMode.OFFICIAL_API)
    assert decision == PolicyDecision.DENY
    assert "اجازهٔ خواندن" in message and "نداریم" in message


async def test_policy_gate_deny_unknown_source(ask):
    """Non-registered source slug is DENIED"""
    decision, message = await ask("unknown_evil_source", AccessMode.ROBOTS_CRAWL, "en")
    assert decision == PolicyDecision.DENY
    assert "not permitted" in message


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({"policy": None}, PolicyDecision.DENY),
        ({"policy": {"tos_reviewed_at": None}}, PolicyDecision.TOS_REVIEW_REQUIRED),
        ({"policy": {"tos_reviewed_at": utcnow() - timedelta(days=181)}}, PolicyDecision.TOS_REVIEW_REQUIRED),
        ({"status": "paused"}, PolicyDecision.SOURCE_SUSPENDED),
        ({"status": "opted_out"}, PolicyDecision.SOURCE_SUSPENDED),
        ({"last_fetched_at": utcnow()}, PolicyDecision.RATE_LIMITED),
        ({"last_fetched_at": utcnow() - timedelta(minutes=5)}, PolicyDecision.ALLOW),
    ],
)
async def test_policy_gate_reads_the_recorded_policy(add_source, ask, fields, expected):
    if fields.get("last_fetched_at"):
        moved = fields["last_fetched_at"] - utcnow()
        fields = {
            "last_fetched_at": utcnow() + (timedelta(0) if moved > timedelta(minutes=-4) else timedelta(minutes=-5))
        }
    await add_source("feed", **fields)
    assert (await ask("feed", AccessMode.PARTNERSHIP_FEED))[0] == expected


async def test_a_crawl_needs_the_robots_decision(add_source, ask):
    await add_source("board", access_mode="robots_crawl", policy={"robots_allowed": False})
    assert (await ask("board", AccessMode.ROBOTS_CRAWL))[0] == PolicyDecision.DENY


# -------------------------------------------------------------------------
# Opt-Out Tests
# -------------------------------------------------------------------------


@pytest.fixture
async def posted(session, add_job):
    """A job that came from ``source`` and, with ``other``, from a second source as well."""

    async def post(source, title="Python Developer", other=None):
        job = await add_job(title)
        for n, one in enumerate(s for s in (source, other) if s):
            raw = RawPosting(
                source_id=one.id,
                external_id=str(job.id),
                url="https://x.test/1",
                title=title,
                content_hash="x",
                status="done",
            )
            session.add(raw)
            await session.flush()
            if n == 0:
                link = (
                    await session.execute(select(JobSource).where(JobSource.canonical_job_id == job.id))
                ).scalar_one()
            else:
                link = JobSource(
                    canonical_job_id=job.id, source_slug=one.slug, source_name=one.name, source_url="https://x.test/2"
                )
                session.add(link)
            link.source_id, link.raw_posting_id = one.id, raw.id
        await session.commit()
        return job.id

    return post


async def test_optout_closes_jobs_and_publishes_events(api, session, add_source, posted):
    """The owner's opt-out removes posts, closes their jobs and is complete when it answers (well within 24 h)"""
    mine = await add_source("mine-feed", claimed_by="usr_a")
    other = await add_source("other-feed")
    alone, shared = await posted(mine), await posted(mine, "Designer", other=other)
    started, mine_id = utcnow(), mine.id
    answer = await api.post(f"/v1/sources/{mine_id}/opt-out", headers=auth(), json={"reason": "we close"})
    assert answer.status_code == 200, answer.text
    assert answer.json()["status"] == "completed" and answer.json()["jobs_closed"] == 1
    session.expire_all()
    assert (await session.get(Source, mine_id)).status == "opted_out"
    assert (await session.execute(select(RawPosting).where(RawPosting.source_id == mine_id))).first() is None
    closed = await session.get(CanonicalJob, alone)
    assert (closed.status, closed.closed_reason, closed.description) == ("closed", "source_opt_out", None)
    assert (await session.get(CanonicalJob, shared)).status == "active"
    record = (await session.execute(select(SourceOptOut))).scalar_one()
    assert record.reason == "we close" and record.completed_at - started < timedelta(hours=24)
    events = {e.event_type: e.payload["data"] for e in (await session.execute(select(OutboxEvent))).scalars()}
    assert events["jaryan.job.closed"]["job_id"] == str(alone)
    assert events["jaryan.job.closed"]["reason"] == "source_opt_out"
    assert events["jaryan.job.updated"]["job_id"] == str(shared)

    again = await api.post(f"/v1/sources/{mine_id}/opt-out", headers=auth(), json={})
    assert again.status_code == 409
    status = await api.get(f"/v1/sources/{mine_id}/opt-out/status", headers=auth())
    assert status.json()["request_id"] == str(record.id)


async def test_only_the_verified_owner_can_opt_out(api, session, add_source, posted):
    source = await add_source("feed", claimed_by="usr_a")
    await posted(source)
    path = f"/v1/sources/{source.id}/opt-out"
    assert (await api.post(path, json={})).status_code == 401
    outsider = await api.post(path, headers=auth("usr_b"), json={})
    missing = await api.post(
        path.replace(str(source.id), "00000000-0000-4000-8000-000000000000"), headers=auth(), json={}
    )
    assert outsider.status_code == missing.status_code == 404
    assert outsider.json()["type"] == missing.json()["type"]
    assert (await api.post(path, headers=auth(agent="agt_1"), json={})).status_code == 403
    assert (await api.get(f"{path}/status", headers=auth("usr_b"))).status_code == 404
    assert (await session.execute(select(CanonicalJob.status))).scalars().all() == ["active"]
