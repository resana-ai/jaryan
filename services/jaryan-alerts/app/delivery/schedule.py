"""When a message may go out. Pure functions: every time is UTC without an offset, as the database stores it."""

import logging
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

logger = logging.getLogger(__name__)
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        logger.warning("unknown time zone %s; Tehran is used", name)
        return ZoneInfo("Asia/Tehran")


def _clock(value: str) -> time:
    hour, minute = value.split(":")
    return time(int(hour), int(minute))


def in_quiet_hours(start: str | None, end: str | None, timezone: str, now: datetime) -> bool:
    """``now`` with an offset is accepted too. A window such as 23:00–07:30 runs over midnight."""
    if not start or not end:
        return False
    local = (now if now.tzinfo else now.replace(tzinfo=UTC)).astimezone(_zone(timezone)).time()
    first, last = _clock(start), _clock(end)
    if first <= last:
        return first <= local < last
    return local >= first or local < last


def last_digest(frequency: str, hour: str | None, weekday: str | None, timezone: str, now: datetime) -> datetime:
    """The latest moment at or before ``now`` when a digest was due."""
    zone = _zone(timezone)
    local = now.replace(tzinfo=UTC).astimezone(zone)
    at = _clock(hour or "09:00")
    due = datetime.combine(local.date(), at, zone)
    if frequency == "weekly":
        due -= timedelta(days=(local.weekday() - WEEKDAYS.index(weekday or "saturday")) % 7)
        if due > local:
            due -= timedelta(days=7)
    elif due > local:
        due -= timedelta(days=1)
    return due.astimezone(UTC).replace(tzinfo=None)
