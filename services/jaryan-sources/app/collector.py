"""Reads the sources that are due and stores what they say for the normalizer."""

import hashlib
import json
import logging
import os
import uuid
from dataclasses import asdict
from datetime import timedelta

from jaryan_common.clock import utcnow
from jaryan_common.closing import withdraw
from jaryan_common.models import CanonicalJob, JobSource, RawPosting, Source
from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.connectors import Batch, Posting, SourceError, http
from app.connectors.feeds import PARSERS
from app.connectors.telegram import read_channel
from app.policy.gate import AccessMode, PolicyDecision, decide, explain
from app.storage.s3 import StorageError, get_storage

logger = logging.getLogger(__name__)
SOURCE = "jaryan-sources"
KINDS = frozenset(PARSERS) | {"telegram"}
POLL = timedelta(minutes=int(os.environ.get("SOURCE_POLL_MINUTES", "30")))


async def read(source: Source) -> Batch:
    if source.kind == "telegram":
        if not source.channel_handle:
            raise SourceError("the source has no channel handle")
        return await read_channel(source.channel_handle)
    parse = PARSERS.get(source.kind)
    if parse is None:
        raise SourceError(f"there is no connector for {source.kind}")
    if source.access_mode == AccessMode.ROBOTS_CRAWL and not await http.robots_allow(source.url):
        raise SourceError("robots.txt does not allow reading this address")
    answer = await http.get(source.url)
    if answer.status_code != 200:
        raise SourceError(f"the source answered {answer.status_code}")
    return parse(answer.content, source.url)


def _digest(posting: Posting) -> str:
    return hashlib.sha256(json.dumps(asdict(posting), sort_keys=True, default=str).encode()).hexdigest()


async def _snapshot(source: Source, posting: Posting, digest: str) -> str | None:
    storage = get_storage()
    if storage is None:
        return None
    try:
        return (await storage.store_snapshot(source.slug, posting.url, asdict(posting), digest)).key
    except StorageError as exc:
        logger.warning("no snapshot of %s: %s", posting.url, exc)
        return None


async def store(session: AsyncSession, source: Source, batch: Batch) -> int:
    """New and changed postings wait for the normalizer. Returns how many there are."""
    rows = await session.execute(select(RawPosting).where(RawPosting.source_id == source.id))
    known = {raw.external_id: raw for raw in rows.scalars()}
    seen: set[str] = set()
    unchanged: list[uuid.UUID] = []
    now, waiting = utcnow(), 0
    for posting in batch.postings:
        if posting.external_id in seen:
            continue
        seen.add(posting.external_id)
        digest = _digest(posting)
        raw = known.get(posting.external_id)
        if raw is not None and raw.content_hash == digest:
            raw.last_seen_at = now
            unchanged.append(raw.id)
            continue
        if raw is None:
            raw = RawPosting(id=uuid.uuid4(), source_id=source.id, external_id=posting.external_id, fetched_at=now)
            session.add(raw)
        raw.url, raw.title, raw.description = posting.url, posting.title[:500], posting.description
        raw.company = posting.company[:255] if posting.company else None
        raw.location = posting.location[:255] if posting.location else None
        raw.published_at, raw.content_hash, raw.last_seen_at = posting.published_at, digest, now
        raw.status, raw.attempts, raw.error = "pending", 0, None
        raw.snapshot_key = await _snapshot(source, posting, digest)
        waiting += 1
    if unchanged:
        jobs = select(JobSource.canonical_job_id).where(JobSource.raw_posting_id.in_(unchanged))
        await session.execute(
            update(CanonicalJob)
            .where(CanonicalJob.id.in_(jobs))
            .values(last_seen_at=now)
            .execution_options(synchronize_session=False)
        )
    if batch.complete:
        gone = [raw.id for ident, raw in known.items() if ident not in seen]
        if gone:
            await withdraw(session, gone, "source_removed", source=SOURCE)
            await session.execute(delete(RawPosting).where(RawPosting.id.in_(gone)))
    return waiting


async def collect_next(sessions: async_sessionmaker[AsyncSession]) -> bool:
    """One source that is due. ``False`` when none is. The network is used outside of any transaction."""
    async with sessions() as session:
        source = (
            await session.execute(
                select(Source)
                .where(
                    Source.status == "active",
                    or_(Source.last_fetched_at.is_(None), Source.last_fetched_at < utcnow() - POLL),
                )
                .order_by(Source.last_fetched_at.asc().nulls_first())
                .limit(1)
                .options(selectinload(Source.policy))
                .with_for_update(skip_locked=True, of=Source)
            )
        ).scalar_one_or_none()
        if source is None:
            return False
        decision = decide(source, source.access_mode)
        source.last_fetched_at = utcnow()  # whatever happens next, it is tried again only after a pause
        if decision is not PolicyDecision.ALLOW:
            source.last_error = explain(decision, "en")
        await session.commit()
        ident, slug = source.id, source.slug
        if decision is not PolicyDecision.ALLOW:
            logger.warning("source %s is not read: %s", slug, decision.value)
            return True
        error, batch = None, Batch([])
        try:
            batch = await read(source)
        except SourceError as exc:
            error = str(exc)
            logger.warning("source %s was not read: %s", slug, error)

    async with sessions() as session:
        source = await session.get(Source, ident, with_for_update=True)
        if source is None or source.status != "active":  # paused or withdrawn while it was read
            return True
        source.last_error = error[:500] if error else None
        if error is None:
            count = await store(session, source, batch)
            logger.info("source %s: %s postings, %s new or changed", slug, len(batch.postings), count)
        await session.commit()
    return True


async def collect_due(sessions: async_sessionmaker[AsyncSession]) -> int:
    done = 0
    while await collect_next(sessions):
        done += 1
    return done
