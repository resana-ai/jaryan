"""Publishes the outbox to Kafka, in order and at least once."""

import json
import logging
from typing import Protocol

from jaryan_common.clock import utcnow
from jaryan_common.events import topic_of
from jaryan_common.models import OutboxEvent
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.events.refusals import lasting

logger = logging.getLogger(__name__)
AWAY = 3  # so many different records in a row were not taken: it is the broker, not the records


class Producer(Protocol):
    async def send_and_wait(self, topic: str, value: bytes, key: bytes) -> object: ...


async def publish_pending(sessions: async_sessionmaker[AsyncSession], producer: Producer, *, batch: int = 100) -> int:
    """Send waiting events oldest first. One that can never be sent is set aside. One that was not taken holds back
    only the later ones of its record."""
    sent = failed = 0
    held: set[str] = set()
    async with sessions() as db:
        stmt = (
            select(OutboxEvent)
            .where(OutboxEvent.published.is_(False), OutboxEvent.set_aside_at.is_(None))
            .order_by(OutboxEvent.created_at, OutboxEvent.id)
            .limit(batch)
            .with_for_update()
        )
        # If failed keys fill a whole page, the next unrelated record must still get a turn.
        for _ in range(AWAY):
            page = stmt.where(OutboxEvent.aggregate_id.not_in(held)) if held else stmt
            rows = (await db.scalars(page)).all()
            for row in rows:
                if row.aggregate_id in held:
                    continue
                try:
                    await producer.send_and_wait(
                        topic_of(row.event_type),
                        json.dumps(row.payload, ensure_ascii=False).encode(),
                        key=row.aggregate_id.encode(),
                    )
                except Exception as exc:
                    row.attempts += 1
                    row.last_error = (str(exc) or type(exc).__name__)[:500]
                    if lasting(exc):
                        row.set_aside_at = utcnow()
                        logger.error("event %s set aside, it can never be sent: %s", row.id, row.last_error)
                        continue
                    logger.warning("event %s was not published: %s", row.id, row.last_error)
                    held.add(row.aggregate_id)
                    failed += 1
                    if failed == AWAY:
                        break
                    continue
                row.published, row.published_at, row.last_error = True, utcnow(), None
                sent, failed = sent + 1, 0
            if sent or not failed or failed >= AWAY or len(rows) < batch:
                break
            await db.flush()
        await db.commit()
    return sent
