"""Job alerts of the signed-in person."""

from typing import Annotated, Any, Literal

from fastapi import APIRouter, status
from jaryan_common.errors import Problem
from jaryan_common.matching import JobFilters
from jaryan_common.models import Alert, AlertDelivery
from pydantic import BaseModel, Field
from sqlalchemy import select, update

from app.core.deps import AlertsReader, AlertsWriter, Db, parse_id
from app.schemas.types import Utc
from app.services import alerts as service
from app.services import people

router = APIRouter(prefix="/alerts", tags=["Alerts"])

VALID_FREQUENCIES = list(service.FREQUENCIES)
VALID_CHANNELS = list(service.CHANNELS)
Frequency = Literal["instant", "daily", "weekly"]
Weekday = Literal["saturday", "sunday", "monday", "tuesday", "wednesday", "thursday", "friday"]
Hour = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]


class AlertCreate(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    query: str | None = Field(default=None, max_length=200)
    filters: JobFilters = Field(default_factory=JobFilters)
    frequency: Frequency = "instant"
    channels: list[str] = Field(default=["in_app"], max_length=5)
    timezone: str = "Asia/Tehran"
    daily_hour: Hour = "09:00"
    weekly_day: Weekday = "saturday"
    hourly_cap: int = Field(default=10, ge=1, le=60)


class AlertUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    query: str | None = Field(default=None, max_length=200)
    filters: JobFilters | None = None
    frequency: Frequency | None = None
    channels: list[str] | None = Field(default=None, max_length=5)
    active: bool | None = None
    timezone: str | None = None
    daily_hour: Hour | None = None
    weekly_day: Weekday | None = None
    hourly_cap: int | None = Field(default=None, ge=1, le=60)


class AlertResponse(BaseModel):
    id: str
    name: str
    query: str | None
    filters: dict[str, Any]
    frequency: str
    channels: list[str]
    active: bool
    timezone: str
    daily_hour: str | None
    weekly_day: str | None
    hourly_cap: int
    estimated_weekly_matches: int | None
    matches_count: int
    last_matched_at: Utc | None
    last_delivered_at: Utc | None
    created_at: Utc
    updated_at: Utc


def to_response(alert: Alert) -> AlertResponse:
    return AlertResponse(id=str(alert.id), **{f: getattr(alert, f) for f in AlertResponse.model_fields if f != "id"})


async def _own(db: Db, principal: AlertsReader, alert_id: str) -> Alert:
    user = await people.local_user(db, principal)
    alert = (
        await db.execute(
            select(Alert).where(Alert.id == parse_id(alert_id, "alert-not-found"), Alert.user_id == user.id)
        )
    ).scalar_one_or_none()
    if alert is None:
        raise Problem(404, "alert-not-found")
    return alert


@router.get("", response_model=list[AlertResponse])
async def list_alerts(db: Db, principal: AlertsReader) -> list[AlertResponse]:
    user = await people.local_user(db, principal)
    rows = await db.execute(select(Alert).where(Alert.user_id == user.id).order_by(Alert.created_at.desc()).limit(1000))
    return [to_response(a) for a in rows.scalars()]


class PreviewIn(BaseModel):
    query: str | None = Field(default=None, max_length=200)
    filters: JobFilters = Field(default_factory=JobFilters)


class PreviewOut(BaseModel):
    estimated_weekly_matches: int


@router.post("/preview", response_model=PreviewOut)
async def preview(body: PreviewIn, db: Db, _: AlertsReader) -> PreviewOut:
    return PreviewOut(estimated_weekly_matches=await service.estimate(db, body.query, body.filters))


@router.post("", response_model=AlertResponse, status_code=status.HTTP_201_CREATED)
async def create_alert(body: AlertCreate, db: Db, principal: AlertsWriter) -> AlertResponse:
    service.check_timezone(body.timezone)
    values = body.model_dump(exclude={"filters"}) | {"channels": service.check_channels(body.channels)}
    user = await people.local_user(db, principal, lock=True)
    return to_response(await service.create(db, user, values, body.filters))


@router.get("/{alert_id}", response_model=AlertResponse)
async def get_alert(alert_id: str, db: Db, principal: AlertsReader) -> AlertResponse:
    return to_response(await _own(db, principal, alert_id))


@router.put("/{alert_id}", response_model=AlertResponse, include_in_schema=False)
@router.patch("/{alert_id}", response_model=AlertResponse)
async def update_alert(alert_id: str, body: AlertUpdate, db: Db, principal: AlertsWriter) -> AlertResponse:
    user = await people.local_user(db, principal, lock=True)
    alert = await _own(db, principal, alert_id)
    changes = {k: v for k, v in body.model_dump(exclude_unset=True, exclude={"filters"}).items()}
    for field in ("name", "frequency", "channels", "active", "timezone", "hourly_cap"):
        if field in changes and changes[field] is None:
            del changes[field]
    if "channels" in changes:
        changes["channels"] = service.check_channels(changes["channels"])
    if "timezone" in changes:
        service.check_timezone(changes["timezone"])
    was_instant = alert.active and alert.frequency == "instant"
    for field, value in changes.items():
        setattr(alert, field, value)
    if alert.active and alert.frequency == "instant" and not was_instant:
        with db.no_autoflush:
            await service.check_quota(db, user, besides=alert)
    if body.filters is not None:
        alert.filters = body.filters.model_dump(mode="json", exclude_defaults=True)
    if body.filters is not None or "query" in changes:
        alert.estimated_weekly_matches = await service.estimate(db, alert.query, JobFilters(**alert.filters))
    await db.flush()
    if "channels" in changes or not alert.active:
        # A later re-enable must not revive deliveries the person just cancelled.
        withdrawn = update(AlertDelivery).where(
            AlertDelivery.alert_id == alert.id, AlertDelivery.user_id == user.id, AlertDelivery.status == "pending"
        )
        if alert.active:
            withdrawn = withdrawn.where(AlertDelivery.channel.not_in(alert.channels))
        await db.execute(withdrawn.values(status="failed", error="delivery cancelled by the owner"))
    return to_response(alert)


@router.delete("/{alert_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_alert(alert_id: str, db: Db, principal: AlertsWriter) -> None:
    await db.delete(await _own(db, principal, alert_id))
