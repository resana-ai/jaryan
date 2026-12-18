"""Time as the database stores it: UTC without an offset."""

from datetime import UTC, datetime


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def to_utc(value: datetime) -> datetime:
    """Any datetime a client sends, as naive UTC. One without an offset is read as UTC."""
    return value.astimezone(UTC).replace(tzinfo=None) if value.tzinfo else value


def iso(value: datetime | None) -> str | None:
    return f"{value.isoformat()}Z" if value else None
