"""Who is signed in, their plan limits, tracker integrations, export and erasure."""

from typing import Literal, get_args

from fastapi import APIRouter, Response, status
from jaryan_common.core_client import CoreError, get_core_client
from jaryan_common.errors import Problem
from jaryan_common.models import Alert, UserIntegration
from pydantic import BaseModel
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert

from app.core.deps import Db, SettingsReader, SettingsWriter
from app.schemas.types import Utc
from app.services import people, privacy, tracker

router = APIRouter(prefix="/me", tags=["Me"])
Kind = Literal["core_applications", "jooya_applications", "vaght_meetings", "sohbat_practice", "vitrin_resumes"]
KINDS: tuple[Kind, ...] = get_args(Kind)


class Workspace(BaseModel):
    id: str
    name: str


class Me(BaseModel):
    id: str
    name: str
    org_id: str | None  # the selected workspace, else their first
    orgs: list[Workspace]
    is_staff: bool  # may open the review queue and the sources desk


@router.get("", response_model=Me)
async def who_am_i(principal: SettingsReader) -> Me:
    """The signed-in person. Jaryan itself works without a workspace, so it also answers while Core is away."""
    try:
        known = await get_core_client().user(principal.sub)
    except CoreError:
        known = {}
    orgs = [Workspace(id=org["id"], name=org["name"]) for org in known.get("orgs") or []]
    selected = principal.org_id if any(org.id == principal.org_id for org in orgs) else None
    return Me(
        id=principal.sub,
        name=known.get("name") or principal.name or "",
        org_id=selected or (orgs[0].id if orgs else None),
        orgs=orgs,
        is_staff="jaryan.ops:read" in principal.scopes,
    )


class Limit(BaseModel):
    used: int
    limit: int | None  # null: without a limit


class Entitlements(BaseModel):
    alerts_instant: Limit
    tracker_max_items: Limit
    checked_at: Utc | None  # when Core last confirmed these limits; null: the free plan, not confirmed yet


@router.get("/entitlements", response_model=Entitlements)
async def entitlements(db: Db, principal: SettingsReader) -> Entitlements:
    await people.limits_ahead(db, principal.sub)
    user = await people.local_user(db, principal)
    limits = await people.limits_of(db, user)
    instant = await db.scalar(
        select(func.count()).where(Alert.user_id == user.id, Alert.active.is_(True), Alert.frequency == "instant")
    )
    return Entitlements(
        alerts_instant=Limit(used=instant or 0, limit=limits.instant_alerts_quota),
        tracker_max_items=Limit(used=await tracker.active_count(db, user.id), limit=limits.tracker_cards_limit),
        checked_at=limits.limits_checked_at,
    )


class Integration(BaseModel):
    kind: Kind
    enabled: bool


async def _integrations(db: Db, principal: SettingsReader) -> list[Integration]:
    user = await people.local_user(db, principal)
    rows = await db.execute(
        select(UserIntegration.kind).where(UserIntegration.user_id == user.id, UserIntegration.enabled.is_(True))
    )
    on = set(rows.scalars())
    return [Integration(kind=kind, enabled=kind in on) for kind in KINDS]


@router.get("/integrations", response_model=list[Integration])
async def list_integrations(db: Db, principal: SettingsReader) -> list[Integration]:
    return await _integrations(db, principal)


@router.put("/integrations/{kind}", response_model=list[Integration])
async def enable_integration(kind: Kind, db: Db, principal: SettingsWriter) -> list[Integration]:
    """Let applications, meetings and practice from other products appear in the tracker. Off until asked for."""
    user = await people.local_user(db, principal)
    await db.execute(
        insert(UserIntegration)
        .values(user_id=user.id, kind=kind, enabled=True)
        .on_conflict_do_update(constraint="uq_user_integration", set_={"enabled": True})
    )
    return await _integrations(db, principal)


@router.delete("/integrations/{kind}", status_code=status.HTTP_204_NO_CONTENT)
async def disable_integration(kind: Kind, db: Db, principal: SettingsWriter) -> None:
    """Cards already made stay; they no longer change by themselves."""
    user = await people.local_user(db, principal)
    await db.execute(delete(UserIntegration).where(UserIntegration.user_id == user.id, UserIntegration.kind == kind))


@router.get("/export.json")
async def export(db: Db, principal: SettingsReader) -> Response:
    data = await privacy.export(db, {"user_id": principal.sub})
    return Response(
        privacy.as_file(data),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="jaryan-export.json"', "Cache-Control": "no-store"},
    )


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def erase(db: Db, principal: SettingsWriter) -> None:
    """Erase everything Jaryan holds about the person. Their Resana account is closed in Core, not here."""
    try:
        await privacy.erase(db, {"user_id": principal.sub})
    except CoreError as exc:  # files of the person's cards are in Core
        raise Problem(503, "core-unavailable") from exc
