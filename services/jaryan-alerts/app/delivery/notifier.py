"""Sends waiting deliveries through Core. A row says ``sent`` only when Core took the message."""

import logging
import os
import uuid
from datetime import timedelta

from jaryan_common.clock import utcnow
from jaryan_common.core_client import CoreClient, CoreError
from jaryan_common.models import SCAM_HIDDEN, Alert, AlertDelivery, CanonicalJob, User, UserSettings
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.delivery import messages
from app.delivery.messages import Message
from app.delivery.schedule import in_quiet_hours, last_digest

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 5
STALE = timedelta(days=8)  # longer than a weekly digest waits


def _web() -> str:
    return os.environ.get("PUBLIC_WEB_URL", "http://localhost:3310").rstrip("/")


async def _send(core: CoreClient, user: User, channel: str, message: Message, *, key: str, locale: str) -> None:
    """Raises ``CoreError`` unless Core accepted the message for this person."""
    if channel == "email":
        address = (await core.user(str(user.core_user_id))).get("email")
        if not address:
            raise CoreError(404, "the person has no email in Core")
        body = f"{message.body}\n\n{message.link}"
        await core.send_email(to=address, subject=message.title, body=body, key=key, locale=locale)
    elif channel == "in_app":
        accepted = await core.notify(
            user_id=str(user.core_user_id),
            kind="alert",
            title={"fa": message.title, "en": message.title},
            body={"fa": message.body, "en": message.body},
            link=message.link,
            key=key,
        )
        if not accepted:
            raise CoreError(404, "Core does not know this person as a Jaryan user")
    else:
        raise CoreError(409, f"{channel} is not linked to this account")


async def _attempt(
    core: CoreClient, user: User, rows: list[AlertDelivery], channel: str, message: Message, *, key: str, locale: str
) -> bool:
    try:
        await _send(core, user, channel, message, key=key, locale=locale)
    except CoreError as exc:
        for row in rows:
            row.attempts += 1
            row.error = exc.detail[:500]
            # an outage is waited out; a refusal is not repeated for ever
            if exc.status != 503 and row.attempts >= MAX_ATTEMPTS:
                row.status = "failed"
        logger.warning("alert %s was not delivered by %s: %s", rows[0].alert_id, channel, exc.detail)
        return False
    for row in rows:
        row.status, row.sent_at, row.error = "sent", utcnow(), None
    return True


async def _is_instant(session: AsyncSession, alert: Alert, settings: UserSettings | None) -> bool:
    """After a downgrade the oldest instant alerts stay instant and the others become daily."""
    if alert.frequency != "instant":
        return False
    quota = settings.instant_alerts_quota if settings else None
    if quota is None:
        return True
    older = await session.scalar(
        select(func.count()).where(
            Alert.user_id == alert.user_id,
            Alert.active.is_(True),
            Alert.frequency == "instant",
            Alert.created_at < alert.created_at,
        )
    )
    return (older or 0) < quota


async def _deliver(session: AsyncSession, core: CoreClient, alert: Alert) -> int:
    user = (await session.execute(select(User).where(User.id == alert.user_id))).scalar_one()
    settings = (await session.execute(select(UserSettings).where(UserSettings.user_id == user.id))).scalar_one_or_none()
    rows = await session.execute(
        select(AlertDelivery, CanonicalJob)
        .join(CanonicalJob, CanonicalJob.id == AlertDelivery.job_id)
        .where(AlertDelivery.alert_id == alert.id, AlertDelivery.status == "pending")
        .options(selectinload(CanonicalJob.sources))
        .order_by(AlertDelivery.created_at, AlertDelivery.id)
    )
    now = utcnow()
    waiting: list[tuple[AlertDelivery, CanonicalJob]] = []
    for row, job in rows.all():
        reason = None
        if not alert.active or (settings and not settings.comms_enabled):
            reason = "notifications are switched off"
        elif row.channel not in (alert.channels or ()):
            reason = "delivery channel removed before dispatch"
        elif job.status != "active" or job.scam_score >= SCAM_HIDDEN:
            reason = "the job closed before the message went out"
        elif row.created_at < now - STALE:
            reason = "it could not be sent in time"
        if reason:
            row.status, row.error = "failed", reason
        else:
            waiting.append((row, job))
    if not waiting:
        return 0
    if settings and in_quiet_hours(settings.quiet_hours_start, settings.quiet_hours_end, settings.timezone, now):
        return 0
    locale = settings.locale if settings and settings.locale in ("fa", "en") else "fa"
    sent = 0

    if await _is_instant(session, alert, settings):
        used = await session.scalar(
            select(func.count(func.distinct(AlertDelivery.job_id))).where(
                AlertDelivery.alert_id == alert.id,
                AlertDelivery.status == "sent",
                AlertDelivery.sent_at > now - timedelta(hours=1),
            )
        )
        room = alert.hourly_cap - (used or 0)
        jobs = list(dict.fromkeys(job.id for _, job in waiting))[: max(room, 0)]
        for row, job in waiting:
            if job.id in jobs:
                message = messages.instant(job, alert_name=alert.name, locale=locale, web=_web())
                key = f"alert-{row.id}"
                sent += await _attempt(core, user, [row], row.channel, message, key=key, locale=locale)
    else:
        frequency = "weekly" if alert.frequency == "weekly" else "daily"
        due = last_digest(frequency, alert.daily_hour, alert.weekly_day, alert.timezone, now)
        ready = [(row, job) for row, job in waiting if row.created_at <= due]
        for channel in dict.fromkeys(row.channel for row, _ in ready):
            mine = [(row, job) for row, job in ready if row.channel == channel]
            message = messages.digest([job for _, job in mine], alert_name=alert.name, locale=locale, web=_web())
            key = messages.digest_key(alert.id, channel, due)
            sent += await _attempt(core, user, [row for row, _ in mine], channel, message, key=key, locale=locale)
    if sent:
        alert.last_delivered_at = utcnow()
    return sent


async def deliver_all(sessions: async_sessionmaker[AsyncSession], core: CoreClient) -> int:
    """One round over every alert with something waiting, each in its own transaction. Returns messages sent."""
    async with sessions() as session:
        rows = await session.execute(select(AlertDelivery.alert_id).where(AlertDelivery.status == "pending").distinct())
        ids: list[uuid.UUID] = list(rows.scalars())
    sent = 0
    for alert_id in ids:
        async with sessions() as session:
            alert = (
                await session.execute(
                    select(Alert).where(Alert.id == alert_id).with_for_update(skip_locked=True, key_share=True)
                )
            ).scalar_one_or_none()
            if alert is None:  # deleted, or another worker has it
                continue
            sent += await _deliver(session, core, alert)
            await session.commit()
    return sent
