"""Alerts of one person: creation within the plan, and a real estimate of how much an alert will match."""

import logging
from datetime import timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from jaryan_common.clock import utcnow
from jaryan_common.errors import Problem
from jaryan_common.matching import JobFilters, conditions, visible
from jaryan_common.models import Alert, CanonicalJob, User
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import people

logger = logging.getLogger(__name__)
FREQUENCIES = ("instant", "daily", "weekly")
CHANNELS = ("telegram", "bale", "email", "push", "in_app")
# What Core can deliver to a person of Jaryan today. Telegram and Bale need a chat linked to the person's account
# and push needs a registered device; Core offers a product neither yet, so choosing them is refused, not dropped.
DELIVERABLE = frozenset({"email", "in_app"})
WEEKDAYS = ("saturday", "sunday", "monday", "tuesday", "wednesday", "thursday", "friday")


def check_channels(channels: list[str]) -> list[str]:
    if not channels:
        raise Problem(422, "invalid-request", "Choose at least one channel")
    for channel in channels:
        if channel not in CHANNELS:
            raise Problem(422, "invalid-request", f"Unknown channel {channel}")
        if channel not in DELIVERABLE:
            raise Problem(409, "channel-not-linked", f"{channel} is not linked to this account", channel=channel)
    return list(dict.fromkeys(channels))


def check_timezone(name: str) -> str:
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise Problem(422, "invalid-request", f"Unknown time zone {name}") from exc
    return name


async def estimate(db: AsyncSession, query: str | None, filters: JobFilters) -> int:
    """How many jobs of the last seven days this alert would have matched."""
    found = await db.scalar(
        select(func.count())
        .select_from(CanonicalJob)
        .where(visible(), CanonicalJob.first_seen_at >= utcnow() - timedelta(days=7), *conditions(query, filters))
    )
    return found or 0


async def check_quota(db: AsyncSession, user: User, *, besides: Alert | None = None) -> None:
    """Call with the user row locked, so that two requests cannot both take the last place."""
    settings = await people.limits_of(db, user)
    if settings.instant_alerts_quota is None:
        return
    query = select(func.count()).where(Alert.user_id == user.id, Alert.active.is_(True), Alert.frequency == "instant")
    if besides is not None:
        query = query.where(Alert.id != besides.id)
    if (await db.scalar(query) or 0) >= settings.instant_alerts_quota:
        raise Problem(
            403,
            "alert-quota-exceeded",
            "Daily and weekly alerts are still possible",
            limit=settings.instant_alerts_quota,
        )


def name_for(query: str | None, filters: JobFilters) -> str:
    parts = [query or "", " ".join(filters.location_city), " ".join(filters.skills[:3])]
    return " · ".join(p for p in parts if p)[:80] or "همهٔ آگهی‌ها"


async def create(db: AsyncSession, user: User, values: dict[str, Any], filters: JobFilters) -> Alert:
    """``user`` must be locked."""
    if values["frequency"] == "instant":
        await check_quota(db, user)
    alert = Alert(
        user_id=user.id,
        **{**values, "name": values.get("name") or name_for(values.get("query"), filters)},
        filters=filters.model_dump(mode="json", exclude_defaults=True),
        estimated_weekly_matches=await estimate(db, values.get("query"), filters),
    )
    db.add(alert)
    await db.flush()
    return alert
