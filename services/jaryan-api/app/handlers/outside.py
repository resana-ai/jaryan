"""The tracker beside the other Resana products: meetings, practice, where to go next, and a calendar file."""

import uuid
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Response
from jaryan_common.clock import to_utc, utcnow
from jaryan_common.core_client import CoreError, get_core_client
from jaryan_common.models import OutsideFact, TrackerActivity, TrackerItem
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import Db, Locale, TrackerReader, TrackerWriter, parse_id
from app.handlers.tracker import TrackerItemResponse, check_version, to_response
from app.schemas.types import Utc
from app.services import outside, people, tracker

router = APIRouter(prefix="/me", tags=["Tracker"])


class Fact(BaseModel):
    product: Literal["core", "vaght", "sohbat", "jooya", "vitrin"]
    ref_id: str
    state: Literal[
        "booked", "moved", "cancelled",  # Vaght
        "practised", "sent",  # Sohbat, Jooya
        "interview", "interview_moved", "interview_off", "offer", "offer_off",  # the employer, through Core
        "resume_pdf", "resume_docx", "resume_txt",  # Vitrin
    ]  # fmt: skip
    tracker_item_id: str | None
    starts_at: Utc | None  # what the card has; Vaght has the current time
    minutes: int | None
    happened_at: Utc
    received_at: Utc


class Facts(BaseModel):
    items: list[Fact]


@router.get("/outside", response_model=Facts)
async def outside_facts(db: Db, principal: TrackerReader) -> Facts:
    """The last meetings and practice sessions other products announced, with where they came from and when."""
    user = await people.local_user(db, principal)
    rows = await db.execute(
        select(OutsideFact)
        .where(OutsideFact.user_id == user.id)
        .order_by(OutsideFact.happened_at.desc(), OutsideFact.id)
        .limit(500)
    )
    return Facts(
        items=[
            Fact(
                tracker_item_id=str(row.tracker_item_id) if row.tracker_item_id else None,
                **{f: getattr(row, f) for f in Fact.model_fields if f != "tracker_item_id"},
            )
            for row in rows.scalars()
        ]
    )


class MeetingLink(BaseModel):
    booking_id: str = Field(pattern=r"^bkg_[A-Za-z0-9]{1,60}$")
    starts_at: datetime
    version: int | None = None


@router.put("/tracker/{item_id}/meeting", response_model=TrackerItemResponse)
async def link_meeting(
    item_id: str, body: MeetingLink, db: Db, principal: TrackerWriter, locale: Locale
) -> TrackerItemResponse:
    """Make a meeting of Vaght the interview of this card. Reminders follow, and so do later changes in Vaght."""
    user = await people.local_user(db, principal)
    card = await tracker.own(db, user, parse_id(item_id, "tracker-not-found"), lock=True)
    check_version(card, body.version)
    await outside.put_on_card(
        db, user, card, booking_id=body.booking_id, starts_at=to_utc(body.starts_at), locale=locale
    )
    return to_response(card)


class Step(BaseModel):
    kind: str
    from_stage: str | None
    to_stage: str | None
    lane: str | None  # what the person called that stage then
    actor: str | None  # user, agent, jaryan, manual, extension, core_application, jooya or vaght
    at: Utc


@router.get("/tracker/{item_id}/history", response_model=list[Step])
async def history(item_id: str, db: Db, principal: TrackerReader) -> list[Step]:
    user = await people.local_user(db, principal)
    card = await tracker.own(db, user, parse_id(item_id, "tracker-not-found"))
    rows = await db.execute(
        select(TrackerActivity)
        .where(TrackerActivity.tracker_item_id == card.id)
        .order_by(TrackerActivity.created_at.desc())
        .limit(500)
    )
    return [
        Step(
            kind=r.activity_type,
            from_stage=r.from_stage,
            to_stage=r.to_stage,
            lane=r.old_value,
            actor=r.new_value,
            at=r.created_at,
        )
        for r in rows.scalars()
    ]


class Sibling(BaseModel):
    id: Literal["jooya", "vitrin", "sohbat", "shafaf", "separ", "tajrobe", "vaght"]
    url: str
    api_url: str | None


@router.get("/siblings", response_model=list[Sibling])
async def siblings(principal: TrackerReader) -> list[Sibling]:
    """Products a card can lead to. Empty while Core is away: a page then shows no link instead of a dead one."""
    try:
        return [Sibling.model_validate(s) for s in await outside.siblings(get_core_client())]
    except CoreError:
        return []


def _text(value: str) -> str:
    return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n").replace("\r", "")


def _fold(line: str) -> str:
    """RFC 5545: at most 75 octets in a line, and never half a letter."""
    parts, size = [""], 0
    for char in line:
        width = len(char.encode())
        if size + width > 74:
            parts.append(" ")
            size = 1
        parts[-1] += char
        size += width
    return "\r\n".join(parts)


def calendar(cards: list[TrackerItem], locale: str) -> str:
    interview, step = ("Interview", "Next step") if locale == "en" else ("مصاحبه", "قدم بعدی")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Resana//Jaryan//EN", "CALSCALE:GREGORIAN"]
    for card in cards:
        for kind, label, at, length in (
            ("interview", interview, card.interview_at, 60),
            ("next", step, card.next_action_at, 30),
        ):
            if at is None:
                continue
            title = f"{label}: {card.title}" + (f" ({card.company_name})" if card.company_name else "")
            lines += [
                "BEGIN:VEVENT",
                f"UID:{card.id}-{kind}@jaryan.resana.ai",
                f"SEQUENCE:{card.version}",
                f"DTSTAMP:{card.updated_at:%Y%m%dT%H%M%SZ}",
                f"DTSTART:{at:%Y%m%dT%H%M%SZ}",
                f"DTEND:{at + timedelta(minutes=length):%Y%m%dT%H%M%SZ}",
                f"SUMMARY:{_text(title)}",
                "END:VEVENT",
            ]
    return "\r\n".join(_fold(line) for line in [*lines, "END:VCALENDAR"]) + "\r\n"


@router.get(
    "/calendar.ics",
    response_class=Response,
    responses={200: {"content": {"text/calendar": {"schema": {"type": "string"}}}, "description": "The file"}},
)
async def calendar_file(db: Db, principal: TrackerReader, locale: Locale) -> Response:
    """Interviews and next steps from today on, for any calendar app."""
    return await calendar_of(db, (await people.local_user(db, principal)).id, locale)


async def calendar_of(db: AsyncSession, user_id: uuid.UUID, locale: str) -> Response:
    today = utcnow() - timedelta(days=1)
    rows = await db.execute(
        select(TrackerItem)
        .where(
            TrackerItem.user_id == user_id,
            TrackerItem.archived_at.is_(None),
            or_(TrackerItem.interview_at >= today, TrackerItem.next_action_at >= today),
        )
        .order_by(TrackerItem.interview_at)
        .limit(1000)
    )
    return Response(
        calendar(list(rows.scalars()), locale),
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="jaryan.ics"', "Cache-Control": "no-store"},
    )
