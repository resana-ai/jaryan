"""The application tracker of the signed-in person."""

import uuid
from datetime import date, datetime
from enum import Enum
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Header, Query, Response, status
from jaryan_common.clock import to_utc, utcnow
from jaryan_common.core_auth import Principal
from jaryan_common.errors import Problem
from jaryan_common.models import TrackerItem
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import func, select

from app.core.deps import Db, Locale, TrackerReader, TrackerWriter, parse_id
from app.schemas.types import Utc
from app.services import jobs, people
from app.services import tracker as service

router = APIRouter(prefix="/me/tracker", tags=["Tracker"])
IfMatch = Annotated[str | None, Header()]


class TrackerStage(str, Enum):
    SAVED = "saved"
    APPLIED = "applied"
    INTERVIEW = "interview"
    OFFER = "offer"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


STAGE_LABELS = {
    "fa": {
        "saved": "ذخیره‌شده",
        "applied": "درخواست داده‌ام",
        "interview": "مصاحبه",
        "offer": "پیشنهاد",
        "rejected": "رد شده",
        "withdrawn": "منصرف شدم",
    },
    "en": {
        "saved": "Saved",
        "applied": "Applied",
        "interview": "Interview",
        "offer": "Offer",
        "rejected": "Rejected",
        "withdrawn": "Withdrawn",
    },
}


class TrackerFields(BaseModel):
    applied_at: date | None = None
    interview_at: datetime | None = None
    next_action_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=5000)
    tags: list[Annotated[str, Field(max_length=50)]] | None = Field(default=None, max_length=20)
    contact_name: str | None = Field(default=None, max_length=255)
    contact_email: str | None = Field(default=None, max_length=255)
    contact_phone: str | None = Field(default=None, max_length=50)
    resume_version: str | None = Field(default=None, max_length=100)
    lane: str | None = Field(default=None, max_length=20, description="A lane of your board; it sets the stage")
    extra: dict[str, Annotated[str, Field(max_length=500)]] | None = Field(
        default=None, max_length=12, description="Your own fields by key; replaces them all"
    )

    def changes(self, *, exclude: set[str]) -> dict[str, Any]:
        found = self.model_dump(exclude_unset=True, exclude=exclude)
        for field in ("interview_at", "next_action_at"):
            if found.get(field):
                found[field] = to_utc(found[field])
        if "stage" in found:
            found["stage"] = TrackerStage(found["stage"]).value
        return found


class TrackerItemCreate(TrackerFields):
    """``title`` and ``company_name`` are used only for an opening outside Jaryan (``external_url``)."""

    job_id: str | None = None
    external_url: HttpUrl | None = None
    title: str | None = Field(default=None, max_length=500)
    company_name: str | None = Field(default=None, max_length=255)
    stage: TrackerStage = TrackerStage.SAVED
    origin: Literal["extension", "manual", "csv_import", "jaryan"] | None = None


class TrackerItemUpdate(TrackerFields):
    version: int | None = Field(default=None, description="The version you last saw; If-Match works too")
    title: str | None = Field(default=None, min_length=1, max_length=500)
    company_name: str | None = Field(default=None, max_length=255)
    stage: TrackerStage | None = None


class TrackerItemResponse(BaseModel):
    id: str
    job_id: str | None
    external_url: str | None
    title: str
    company_name: str | None
    stage: TrackerStage
    lane: str | None  # null, or a lane that is gone: the first lane of the stage
    extra: dict[str, str]
    applied_at: date | None
    interview_at: Utc | None
    next_action_at: Utc | None
    notes: str | None
    tags: list[str]
    contact_name: str | None
    contact_email: str | None
    contact_phone: str | None
    resume_version: str | None
    origin: str
    read_only: bool
    archived_at: Utc | None
    version: int
    created_at: Utc
    updated_at: Utc


class TrackerListResponse(BaseModel):
    items: list[TrackerItemResponse]
    total: int
    limit: int | None  # null: without a limit
    stages: dict[str, dict[str, str]]


def to_response(item: TrackerItem, read_only: set[uuid.UUID] | None = None) -> TrackerItemResponse:
    special = {"id", "job_id", "tags", "extra", "read_only"}
    return TrackerItemResponse(
        id=str(item.id),
        job_id=str(item.job_id) if item.job_id else None,
        tags=item.tags or [],
        extra=item.extra or {},
        read_only=item.id in (read_only or set()),
        **{f: getattr(item, f) for f in TrackerItemResponse.model_fields if f not in special},
    )


def expected_version(given: int | None, if_match: str | None) -> int | None:
    if given is not None or not if_match or if_match.strip() == "*":
        return given
    try:
        return int(if_match.strip().removeprefix("W/").strip('"'))
    except ValueError as exc:
        raise Problem(422, "invalid-request", "If-Match must be a version") from exc


def check_version(item: TrackerItem, expected: int | None) -> None:
    if expected is not None and item.version != expected:
        raise Problem(
            409,
            "version-conflict",
            f"The item is at version {item.version}, not {expected}",
            headers={"ETag": f'"{item.version}"'},
            current_version=item.version,
        )


@router.get("", response_model=TrackerListResponse)
@router.get("/applications", response_model=TrackerListResponse, include_in_schema=False)
async def list_items(
    db: Db,
    principal: TrackerReader,
    stage: TrackerStage | None = None,
    archived: bool = False,
    limit: Annotated[int, Query(ge=1, le=1000)] = 1000,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TrackerListResponse:
    """The newest first. ``total`` counts all of them; the board shows up to a thousand."""
    user = await people.local_user(db, principal)
    query = select(TrackerItem).where(
        TrackerItem.user_id == user.id,
        TrackerItem.archived_at.is_not(None) if archived else TrackerItem.archived_at.is_(None),
    )
    if stage:
        query = query.where(TrackerItem.stage == stage.value)
    total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
    ordered = query.order_by(TrackerItem.created_at.desc(), TrackerItem.id)
    rows = (await db.execute(ordered.limit(limit).offset(offset))).scalars().all()
    locked = await service.read_only_ids(db, user)
    return TrackerListResponse(
        items=[to_response(r, locked) for r in rows],
        total=total,
        limit=(await people.settings_of(db, user)).tracker_cards_limit,
        stages=STAGE_LABELS,
    )


@router.post("", response_model=TrackerItemResponse, status_code=status.HTTP_201_CREATED)
@router.post(
    "/applications", response_model=TrackerItemResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False
)
async def create_item(
    body: TrackerItemCreate, response: Response, db: Db, principal: TrackerWriter, locale: Locale
) -> TrackerItemResponse:
    job = await jobs.get_visible(db, parse_id(body.job_id, "job-not-found")) if body.job_id else None
    values = body.changes(exclude={"job_id", "origin", "external_url"})
    if body.external_url:
        values["external_url"] = str(body.external_url)
    origin = body.origin if body.origin in ("extension", "csv_import") else "jaryan" if job else "manual"
    user = await people.local_user(db, principal, lock=True)
    item = await service.create(db, user, job=job, values=values, origin=origin, locale=locale)
    response.headers["ETag"] = f'"{item.version}"'
    return to_response(item)


@router.get("/stats")
async def stats(db: Db, principal: TrackerReader) -> dict[str, int]:
    user = await people.local_user(db, principal)
    rows = await db.execute(
        select(TrackerItem.stage, func.count())
        .where(TrackerItem.user_id == user.id, TrackerItem.archived_at.is_(None))
        .group_by(TrackerItem.stage)
    )
    counts = {stage: count for stage, count in rows}
    return {**{s.value: counts.get(s.value, 0) for s in TrackerStage}, "total": sum(counts.values())}


@router.get("/{item_id}", response_model=TrackerItemResponse)
async def get_item(item_id: str, response: Response, db: Db, principal: TrackerReader) -> TrackerItemResponse:
    user = await people.local_user(db, principal)
    item = await service.own(db, user, parse_id(item_id, "tracker-not-found"))
    response.headers["ETag"] = f'"{item.version}"'
    return to_response(item, await service.read_only_ids(db, user))


def _actor(principal: Principal) -> str:
    return "agent" if principal.agent else "user"


@router.patch("/{item_id}", response_model=TrackerItemResponse)
async def update_item(
    item_id: str,
    body: TrackerItemUpdate,
    response: Response,
    db: Db,
    principal: TrackerWriter,
    locale: Locale,
    if_match: IfMatch = None,
) -> TrackerItemResponse:
    user = await people.local_user(db, principal)
    item = await service.own(db, user, parse_id(item_id, "tracker-not-found"), lock=True)
    check_version(item, expected_version(body.version, if_match))
    changes = body.changes(exclude={"version"})
    for field in ("stage", "title"):
        if changes.get(field, "") is None:
            del changes[field]
    await service.change(db, user, item, changes, actor=_actor(principal), locale=locale)
    response.headers["ETag"] = f'"{item.version}"'
    return to_response(item)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_item(
    item_id: str, db: Db, principal: TrackerWriter, if_match: IfMatch = None, version: int | None = None
) -> None:
    """Archive a card. It stays readable with ``archived=true``."""
    user = await people.local_user(db, principal)
    item = await service.own(db, user, parse_id(item_id, "tracker-not-found"), lock=True)
    check_version(item, expected_version(version, if_match))
    if item.archived_at is None:
        item.archived_at = utcnow()
        item.version += 1
        service.log(db, item, "archived", actor=_actor(principal))


@router.post("/{item_id}/restore", response_model=TrackerItemResponse)
async def restore_item(item_id: str, db: Db, principal: TrackerWriter) -> TrackerItemResponse:
    """Put an archived card back on the board, when the plan has room and no other card holds the same opening."""
    user = await people.local_user(db, principal, lock=True)
    item = await service.own(db, user, parse_id(item_id, "tracker-not-found"), lock=True)
    if item.archived_at is not None:
        if await service.find(db, user, job_id=item.job_id, url=item.external_url):
            raise Problem(409, "already-tracked")
        await service.check_room(db, user)
        item.archived_at = None
        item.version += 1
        service.log(db, item, "restored", actor=_actor(principal))
    return to_response(item)
