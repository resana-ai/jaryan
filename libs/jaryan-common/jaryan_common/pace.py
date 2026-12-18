"""How often one person may ask for something costly. Counted in the database, so every replica sees the same number."""

import hashlib
import hmac
import os
from datetime import timedelta

from sqlalchemy import case
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from jaryan_common.clock import utcnow
from jaryan_common.errors import Problem
from jaryan_common.models import RateCount


async def allow(db: AsyncSession, what: str, who: str, *, most: int, seconds: int = 60) -> None:
    """First thing in a handler: it commits, which also gives the connection back before any slow call.

    ``who`` is stored as a keyed hash only, and the row goes within the hour.
    """
    secret = os.environ.get("CORE_CLIENT_SECRET", "").encode()
    key = hmac.new(secret, f"{what}:{who}".encode(), hashlib.sha256).hexdigest()
    now = utcnow()
    until, over = now + timedelta(seconds=seconds), RateCount.until <= now
    count = await db.scalar(
        insert(RateCount)
        .values(key=key, until=until, count=1)
        .on_conflict_do_update(
            index_elements=["key"],
            set_={
                "count": case((over, 1), else_=RateCount.count + 1),
                "until": case((over, until), else_=RateCount.until),
            },
        )
        .returning(RateCount.count)
    )
    await db.commit()
    if (count or 0) > most:
        raise Problem(429, "rate-limited", headers={"Retry-After": str(seconds)})
