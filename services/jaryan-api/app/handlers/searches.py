"""Searches a person keeps, to open again with one click. An alert is the kind that also writes to them."""

import uuid
from typing import Any

from fastapi import APIRouter, status
from jaryan_common.errors import Problem
from jaryan_common.matching import JobFilters
from jaryan_common.models import SavedSearch
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.deps import AlertsReader, AlertsWriter, Db, parse_id
from app.services import people

router = APIRouter(prefix="/me/searches", tags=["Searches"])
MAX = 20


class SearchIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    query: str | None = Field(default=None, max_length=200)
    filters: JobFilters = Field(default_factory=JobFilters)


class SearchOut(BaseModel):
    id: str
    name: str
    query: str | None
    filters: dict[str, Any]


def _out(row: SavedSearch) -> SearchOut:
    return SearchOut(id=str(row.id), name=row.name, query=row.query, filters=row.filters)


@router.get("", response_model=list[SearchOut])
async def list_searches(db: Db, principal: AlertsReader) -> list[SearchOut]:
    user = await people.local_user(db, principal)
    rows = await db.execute(select(SavedSearch).where(SavedSearch.user_id == user.id).order_by(SavedSearch.name))
    return [_out(r) for r in rows.scalars()]


@router.post("", response_model=SearchOut, status_code=status.HTTP_201_CREATED)
async def keep_search(body: SearchIn, db: Db, principal: AlertsWriter) -> SearchOut:
    user = await people.local_user(db, principal, lock=True)
    name = body.name.strip()
    if not name:
        raise Problem(422, "invalid-request", "A search needs a name")
    names = set((await db.execute(select(SavedSearch.name).where(SavedSearch.user_id == user.id))).scalars())
    if name in names:
        raise Problem(409, "search-exists")
    if len(names) >= MAX:
        raise Problem(403, "search-limit-reached", limit=MAX)
    row = SavedSearch(
        id=uuid.uuid4(),
        user_id=user.id,
        name=name,
        query=(body.query or "").strip() or None,
        filters=body.filters.model_dump(mode="json", exclude_defaults=True),
    )
    db.add(row)
    await db.flush()
    return _out(row)


@router.delete("/{search_id}", status_code=status.HTTP_204_NO_CONTENT)
async def forget_search(search_id: str, db: Db, principal: AlertsWriter) -> None:
    user = await people.local_user(db, principal)
    row = await db.get(SavedSearch, parse_id(search_id, "search-not-found"))
    if row is None or row.user_id != user.id:
        raise Problem(404, "search-not-found")
    await db.delete(row)
