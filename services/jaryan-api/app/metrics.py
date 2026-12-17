"""Three numbers for Prometheus, read from the database by whoever answers ``/metrics``.

The worker answers it, because the public address of the API reaches everything the API answers.
Alerts: deploy/helm/jaryan/templates/prometheusrule.yaml.
"""

from jaryan_common.clock import utcnow
from jaryan_common.models import OutboxEvent, ProcessedEvent
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession


def text(data_requests: int, entries: int, oldest: float) -> str:
    return (
        "# HELP jaryan_refused Refused, so set aside or still open; see docs/runbooks/event-relay.md\n"
        "# TYPE jaryan_refused gauge\n"
        f'jaryan_refused{{kind="data_request"}} {data_requests}\n'
        f'jaryan_refused{{kind="entry"}} {entries}\n'
        "# HELP jaryan_outbox_oldest_waiting_seconds Age of the oldest row that still waits\n"
        "# TYPE jaryan_outbox_oldest_waiting_seconds gauge\n"
        f"jaryan_outbox_oldest_waiting_seconds {oldest:.0f}\n"
    )


async def numbers(db: AsyncSession) -> str:
    count = select(func.count())
    open_requests = await db.scalar(count.where(ProcessedEvent.pending_answer.is_not(None)))
    aside = await db.scalar(count.where(OutboxEvent.set_aside_at.is_not(None)))
    passed_over = await db.scalar(
        count.where(ProcessedEvent.last_error.is_not(None), ProcessedEvent.pending_answer.is_(None))
    )
    oldest = select(func.min(OutboxEvent.created_at))
    first = await db.scalar(oldest.where(OutboxEvent.published.is_(False), OutboxEvent.set_aside_at.is_(None)))
    age = (utcnow() - first).total_seconds() if first else 0
    return text(open_requests or 0, (aside or 0) + (passed_over or 0), age)
