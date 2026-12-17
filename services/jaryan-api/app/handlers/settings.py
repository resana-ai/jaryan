"""Preferences of the signed-in person. An agent cannot read or change them."""

from typing import Annotated, Any, Literal

from fastapi import APIRouter
from jaryan_common.models import UserSettings as Row
from pydantic import BaseModel, Field

from app.core.deps import Db, SettingsReader, SettingsWriter
from app.schemas.types import Utc
from app.services import people
from app.services.alerts import check_timezone

router = APIRouter(prefix="/settings", tags=["Settings"])

VALID_LOCALES = ["fa", "en"]
VALID_CURRENCIES = ["IRR", "Toman"]
VALID_TIMEZONES = ["Asia/Tehran", "Asia/Dubai", "Europe/Istanbul", "Europe/Berlin", "Europe/London", "UTC"]
VALID_CALENDAR_TYPES = ["jalali", "gregorian"]
VALID_THEMES = ["day", "night", "dark-blue"]
Hour = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]


class SettingsUpdate(BaseModel):
    """Only the fields sent are changed."""

    locale: Literal["fa", "en"] | None = None
    timezone: str | None = None
    currency: Literal["IRR", "Toman"] | None = None
    calendar_type: Literal["jalali", "gregorian"] | None = None
    theme: Literal["day", "night", "dark-blue"] | None = None
    comms_enabled: bool | None = None
    comms_quiet_hours_start: Hour | None = None
    comms_quiet_hours_end: Hour | None = None


class SettingsResponse(BaseModel):
    locale: str
    timezone: str
    currency: str
    calendar_type: str
    theme: str
    comms_enabled: bool
    comms_quiet_hours_start: str | None
    comms_quiet_hours_end: str | None
    updated_at: Utc


def to_response(row: Row) -> SettingsResponse:
    return SettingsResponse(
        locale=row.locale,
        timezone=row.timezone,
        currency=row.currency,
        calendar_type=row.calendar_type,
        theme=row.theme,
        comms_enabled=row.comms_enabled,
        comms_quiet_hours_start=row.quiet_hours_start,
        comms_quiet_hours_end=row.quiet_hours_end,
        updated_at=row.updated_at,
    )


@router.get("", response_model=SettingsResponse)
async def get_settings(db: Db, principal: SettingsReader) -> SettingsResponse:
    return to_response(await people.settings_of(db, await people.local_user(db, principal)))


@router.patch("", response_model=SettingsResponse)
@router.put("", response_model=SettingsResponse, include_in_schema=False)
async def update_settings(body: SettingsUpdate, db: Db, principal: SettingsWriter) -> SettingsResponse:
    row = await people.settings_of(db, await people.local_user(db, principal))
    changes: dict[str, Any] = body.model_dump(exclude_unset=True)
    if changes.get("timezone") is not None:
        check_timezone(changes["timezone"])
    names = {"comms_quiet_hours_start": "quiet_hours_start", "comms_quiet_hours_end": "quiet_hours_end"}
    for field, value in changes.items():
        if value is not None or field in names:  # quiet hours can be switched off with null
            setattr(row, names.get(field, field), value)
    await db.flush()
    return to_response(row)
