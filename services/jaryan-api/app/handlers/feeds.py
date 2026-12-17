"""The board in other programs: a secret calendar address and CSV files."""

import csv
import hashlib
import io
import re
import secrets
import uuid
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, File, Response, UploadFile, status
from jaryan_common.errors import Problem
from jaryan_common.models import CalendarFeed, TrackerItem, User
from jaryan_common.pace import allow
from pydantic import BaseModel
from sqlalchemy import delete, select

from app.core.config import settings
from app.core.deps import Db, Locale, TrackerReader, TrackerWriter
from app.handlers.outside import calendar_of
from app.schemas.types import Utc
from app.services import people, pipeline, tracker

router = APIRouter(tags=["Tracker"])
MAX_BYTES, MAX_ROWS = 1024 * 1024, 500


class Feed(BaseModel):
    on: bool
    since: Utc | None = None
    url: str | None = None  # only in the answer that made it


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@router.get("/me/calendar-feed", response_model=Feed)
async def feed_state(db: Db, principal: TrackerReader) -> Feed:
    user = await people.local_user(db, principal)
    row = await db.scalar(select(CalendarFeed).where(CalendarFeed.user_id == user.id))
    return Feed(on=row is not None, since=row.created_at if row else None)


@router.post("/me/calendar-feed", response_model=Feed, status_code=status.HTTP_201_CREATED)
async def new_feed(db: Db, principal: TrackerWriter, locale: Locale) -> Feed:
    """A new secret address. The one before it stops working at once."""
    user = await people.local_user(db, principal, lock=True)
    await db.execute(delete(CalendarFeed).where(CalendarFeed.user_id == user.id))
    token = secrets.token_urlsafe(32)
    row = CalendarFeed(id=uuid.uuid4(), user_id=user.id, token_hash=_hash(token), locale=locale)
    db.add(row)
    await db.flush()
    await db.refresh(row)
    url = f"{settings.PUBLIC_WEB_URL.rstrip('/')}/api/calendar/{token}"
    return Feed(on=True, since=row.created_at, url=url)


@router.delete("/me/calendar-feed", status_code=status.HTTP_204_NO_CONTENT)
async def end_feed(db: Db, principal: TrackerWriter) -> None:
    # Share the issuance lock even when the first address is still uncommitted.
    # Revocation never needs a Core plan lookup.
    user = await people.user_by_core_id(db, principal.sub, lock=True)
    await db.execute(delete(CalendarFeed).where(CalendarFeed.user_id == user.id))


@router.get(
    "/calendar-feeds/{token}",
    response_class=Response,
    responses={200: {"content": {"text/calendar": {"schema": {"type": "string"}}}, "description": "The calendar"}},
)
async def read_feed(token: str, db: Db) -> Response:
    """Read by calendar apps, which cannot sign in: the address itself is the key."""
    found = (
        await db.execute(
            select(CalendarFeed, User.is_active)
            .join(User, User.id == CalendarFeed.user_id)
            .where(CalendarFeed.token_hash == _hash(token))
        )
    ).one_or_none()
    if found is None or not found[1]:
        raise Problem(404, "feed-not-found")
    return await calendar_of(db, found[0].user_id, found[0].locale)


# CSV ------------------------------------------------------------------------

COLUMNS = ("title", "company", "link", "stage", "applied_on", "notes", "tags")
# what people call the columns in their own sheets
NAMES = {
    "title": "title|job title|position|role|عنوان|عنوان شغل|شغل|موقعیت",
    "company": "company|company name|employer|شرکت|کارفرما|نام شرکت",
    "link": "link|url|job link|لینک|نشانی|نشانی آگهی|آدرس",
    "stage": "stage|status|مرحله|وضعیت",
    "applied_on": "applied_on|applied|date applied|applied at|تاریخ درخواست|تاریخ ارسال",
    "notes": "notes|note|comments|یادداشت|توضیحات",
    "tags": "tags|labels|برچسب|برچسب ها",
}
KNOWN = {name: column for column, names in NAMES.items() for name in names.split("|")}
STAGE_WORDS = {
    "saved": "saved|wishlist|bookmarked|ذخیره شده",
    "applied": "applied|sent|درخواست داده ام|درخواست داده شده|ارسال شده",
    "interview": "interview|interviewing|مصاحبه",
    "offer": "offer|offered|پیشنهاد همکاری|پیشنهاد کار|پیشنهاد",
    "rejected": "rejected|declined|رد شده",
    "withdrawn": "withdrawn|منصرف شدم|انصراف داده ام|انصراف",
}
STAGE_OF = {word: stage for stage, words in STAGE_WORDS.items() for word in words.split("|")}


def _plain(value: str) -> str:
    return " ".join(value.replace("\u200c", " ").replace("_", " ").split()).lower()


KNOWN = {_plain(name): column for name, column in KNOWN.items()}


def _safe(value: object) -> str:
    """A spreadsheet would run a cell that starts like this as a formula."""
    text = "" if value is None else str(value)
    return f"'{text}" if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


@router.get(
    "/me/tracker.csv",
    response_class=Response,
    responses={200: {"content": {"text/csv": {"schema": {"type": "string"}}}, "description": "The board"}},
)
async def board_csv(db: Db, principal: TrackerReader) -> Response:
    """Every card that is not archived, in the columns that the import reads."""
    user = await people.local_user(db, principal)
    rows = await db.execute(
        select(TrackerItem)
        .where(TrackerItem.user_id == user.id, TrackerItem.archived_at.is_(None))
        .order_by(TrackerItem.created_at, TrackerItem.id)
        .limit(5000)
    )
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    for c in rows.scalars():
        tags = "، ".join(c.tags or [])
        cells = (c.title, c.company_name, c.external_url, c.stage, c.applied_at, c.notes, tags)
        writer.writerow([_safe(cell) for cell in cells])
    return Response(
        "\ufeff" + out.getvalue(),  # the mark lets Excel read Persian
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="jaryan-board.csv"', "Cache-Control": "no-store"},
    )


class Skipped(BaseModel):
    row: int  # as a spreadsheet counts, the head is row 1
    reason: str  # no-title | already-there | bad-link | bad-stage | bad-date | full


class Imported(BaseModel):
    added: int
    skipped: list[Skipped]


def _card(cells: dict[str, str], lanes: dict[str, str]) -> dict[str, Any]:
    """The values of one card; ``ValueError`` names what is wrong with the row."""
    if not cells.get("title"):
        raise ValueError("no-title")
    link = cells.get("link") or None
    if link and (not re.match(r"https?://[^\s/]+", link) or len(link) > 1000):
        raise ValueError("bad-link")
    values: dict[str, Any] = {
        "title": cells["title"][:500],
        "company_name": cells.get("company", "")[:255] or None,
        "external_url": link,
        "notes": cells.get("notes", "")[:5000] or None,
        "tags": [t.strip()[:50] for t in re.split(r"[،,;]", cells.get("tags", "")) if t.strip()][:20] or None,
    }
    if stage := _plain(cells.get("stage", "")):
        if stage in lanes:
            values["lane"] = lanes[stage]
        elif stage in STAGE_OF:
            values["stage"] = STAGE_OF[stage]
        else:
            raise ValueError("bad-stage")
    if applied := cells.get("applied_on"):
        try:
            values["applied_at"] = date.fromisoformat(applied[:10])
        except ValueError as exc:
            raise ValueError("bad-date") from exc
    return values


@router.post("/me/tracker/import", response_model=Imported)
async def import_csv(file: Annotated[UploadFile, File()], db: Db, principal: TrackerWriter, locale: Locale) -> Imported:
    """Cards from a CSV with a head row. A row that cannot be read is left out and named; the others are added."""
    await allow(db, "import", principal.sub, most=5)
    data = await file.read(MAX_BYTES + 1)
    try:
        if len(data) > MAX_BYTES:
            raise ValueError("too large")
        text = data.decode("utf-8-sig")
        head = text.split("\n", 1)[0]
        rows = list(csv.reader(io.StringIO(text), delimiter=max(",;\t", key=head.count), strict=True))
    except (ValueError, csv.Error) as exc:
        raise Problem(422, "csv-not-read", "A UTF-8 CSV file of up to 1 MB") from exc
    columns = [KNOWN.get(_plain(name)) for name in rows[0]] if rows else []
    if "title" not in columns or len(rows) - 1 > MAX_ROWS:
        raise Problem(422, "csv-not-read", f"The first row must name a title column, with up to {MAX_ROWS} rows")
    user = await people.local_user(db, principal, lock=True)
    board = await pipeline.of(db, user.id)
    lanes = {_plain(lane["name"]): lane["key"] for lane in board.lanes if lane["name"]}
    held = await db.execute(
        select(TrackerItem.title, TrackerItem.company_name).where(
            TrackerItem.user_id == user.id, TrackerItem.archived_at.is_(None)
        )
    )
    there = {(title, company) for title, company in held}
    added, skipped = 0, []
    for number, row in enumerate(rows[1:], start=2):
        if not any(cell.strip() for cell in row):
            continue
        cells = {}
        for column, cell in zip(columns, row, strict=False):
            if column and column not in cells:
                cells[column] = re.sub(r"^'(?=[=+\-@])", "", cell.strip())
        try:
            values = _card(cells, lanes)
            if (values["title"], values["company_name"]) in there:
                raise ValueError("already-there")
            await tracker.create(db, user, job=None, values=values, origin="csv_import", locale=locale)
        except ValueError as exc:
            skipped.append(Skipped(row=number, reason=str(exc)))
            continue
        except Problem as exc:
            reasons = {"already-tracked": "already-there", "tracker-limit-reached": "full"}
            if exc.slug not in reasons:
                raise
            skipped.append(Skipped(row=number, reason=reasons[exc.slug]))
            continue
        there.add((values["title"], values["company_name"]))
        added += 1
    return Imported(added=added, skipped=skipped)
