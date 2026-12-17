"""Matches new jobs with alerts. A match is stored as waiting deliveries in the same transaction as its event."""

import logging
import uuid
from datetime import timedelta

from jaryan_common.clock import utcnow
from jaryan_common.matching import JobFilters, job_matches
from jaryan_common.models import SCAM_HIDDEN, Alert, AlertDelivery, CanonicalJob, DismissedJob, User
from jaryan_common.outbox import emit
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

logger = logging.getLogger(__name__)
SOURCE = "jaryan-alerts"
NEWS_FOR = timedelta(days=14)  # the first read of a source brings old postings, and nobody wants those as news


def filters_of(alert: Alert) -> JobFilters | None:
    try:
        return JobFilters(**(alert.filters or {}))
    except ValidationError:
        logger.warning("alert %s has filters that cannot be read; it matches nothing", alert.id)
        return None


async def _match(session: AsyncSession, job: CanonicalJob) -> int:
    rows = await session.execute(
        select(AlertDelivery.user_id, AlertDelivery.channel).where(AlertDelivery.job_id == job.id)
    )
    told = {(user_id, channel) for user_id, channel in rows}
    unwanted = set((await session.execute(select(DismissedJob.user_id).where(DismissedJob.job_id == job.id))).scalars())
    alerts = await session.stream(
        select(Alert, User.core_user_id)
        .join(User, User.id == Alert.user_id)
        .where(Alert.active.is_(True), User.core_user_id.is_not(None), User.is_active.is_(True))
        .order_by(Alert.created_at)
        .execution_options(yield_per=500)
    )
    matched = 0
    async for alert, core_user_id in alerts:
        filters = filters_of(alert)
        if alert.user_id in unwanted or filters is None or not job_matches(job, alert.query, filters):
            continue
        # a person with two alerts for one job hears of it once
        channels = [c for c in alert.channels or [] if (alert.user_id, c) not in told]
        if not channels:
            continue
        for channel in channels:
            told.add((alert.user_id, channel))
            session.add(
                AlertDelivery(id=uuid.uuid4(), alert_id=alert.id, user_id=alert.user_id, job_id=job.id, channel=channel)
            )
        alert.matches_count += 1
        alert.last_matched_at = utcnow()
        emit(
            session,
            "jaryan.alert.matched",
            subject=f"alert/{alert.id}",
            source=SOURCE,
            data={
                "alert_id": str(alert.id),
                "user_id": core_user_id,
                "job_id": str(job.id),
                "mode": "instant" if alert.frequency == "instant" else "digest",
            },
        )
        matched += 1
    return matched


async def match_next(sessions: async_sessionmaker[AsyncSession]) -> bool:
    """One job that no alert has seen, in one transaction. ``False`` when there is none."""
    async with sessions() as session:
        job = (
            await session.execute(
                select(CanonicalJob)
                .where(CanonicalJob.alerts_checked_at.is_(None))
                .order_by(CanonicalJob.first_seen_at)
                .limit(1)
                .with_for_update(skip_locked=True)
            )
        ).scalar_one_or_none()
        if job is None:
            return False
        public = job.status == "active" and job.scam_score < SCAM_HIDDEN
        if public and job.published_at >= utcnow() - NEWS_FOR:
            matched = await _match(session, job)
            logger.info("job %s matched %s alerts", job.id, matched)
        job.alerts_checked_at = utcnow()
        await session.commit()
        return True


async def match_all(sessions: async_sessionmaker[AsyncSession]) -> int:
    done = 0
    while await match_next(sessions):
        done += 1
    return done
