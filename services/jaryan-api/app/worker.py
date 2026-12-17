"""The background half of the API: outbox relay, event consumer, reminders and search index.

Run it beside the API as ``python -m app.worker``. Each part fails and retries on its own. It serves
probes and ``/metrics`` only.
"""

import asyncio
import logging
import os
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import timedelta

from fastapi import FastAPI
from fastapi.responses import PlainTextResponse
from jaryan_common.background import every, running
from jaryan_common.clock import utcnow
from jaryan_common.core_client import get_core_client
from jaryan_common.db import dispose, session_factory
from jaryan_common.events import loads, topic_of
from jaryan_common.health import health_router
from jaryan_common.models import OutboxEvent, ProcessedEvent, RateCount, ToolCall
from jaryan_common.production import check
from sqlalchemy import delete

from app import metrics
from app.background.follow_ups import find_due
from app.background.reminders import send_due
from app.core.config import settings
from app.events import consumer, relay
from app.search.client import get_opensearch_client
from app.search.indexer import index_changed
from app.search.init_index import ensure_job_index

logger = logging.getLogger("jaryan.worker")


async def relay_loop() -> None:
    from aiokafka import AIOKafkaProducer

    producer = AIOKafkaProducer(bootstrap_servers=settings.KAFKA_BOOTSTRAP, acks="all", enable_idempotence=True)
    await producer.start()
    try:
        while True:
            if not await relay.publish_pending(session_factory(), producer):
                await asyncio.sleep(1)
    finally:
        await producer.stop()


async def consume_loop() -> None:
    from aiokafka import AIOKafkaConsumer, TopicPartition

    kafka = AIOKafkaConsumer(
        *sorted({topic_of(t) for t in consumer.HANDLERS}),
        bootstrap_servers=settings.KAFKA_BOOTSTRAP,
        group_id=settings.KAFKA_GROUP_ID,
        enable_auto_commit=False,
        auto_offset_reset="earliest",
    )
    await kafka.start()
    wait = 1.0
    try:
        async for message in kafka:
            place = TopicPartition(message.topic, message.partition)
            try:
                await consumer.take(session_factory(), get_core_client(), loads(message.value))
            except ValueError as exc:  # not a CloudEvent; `take` keeps the errors of its own events
                logger.error("skipped an unreadable event at %s offset %s: %s", place, message.offset, exc)
            except Exception as exc:
                # not committed: the same event comes again, and nothing behind it overtakes it
                logger.warning("event at %s offset %s is retried in %s s: %s", place, message.offset, wait, exc)
                kafka.seek(place, message.offset)
                await asyncio.sleep(wait)
                wait = min(wait * 2, 60)
                continue
            wait = 1.0
            await kafka.commit({place: message.offset + 1})
    finally:
        await kafka.stop()


async def index_round() -> None:
    client = get_opensearch_client()
    await ensure_job_index(client)
    async with session_factory()() as db:
        while await index_changed(db, client):
            pass


async def tidy() -> None:
    """Published events and handled event ids are kept for a week, answers to an assistant for a day."""
    old = utcnow() - timedelta(days=7)
    async with session_factory()() as db:
        await db.execute(delete(OutboxEvent).where(OutboxEvent.published.is_(True), OutboxEvent.published_at < old))
        await db.execute(
            delete(ProcessedEvent).where(ProcessedEvent.processed_at < old, ProcessedEvent.pending_answer.is_(None))
        )
        await db.execute(delete(ToolCall).where(ToolCall.started_at < utcnow() - timedelta(days=1)))
        await db.execute(delete(RateCount).where(RateCount.until < utcnow()))
        await db.commit()


async def restarting(name: str, loop: Callable[[], Awaitable[None]]) -> None:
    while True:
        try:
            await loop()
        except Exception:
            logger.exception("%s stopped; starting it again in 5 s", name)
        await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    core = get_core_client()
    jobs = [
        every(60, "reminders", lambda: send_due(session_factory(), core)),
        every(300, "follow-ups", lambda: find_due(session_factory())),
        every(60, "DSR answers", lambda: consumer.answer_waiting(session_factory(), core)),
        every(3600, "clean-up", tidy),
    ]
    if settings.KAFKA_BOOTSTRAP:
        jobs += [restarting("the outbox relay", relay_loop), restarting("the event consumer", consume_loop)]
    else:
        logger.info("KAFKA_BOOTSTRAP is not set: events wait in the outbox and none are consumed")
    if settings.OPENSEARCH_URL:
        jobs.append(every(10, "search index", index_round))
    async with running(*jobs):
        yield
    if settings.OPENSEARCH_URL:
        await get_opensearch_client().close()
    await core.aclose()
    await dispose()


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
# without Kafka no event leaves and no request to delete a person arrives
check("KAFKA_BOOTSTRAP", core=True, public=("CORE_ISSUER", "PUBLIC_WEB_URL"))
app = FastAPI(title="Jaryan Worker", version=settings.APP_VERSION, lifespan=lifespan)
app.include_router(health_router("jaryan-worker"))


@app.get("/metrics", include_in_schema=False)
async def prometheus() -> PlainTextResponse:
    async with session_factory()() as db:
        return PlainTextResponse(await metrics.numbers(db), media_type="text/plain; version=0.0.4")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=settings.HOST, port=int(os.environ.get("PORT", "9311")))
