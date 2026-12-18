"""Closes jobs that no source has shown for a while. ``python -m app.pipeline.expire`` for one round."""

import asyncio
import logging
import os
from datetime import timedelta

from jaryan_common.clock import utcnow
from jaryan_common.closing import close
from jaryan_common.db import dispose, session_factory
from jaryan_common.models import CanonicalJob
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.pipeline.processor import SOURCE

EXPIRE_AFTER = timedelta(days=int(os.environ.get("JOB_EXPIRE_DAYS", "45")))


async def expire(sessions: async_sessionmaker[AsyncSession], *, batch: int = 200) -> int:
    closed = 0
    while True:
        async with sessions() as session:
            rows = await session.execute(
                select(CanonicalJob)
                .where(CanonicalJob.status == "active", CanonicalJob.last_seen_at < utcnow() - EXPIRE_AFTER)
                .limit(batch)
                .with_for_update(skip_locked=True)
            )
            jobs = rows.scalars().all()
            for job in jobs:
                close(session, job, "expired", source=SOURCE)
            await session.commit()
        closed += len(jobs)
        if len(jobs) < batch:
            return closed


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    logging.getLogger(__name__).info("%s jobs expired", await expire(session_factory()))
    await dispose()


if __name__ == "__main__":
    asyncio.run(main())
