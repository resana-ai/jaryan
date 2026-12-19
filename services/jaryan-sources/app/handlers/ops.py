"""Staff: which sources exist, what each allows, and whether it is read."""

import uuid
from typing import Annotated, Literal, Self

from fastapi import APIRouter, Query
from jaryan_common.clock import utcnow
from jaryan_common.errors import Problem
from jaryan_common.models import RawPosting, Source, SourcePolicy
from pydantic import AwareDatetime, BaseModel, Field, model_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.collector import KINDS
from app.handlers.deps import Db, Locale, OpsReader, OpsWriter, find_source
from app.handlers.optout import OptOutRequest, OptOutResponse, view
from app.optout import erase_snapshots, opt_out
from app.policy.gate import AccessMode, PolicyDecision, explain, permits

router = APIRouter(prefix="/ops/sources", tags=["Staff"])
Url = Annotated[str, Field(pattern=r"^https://[^\s/]+\S*$", max_length=1000)]
Kind = Literal["rss", "atom", "greenhouse", "telegram", "bale"]


class SourceCreate(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,98}$")
    name: str = Field(min_length=1, max_length=255)
    kind: Kind
    access_mode: AccessMode
    url: Url
    domain: str | None = Field(default=None, pattern=r"^(?:[a-z0-9-]+\.)+[a-z0-9-]{2,}$", max_length=255)
    channel_handle: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_]{4,64}$")

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        channel = self.kind in ("telegram", "bale")
        if channel != (self.channel_handle is not None):
            raise ValueError("a channel needs channel_handle, and nothing else has one")
        if (self.kind == "telegram") != (self.access_mode is AccessMode.MTPROTO_PUBLIC):
            raise ValueError("mtproto_public is for Telegram channels, and only for them")
        if self.slug in ("mine", "stats"):
            raise ValueError("this slug is reserved")
        return self


class SourceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    url: Url | None = None
    status: Literal["active", "paused"] | None = None


class PolicyUpdate(BaseModel):
    allowed_access_modes: list[AccessMode]
    robots_allowed: bool = False
    tos_reviewed: bool = Field(description="You have read the source's terms now, and they allow this.")
    redistribution: bool = False
    display_full_text: bool = False
    requests_per_minute: int = Field(default=10, ge=1, le=60)


class PolicyView(BaseModel):
    allowed_access_modes: list[str]
    robots_allowed: bool
    tos_reviewed_at: AwareDatetime | None
    redistribution: bool
    display_full_text: bool
    requests_per_minute: int


class SourceView(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    kind: str
    access_mode: str
    url: str
    domain: str | None
    channel_handle: str | None
    status: str
    claimed: bool
    last_fetched_at: AwareDatetime | None
    last_error: str | None
    policy: PolicyView | None


def _view(source: Source) -> SourceView:
    def moment(value: object) -> str | None:
        return f"{value.isoformat()}Z" if value else None  # type: ignore[attr-defined]

    plain = ("id", "slug", "name", "kind", "access_mode", "url", "domain", "channel_handle", "status", "last_error")
    policy = source.policy
    return SourceView.model_validate(
        {
            **{name: getattr(source, name) for name in plain},
            "claimed": source.claimed_by is not None,
            "last_fetched_at": moment(source.last_fetched_at),
            "policy": policy
            and {
                "allowed_access_modes": policy.allowed_access_modes,
                "robots_allowed": policy.robots_allowed,
                "tos_reviewed_at": moment(policy.tos_reviewed_at),
                "redistribution": policy.redistribution,
                "display_full_text": policy.display_full_text,
                "requests_per_minute": policy.requests_per_minute,
            },
        }
    )


@router.get("")
async def list_sources(
    db: Db,
    _: OpsReader,
    status: Literal["pending_review", "active", "paused", "opted_out"] | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[SourceView]:
    query = select(Source).options(selectinload(Source.policy)).order_by(Source.name, Source.id)
    if status:
        query = query.where(Source.status == status)
    return [_view(s) for s in (await db.execute(query.limit(limit).offset(offset))).scalars()]


@router.post("", status_code=201)
async def create_source(body: SourceCreate, db: Db, _: OpsWriter) -> SourceView:
    """Register a source. It waits for a policy and is not read before it is activated."""
    source = Source(**body.model_dump(mode="json"), status="pending_review", policy=None)
    db.add(source)
    try:
        await db.commit()
    except IntegrityError as exc:
        raise Problem(409, "source-exists") from exc
    return _view(source)


@router.put("/{source_id}/policy")
async def set_policy(source_id: str, body: PolicyUpdate, db: Db, _: OpsWriter) -> SourceView:
    source = await find_source(db, source_id, lock=True)
    policy = source.policy
    if policy is None:
        policy = source.policy = SourcePolicy()
    shown = (policy.redistribution, policy.display_full_text)
    policy.allowed_access_modes = [m.value for m in body.allowed_access_modes]
    policy.robots_allowed = body.robots_allowed
    policy.tos_reviewed_at = utcnow() if body.tos_reviewed else None
    policy.redistribution, policy.display_full_text = body.redistribution, body.display_full_text
    policy.requests_per_minute = body.requests_per_minute
    if source.status == "active" and permits(source, source.access_mode) is not PolicyDecision.ALLOW:
        source.status = "paused"
    if shown != (body.redistribution, body.display_full_text):
        # jobs carry these two, so the normalizer goes over them again
        await db.execute(
            update(RawPosting)
            .where(RawPosting.source_id == source.id, RawPosting.status == "done")
            .values(status="pending", attempts=0)
        )
    await db.commit()
    return _view(source)


@router.patch("/{source_id}")
async def update_source(source_id: str, body: SourceUpdate, db: Db, _: OpsWriter, locale: Locale) -> SourceView:
    source = await find_source(db, source_id, lock=True)
    if source.status == "opted_out":
        raise Problem(409, "source-opted-out")
    if body.name:
        source.name = body.name
    if body.url and body.url != source.url:
        source.url = body.url
        source.last_fetched_at = None
    if body.status == "active":
        if source.kind not in KINDS:
            raise Problem(409, "policy-gate-failed", f"There is no connector for {source.kind}")
        decision = permits(source, source.access_mode)
        if decision is not PolicyDecision.ALLOW:
            raise Problem(409, "policy-gate-failed", explain(decision, locale), decision=decision.value)
    if body.status:
        source.status = body.status
    await db.commit()
    return _view(source)


@router.post("/{source_id}/opt-out")
async def opt_out_for_owner(source_id: str, body: OptOutRequest, db: Db, me: OpsWriter) -> OptOutResponse:
    """For an owner who asked in another way, or a legal request."""
    source = await find_source(db, source_id, lock=True)
    if source.status == "opted_out":
        raise Problem(409, "source-opted-out")
    record = await opt_out(db, source, by=me.sub, reason=body.reason)
    slug = source.slug
    await db.commit()
    await erase_snapshots(slug)
    return view(record)
