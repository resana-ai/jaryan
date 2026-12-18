"""A source that wants out: nothing more is read, and what was read is gone in the same step."""

import logging

from jaryan_common.clock import utcnow
from jaryan_common.closing import withdraw
from jaryan_common.models import RawPosting, Source, SourceOptOut
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.collector import SOURCE
from app.storage.s3 import StorageError, get_storage

logger = logging.getLogger(__name__)


async def opt_out(session: AsyncSession, source: Source, *, by: str, reason: str | None) -> SourceOptOut:
    """``source`` is locked by the caller, who commits. Its jobs close with the reason ``source_opt_out``."""
    source.status = "opted_out"
    postings = (await session.execute(select(RawPosting.id).where(RawPosting.source_id == source.id))).scalars().all()
    closed = await withdraw(session, postings, "source_opt_out", source=SOURCE, erase_text=True)
    await session.execute(delete(RawPosting).where(RawPosting.source_id == source.id))
    record = SourceOptOut(
        source_id=source.id, core_user_id=by, reason=reason, jobs_closed=closed, completed_at=utcnow()
    )
    session.add(record)
    await session.flush()
    return record


async def erase_snapshots(slug: str) -> bool:
    """After the commit. If the bucket is down, its own 90-day rule removes what is left."""
    storage = get_storage()
    if storage is None:
        return True
    try:
        await storage.delete_source(slug)
    except StorageError as exc:
        logger.error("snapshots of %s were not deleted: %s", slug, exc)
        return False
    return True
