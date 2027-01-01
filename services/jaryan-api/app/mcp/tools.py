"""The tools written by hand: search, saving and tracking join several routes. The others are in ``actions.py``."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date, datetime
from typing import Annotated, Any, Literal

from jaryan_common.clock import iso, to_utc
from jaryan_common.core_auth import Principal
from jaryan_common.db import session_factory
from jaryan_common.errors import Problem
from jaryan_common.matching import JobFilters, RemoteMode, Window, folded
from jaryan_common.models import TrackerItem, User
from jaryan_common.text import tokens
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.deps import parse_id
from app.mcp.auth import caller
from app.mcp.parts import rows_of
from app.schemas.jobs import JobCard
from app.services import alerts, jobs, people, saved, tracker

SCOPES = {
    "search_jobs": "jaryan.jobs:read",
    "get_job": "jaryan.jobs:read",
    "save_job": "jaryan.saved:write",
    "dismiss_job": "jaryan.saved:write",
    "create_alert": "jaryan.alerts:write",
    "track_application": "jaryan.tracker:write",
    "list_saved_jobs": "jaryan.saved:read",
    "list_tracked_applications": "jaryan.tracker:read",
    "search_records": "jaryan.tracker:read",
}
CLASSES = {name: scope.rsplit(":", 1)[1] for name, scope in SCOPES.items()}
Stage = Literal["saved", "applied", "interview", "offer", "rejected", "withdrawn"]
Seniority = Literal["intern", "junior", "mid", "senior", "lead"]
Employment = Literal["full_time", "part_time", "contract", "internship", "freelance"]
Limit = Annotated[int, Field(ge=1, le=20)]
Cursor = Annotated[str | None, Field(description="next_cursor of the previous answer")]


@asynccontextmanager
async def _acting(ctx: Context, tool: str) -> AsyncIterator[tuple[Principal, AsyncSession]]:
    """Who is calling, and one transaction: committed when the tool answers, rolled back when it raises."""
    principal = await caller(ctx, SCOPES[tool])
    async with session_factory()() as db:
        try:
            yield principal, db
            await db.commit()
        except Problem as exc:
            raise ToolError(f"{exc.slug}: {exc}") from exc


def _page(path: str) -> str:
    return f"{settings.PUBLIC_WEB_URL.rstrip('/')}{path}"


def _offset(cursor: str | None) -> int:
    if cursor is None:
        return 0
    if not cursor.isdigit() or len(cursor) > 5:
        raise ToolError("invalid-request: unknown cursor")
    return int(cursor)


# the unit is in the field's name, and "25" for 25 million is refused: it would match every job
Toman = Annotated[
    int,
    Field(ge=1_000_000, le=10**10, description="A month's pay in toman, in full digits: 25 million is 25000000"),
]


class Filters(BaseModel):
    """The filters of ``search_jobs``, for an alert."""

    model_config = ConfigDict(extra="forbid")

    city: list[str] | None = None
    remote: list[RemoteMode] | None = None
    seniority: list[Seniority] | None = None
    salary_min_toman: Toman | None = None
    skills: list[str] | None = None
    employment_type: list[Employment] | None = None
    negative_titles: list[str] | None = None
    negative_employers: list[str] | None = None


class AlertQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str | None = Field(default=None, max_length=200)
    filters: Filters = Field(default_factory=Filters)


def _filters(given: Filters, posted_within: Window | None = None) -> JobFilters:
    values = {
        "location_city": given.city,
        "remote_mode": given.remote,
        "seniority_level": given.seniority,
        "salary_min": given.salary_min_toman * 10 if given.salary_min_toman else None,
        "skills": given.skills,
        "employment_type": given.employment_type,
        "negative_titles": given.negative_titles,
        "negative_employers": given.negative_employers,
        "posted_within": posted_within,
    }
    try:
        return JobFilters(**{k: v for k, v in values.items() if v is not None})  # type: ignore[arg-type]
    except ValidationError as exc:
        raise ToolError(f"invalid-filter: {exc.errors()[0]['msg']}") from exc


def _pay(card: JobCard) -> dict[str, Any]:
    """Rials are kept in the database; people here speak of toman."""
    if card.salary_currency != "IRR":
        return {"min": card.salary_min, "max": card.salary_max, "currency": card.salary_currency}
    low, high = (None if v is None else v // 10 for v in (card.salary_min, card.salary_max))
    return {"min_toman": low, "max_toman": high}


def _job(card: JobCard) -> dict[str, Any]:
    paid = card.salary_min is not None or card.salary_max is not None
    return {
        "job_id": card.id,
        "title": card.title,
        "employer": {"id": card.employer_id, "name": card.company},
        "locations": [card.location_city] if card.location_city else [],
        "remote_mode": card.remote_mode,
        "seniority": card.seniority_level,
        "employment_type": card.employment_type,
        "salary": _pay(card) if paid else None,
        "skills": card.skills,
        "first_seen_at": iso(card.first_seen_at),
        "source_count": card.source_count,
        "sources": [{"name": s.source_name, "url": s.source_url} for s in card.sources],
        "flags": card.flags,
        "url": card.url,
    }


def register(server: MCPServer[Any]) -> None:
    @server.tool(
        name="search_records",
        description="Find my active tracker cards by title and company. Excludes notes.",
    )
    async def search_records(
        ctx: Context,
        q: Annotated[str, Field(min_length=2, max_length=80)],
        limit: Limit = 6,
        cursor: Cursor = None,
    ) -> dict[str, Any]:
        async with _acting(ctx, "search_records") as (principal, db):
            if not principal.is_human and not principal.assistant:
                raise ToolError("forbidden: private workspace search")
            offset = _offset(cursor)
            words = tokens(q)
            if not words or not any(char.isalnum() for char in q):
                return {"total": 0, "items": []}
            # A search must never create a local account. Match half-spaces and joined spellings alike.
            title = func.replace(folded(TrackerItem.title), " ", "")
            company = func.replace(folded(TrackerItem.company_name), " ", "")
            query = (
                select(TrackerItem.id, TrackerItem.title, TrackerItem.company_name)
                .join(User, User.id == TrackerItem.user_id)
                .where(User.core_user_id == principal.sub, TrackerItem.archived_at.is_(None))
            )
            for word in words:
                query = query.where(or_(title.contains(word, autoescape=True), company.contains(word, autoescape=True)))
            total = await db.scalar(select(func.count()).select_from(query.subquery()))
            rows = await db.execute(
                query.order_by(TrackerItem.updated_at.desc(), TrackerItem.id).offset(offset).limit(limit)
            )
            return {
                "total": total or 0,
                **({"next_cursor": str(offset + limit)} if offset + limit < (total or 0) else {}),
                "items": [
                    {
                        "id": str(row.id),
                        "kind": "application",
                        "title": row.title[:160],
                        "note": (row.company_name or "")[:160],
                        "url": _page(f"/tracker/{row.id}"),
                    }
                    for row in rows
                ],
            }

    @server.tool(
        name="search_jobs",
        description=(
            "Search open jobs from every source Jaryan reads. q is free text in Persian or English; every word must "
            "appear in the posting. The other arguments narrow the result; a salary is only known when the posting "
            "states it. Closed, hidden and suspicious postings are never returned."
        ),
    )
    async def search_jobs(
        ctx: Context,
        q: Annotated[str | None, Field(max_length=200)] = None,
        city: list[str] | None = None,
        remote: list[RemoteMode] | None = None,
        seniority: list[Seniority] | None = None,
        employment_type: list[Employment] | None = None,
        skills: list[str] | None = None,
        salary_min_toman: Toman | None = None,
        posted_within: Window | None = None,
        limit: Limit = 10,
        cursor: Cursor = None,
    ) -> dict[str, Any]:
        async with _acting(ctx, "search_jobs") as (_, db):
            offset = _offset(cursor)
            if offset % limit:
                raise ToolError("invalid-request: keep the same limit while paging")
            found = await jobs.search(
                db,
                query=q,
                filters=_filters(
                    Filters(
                        city=city,
                        remote=remote,
                        seniority=seniority,
                        employment_type=employment_type,
                        skills=skills,
                        salary_min_toman=salary_min_toman,
                    ),
                    posted_within,
                ),
                page=offset // limit + 1,
                page_size=limit,
                facets=False,
            )
            after = offset + limit
            return {
                "items": [_job(j) for j in found.jobs],
                "total": found.total,
                "shown": rows_of(offset, len(found.jobs), found.total),
                "next_cursor": str(after) if after < found.total else None,
            }

    @server.tool(
        name="get_job",
        description=(
            "One job with its text, sources and links. description_mode is summary when the source allows only a "
            "short excerpt. To apply, the person opens out_url."
        ),
    )
    async def get_job(ctx: Context, job_id: str) -> dict[str, Any]:
        async with _acting(ctx, "get_job") as (_, db):
            job = await jobs.read_details(db, parse_id(job_id, "job-not-found"))
            return {
                **_job(job),
                "status": job.status,
                "text": job.description,
                "description_mode": job.description_mode,
                "quality_tier": job.quality_tier,
                "published_at": iso(job.published_at),
                "out_url": job.out_url,
                "sources": [
                    {
                        "name": s.source_name,
                        "url": s.source_url,
                        "out_url": f"{job.out_url}?source_id={s.id}",
                        "is_canonical": s.is_canonical,
                        "location": s.location,
                        "salary_min_irr": s.salary_min_irr,
                        "salary_max_irr": s.salary_max_irr,
                        "processed_at": iso(s.processed_at) if s.processed_at else None,
                        "last_seen_at": iso(s.last_seen_at) if s.last_seen_at else None,
                    }
                    for s in job.sources
                ],
            }

    @server.tool(name="save_job", description="Save a job for the person. Saving it again changes nothing.")
    async def save_job(ctx: Context, job_id: str) -> dict[str, Any]:
        async with _acting(ctx, "save_job") as (principal, db):
            job = await jobs.get_visible(db, parse_id(job_id, "job-not-found"))
            row, new = await saved.save(db, await people.local_user(db, principal), job)
            return {
                "saved": True,
                "saved_at": iso(row.saved_at),
                "already_saved": not new,
                "url": _page("/saved"),
                "undo": "unsave_job",
            }

    @server.tool(
        name="dismiss_job",
        description=(
            "The person says a job is not for them. No alert brings it again, and it leaves their saved jobs. "
            "Give reason only when they said one."
        ),
    )
    async def dismiss_job(ctx: Context, job_id: str, reason: saved.Reason | None = None) -> dict[str, Any]:
        async with _acting(ctx, "dismiss_job") as (principal, db):
            job = await jobs.get_visible(db, parse_id(job_id, "job-not-found"))
            await saved.dismiss(db, await people.local_user(db, principal), job, reason)
            return {"dismissed": True, "url": _page(f"/jobs/{job.id}"), "undo": "restore_job"}

    @server.tool(
        name="create_alert",
        description=(
            "Tell the person when new jobs match query, which has text, filters or both. When the answer is "
            "alert-quota-exceeded, offer a daily alert; never remove another alert to make room."
        ),
    )
    async def create_alert(
        ctx: Context,
        query: AlertQuery,
        frequency: Literal["instant", "daily", "weekly"],
        channels: list[Literal["in_app", "email", "telegram", "bale", "push"]] | None = None,
        name: Annotated[str | None, Field(max_length=80)] = None,
        digest_hour: Annotated[int, Field(ge=0, le=23)] = 9,
        weekly_day: Literal["saturday", "sunday", "monday", "tuesday", "wednesday", "thursday", "friday"] = "saturday",
    ) -> dict[str, Any]:
        async with _acting(ctx, "create_alert") as (principal, db):
            wanted = _filters(query.filters)
            if not (query.text or "").strip() and not wanted.model_dump(exclude_defaults=True):
                raise ToolError("invalid-filter: say what to look for, with text or filters")
            values = {
                "name": name,
                "query": query.text,
                "frequency": frequency,
                "channels": alerts.check_channels(list(channels or ["in_app"])),
                "daily_hour": f"{digest_hour:02d}:00",
                "weekly_day": weekly_day,
            }
            user = await people.local_user(db, principal, lock=True)
            alert = await alerts.create(db, user, values, wanted)
            return {
                "alert_id": str(alert.id),
                "name": alert.name,
                "active": alert.active,
                "url": _page(f"/alerts/{alert.id}"),
                "undo": "update_alert with active false",
                "channels_effective": alert.channels,
                "estimated_weekly_matches": alert.estimated_weekly_matches,
            }

    @server.tool(
        name="track_application",
        description=(
            "Add an application card or change one. For a new card give job_id, or external_url with title. For an "
            "existing one give item_id. A note is added after the notes already there. "
            "For an interview time, contact, tags "
            "or own fields use update_application."
        ),
    )
    async def track_application(
        ctx: Context,
        item_id: str | None = None,
        job_id: str | None = None,
        external_url: Annotated[str | None, Field(max_length=1000, pattern=r"^https?://[^ \t\r\n]+$")] = None,
        title: Annotated[str | None, Field(max_length=500)] = None,
        company_name: Annotated[str | None, Field(max_length=255)] = None,
        stage: Stage | None = None,
        note: Annotated[str | None, Field(max_length=2000)] = None,
        applied_at: date | None = None,
        next_action_at: datetime | None = None,
    ) -> dict[str, Any]:
        async with _acting(ctx, "track_application") as (principal, db):
            user = await people.local_user(db, principal, lock=True)
            given = {
                "stage": stage,
                "applied_at": applied_at,
                "next_action_at": to_utc(next_action_at) if next_action_at else None,
            }
            changes: dict[str, Any] = {k: v for k, v in given.items() if v is not None}
            item: TrackerItem | None
            job = None
            if item_id:
                item = await tracker.own(db, user, parse_id(item_id, "tracker-not-found"), lock=True)
            else:
                if job_id:
                    job = await jobs.get_visible(db, parse_id(job_id, "job-not-found"))
                elif not external_url:
                    raise ToolError("invalid-request: give item_id, job_id or external_url")
                item = await tracker.find(db, user, job_id=job.id if job else None, url=external_url)
            created = item is None
            if item is None:
                values = {
                    **changes,
                    "stage": stage or "saved",
                    "external_url": None if job else external_url,
                    "title": title,
                    "company_name": company_name,
                    "notes": note,
                }
                item = await tracker.create(db, user, job=job, values=values, origin="mcp", locale="fa")
            else:
                if note:
                    notes = f"{item.notes}\n\n{note}" if item.notes else note
                    if len(notes) > 5000:
                        raise ToolError("invalid-request: the notes of this card are full")
                    changes["notes"] = notes
                if changes:
                    await tracker.change(db, user, item, changes, actor="mcp", locale="fa")
            return {
                "item_id": str(item.id),
                "stage": item.stage,
                "created": created,
                "url": _page(f"/tracker/{item.id}"),
                "undo": "archive_application" if created else "update_application",
            }

    @server.tool(
        name="list_saved_jobs", description="The person's saved jobs, newest first. status is open by default."
    )
    async def list_saved_jobs(
        ctx: Context, status: saved.Status = "open", limit: Limit = 20, cursor: Cursor = None
    ) -> dict[str, Any]:
        async with _acting(ctx, "list_saved_jobs") as (principal, db):
            offset = _offset(cursor)
            user = await people.local_user(db, principal)
            rows = await saved.listing(db, user, status=status, offset=offset, limit=limit)
            total = await saved.count(db, user, status=status)
            return {
                "items": [
                    {
                        "job_id": str(r.job_id),
                        "title": r.job.title,
                        "employer": r.job.company,
                        "saved_at": iso(r.saved_at),
                        "url": _page(f"/jobs/{r.job_id}"),
                        "status": "open" if r.job.status == "active" else "closed",
                    }
                    for r in rows
                ],
                "total": total,
                "shown": rows_of(offset, len(rows), total),
                "next_cursor": str(offset + limit) if offset + limit < total else None,
            }

    @server.tool(
        name="list_tracked_applications",
        description=(
            "The person's application cards, last changed first. Notes may hold personal details of other people, so "
            "they come only with include_notes."
        ),
    )
    async def list_tracked_applications(
        ctx: Context,
        stage: list[Stage] | None = None,
        updated_since: datetime | None = None,
        include_notes: bool = False,
        limit: Limit = 20,
        cursor: Cursor = None,
    ) -> dict[str, Any]:
        async with _acting(ctx, "list_tracked_applications") as (principal, db):
            offset = _offset(cursor)
            user = await people.local_user(db, principal)
            query = select(TrackerItem).where(TrackerItem.user_id == user.id, TrackerItem.archived_at.is_(None))
            if stage:
                query = query.where(TrackerItem.stage.in_(stage))
            if updated_since:
                query = query.where(TrackerItem.updated_at >= to_utc(updated_since))
            total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
            query = query.order_by(TrackerItem.updated_at.desc(), TrackerItem.id).offset(offset).limit(limit)
            rows = list((await db.execute(query)).scalars())
            return {
                "items": [
                    {
                        "item_id": str(r.id),
                        "title": r.title,
                        "company_name": r.company_name,
                        "stage": r.stage,
                        "applied_at": r.applied_at.isoformat() if r.applied_at else None,
                        "interview_at": iso(r.interview_at),
                        "next_action_at": iso(r.next_action_at),
                        "origin": r.origin,
                        "url": _page(f"/tracker/{r.id}"),
                        "job_id": str(r.job_id) if r.job_id else None,
                        **({"notes": r.notes} if include_notes else {}),
                    }
                    for r in rows
                ],
                "total": total,
                "shown": rows_of(offset, len(rows), total),
                "next_cursor": str(offset + limit) if offset + limit < total else None,
            }
