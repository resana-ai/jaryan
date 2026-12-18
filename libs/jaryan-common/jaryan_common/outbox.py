"""Events are written in the same transaction as the change they announce; the relay publishes them later."""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from jaryan_common.events import make_event
from jaryan_common.models import CanonicalJob, OutboxEvent

QUALITY = {1: "flagged", 2: "standard", 3: "verified"}
CLOSE_REASONS = frozenset({"source_removed", "expired", "filled", "source_opt_out", "scam"})


def emit(session: AsyncSession, type_: str, *, subject: str, data: dict[str, Any], source: str) -> OutboxEvent:
    event = make_event(type_, subject=subject, data=data, source=source)
    kind, _, ident = subject.partition("/")
    row = OutboxEvent(event_type=type_, aggregate_type=kind, aggregate_id=ident, payload=event)
    session.add(row)
    return row


def about_person(session: AsyncSession, type_: str, core_user_id: str | None, **data: str) -> None:
    """For Core, which decides where a person hears of it: in the app, by e-mail or in a chat. Ids and states only."""
    if core_user_id:
        ident = data.get("card_id") or data["job_id"]
        kind = "card" if "card_id" in data else "job"
        emit(session, type_, subject=f"{kind}/{ident}", source="jaryan-api", data={"user_id": core_user_id, **data})


def job_indexed(session: AsyncSession, job: CanonicalJob, *, source: str) -> OutboxEvent:
    return emit(
        session,
        "jaryan.job.indexed",
        subject=f"job/{job.id}",
        source=source,
        data={
            "job_id": str(job.id),
            "version": job.version,
            "status": job.status,
            "employer_id": str(job.employer_id) if job.employer_id else None,
            "remote_mode": job.remote_mode,
            "quality_tier": QUALITY[job.quality_tier],
            "redistribution": "allowed" if job.redistribution else "not_allowed",
        },
    )


def job_updated(
    session: AsyncSession, job: CanonicalJob, changed: list[str], *, source: str, reposted: bool = False
) -> OutboxEvent:
    return emit(
        session,
        "jaryan.job.updated",
        subject=f"job/{job.id}",
        source=source,
        data={
            "job_id": str(job.id),
            "version": job.version,
            "changed_fields": sorted(changed),
            "reposted": reposted,
        },
    )


def job_closed(session: AsyncSession, job: CanonicalJob, reason: str, *, source: str) -> OutboxEvent:
    if reason not in CLOSE_REASONS:
        raise ValueError(f"unknown close reason {reason}")
    return emit(
        session,
        "jaryan.job.closed",
        subject=f"job/{job.id}",
        source=source,
        data={"job_id": str(job.id), "version": job.version, "reason": reason},
    )
