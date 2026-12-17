"""Files on a card: a résumé that was sent, an offer letter. Core keeps and scans them; nobody else sees them."""

import uuid
from pathlib import PurePath
from typing import Annotated

from fastapi import APIRouter, File, UploadFile, status
from jaryan_common.core_client import CoreError, get_core_client
from jaryan_common.errors import Problem
from jaryan_common.models import CardFile, TrackerItem, User
from jaryan_common.pace import allow
from pydantic import BaseModel
from sqlalchemy import func, select

from app.core.deps import Db, TrackerReader, TrackerWriter, parse_id
from app.schemas.types import Utc
from app.services import people, tracker

router = APIRouter(prefix="/me/tracker", tags=["Tracker"])
MAX_BYTES = 10 * 1024 * 1024
MAX_FILES = 10
TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "image/png",
    "image/jpeg",
    "text/plain",
}


class CardFileOut(BaseModel):
    id: str
    name: str
    content_type: str
    size: int
    created_at: Utc


class CardFiles(BaseModel):
    ready: bool  # false: Core does not let Jaryan keep files, so none can be added
    items: list[CardFileOut]


class FileLink(BaseModel):
    url: str


def _out(row: CardFile) -> CardFileOut:
    return CardFileOut(
        id=str(row.id), name=row.name, content_type=row.content_type, size=row.size, created_at=row.created_at
    )


async def _allowed() -> bool:
    try:
        return await get_core_client().granted("core.files:read", "core.files:write")
    except CoreError:
        return False


async def _file(db: Db, user: User, card: TrackerItem, file_id: str) -> CardFile:
    row = (
        await db.execute(
            select(CardFile).where(
                CardFile.id == parse_id(file_id, "file-not-found"),
                CardFile.user_id == user.id,
                CardFile.tracker_item_id == card.id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise Problem(404, "file-not-found")
    return row


@router.get("/{item_id}/files", response_model=CardFiles)
async def list_files(item_id: str, db: Db, principal: TrackerReader) -> CardFiles:
    ready = await _allowed()  # before the database is touched
    user = await people.local_user(db, principal)
    card = await tracker.own(db, user, parse_id(item_id, "tracker-not-found"))
    rows = await db.execute(
        select(CardFile).where(CardFile.tracker_item_id == card.id).order_by(CardFile.created_at, CardFile.id)
    )
    return CardFiles(ready=ready, items=[_out(r) for r in rows.scalars()])


async def _room(db: Db, user: User, item_id: str) -> TrackerItem:
    card = await tracker.own(db, user, parse_id(item_id, "tracker-not-found"), lock=True)
    if card.archived_at or card.id in await tracker.read_only_ids(db, user):
        raise Problem(403, "tracker-limit-reached", "This card is read-only")
    count = await db.scalar(select(func.count()).select_from(CardFile).where(CardFile.tracker_item_id == card.id))
    if (count or 0) >= MAX_FILES:
        raise Problem(403, "file-limit-reached", limit=MAX_FILES)
    return card


@router.post("/{item_id}/files", response_model=CardFileOut, status_code=status.HTTP_201_CREATED)
async def add_file(item_id: str, file: Annotated[UploadFile, File()], db: Db, principal: TrackerWriter) -> CardFileOut:
    await allow(db, "file", principal.sub, most=20)
    user = await people.local_user(db, principal)
    card = await _room(db, user, item_id)
    kind = (file.content_type or "").split(";")[0].strip().lower()
    data = await file.read(MAX_BYTES + 1)
    if kind not in TYPES or not data or len(data) > MAX_BYTES:
        raise Problem(422, "file-refused", "PDF, Word (docx), PNG, JPEG or text, up to 10 MB")
    await db.commit()  # storing and scanning take a while: neither the card nor a connection waits for it
    if not await _allowed():
        raise Problem(503, "files-off")
    name = (PurePath((file.filename or "").replace("\\", "/")).name or "file")[:200]
    core = get_core_client()
    try:
        # no person's name or card goes along: Core knows only that the file is Jaryan's
        stored = await core.store_file(name=name, content_type=kind, data=data, purpose="tracker_card")
    except CoreError as exc:
        if exc.status in (413, 415, 422):
            raise Problem(422, "file-refused", exc.detail) from exc
        raise Problem(503, "core-unavailable") from exc
    file_id = str(stored["file_id"])
    if stored.get("scan") != "clean":
        await core.delete_file(file_id)
        if stored.get("scan") == "infected":
            raise Problem(422, "file-infected")
        raise Problem(503, "core-unavailable", "The file could not be scanned now")
    try:
        await _room(db, user, item_id)  # another upload may have taken the last place meanwhile
    except Problem:
        await core.delete_file(file_id)
        raise
    row = CardFile(
        id=uuid.uuid4(),
        user_id=user.id,
        tracker_item_id=card.id,
        core_file_id=file_id,
        name=name,
        content_type=kind,
        size=len(data),
    )
    db.add(row)
    try:
        await db.flush()
    except Exception:
        await core.delete_file(file_id)  # or the bytes would stay with nobody to ask for them
        raise
    await db.refresh(row)
    return _out(row)


@router.get("/{item_id}/files/{file_id}/link", response_model=FileLink)
async def file_link(item_id: str, file_id: str, db: Db, principal: TrackerReader) -> FileLink:
    """A download address that works for one minute."""
    user = await people.local_user(db, principal)
    card = await tracker.own(db, user, parse_id(item_id, "tracker-not-found"))
    row = await _file(db, user, card, file_id)
    await db.commit()
    try:
        return FileLink(url=await get_core_client().file_url(row.core_file_id, ttl=60, download=True))
    except CoreError as exc:
        if exc.status == 404:
            raise Problem(404, "file-not-found") from exc
        raise Problem(503, "core-unavailable") from exc


@router.delete("/{item_id}/files/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_file(item_id: str, file_id: str, db: Db, principal: TrackerWriter) -> None:
    user = await people.local_user(db, principal)
    card = await tracker.own(db, user, parse_id(item_id, "tracker-not-found"))
    row = await _file(db, user, card, file_id)
    await db.commit()
    try:
        await get_core_client().delete_file(row.core_file_id)
    except CoreError as exc:
        raise Problem(503, "core-unavailable") from exc
    await db.delete(row)
