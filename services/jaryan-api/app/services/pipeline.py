"""The lanes and fields a person chose for their board.

Every lane belongs to one of the six stages, and every stage keeps a lane. So an event of Core or Vaght always finds
a place for the card, whatever the lanes are called.
"""

import secrets
import uuid
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlsplit

from jaryan_common.errors import Problem
from jaryan_common.models import Pipeline, TrackerItem, User
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

STAGES = ("saved", "applied", "interview", "offer", "rejected", "withdrawn")
# a built-in lane has the key of its stage and, until the person names it, the name each page has for the stage
BUILT_IN: list[dict[str, Any]] = [{"key": s, "name": None, "tone": "neutral", "stage": s} for s in STAGES]


async def of(db: AsyncSession, user_id: uuid.UUID) -> Pipeline:
    """The person's board. The built-in one is not stored, and has version 0."""
    found = await db.get(Pipeline, user_id)
    return found or Pipeline(user_id=user_id, lanes=[dict(lane) for lane in BUILT_IN], fields=[], version=0)


def _refuse(detail: str) -> Problem:
    return Problem(422, "invalid-pipeline", detail)


def _keyed(rows: list[dict[str, Any]], known: dict[str, dict[str, Any]], what: str) -> list[dict[str, Any]]:
    """New rows get a key from here; a key that is sent must be one the board has."""
    keys = [row["key"] for row in rows if row.get("key")]
    if len(set(keys)) != len(keys) or not set(keys) <= set(known):
        raise _refuse(f"unknown or repeated {what}")
    return [{**row, "key": row.get("key") or secrets.token_hex(4)} for row in rows]


async def save(
    db: AsyncSession, user: User, *, lanes: list[dict[str, Any]], fields: list[dict[str, Any]], version: int
) -> Pipeline:
    """``user`` must be locked."""
    board = await of(db, user.id)
    if board.version != version:
        raise Problem(409, "version-conflict", f"The board is at version {board.version}, not {version}")
    old_lanes = {lane["key"]: lane for lane in board.lanes}
    old_fields = {field["key"]: field for field in board.fields}
    lanes, fields = _keyed(lanes, old_lanes, "lane"), _keyed(fields, old_fields, "field")
    if any(old_lanes[lane["key"]]["stage"] != lane["stage"] for lane in lanes if lane["key"] in old_lanes):
        raise _refuse("the stage of a lane does not change; add a lane instead")
    if missing := [stage for stage in STAGES if stage not in {lane["stage"] for lane in lanes}]:
        raise _refuse(f"no lane is left for: {', '.join(missing)}")
    if any(lane["name"] is None and lane["key"] != lane["stage"] for lane in lanes):
        raise _refuse("a lane needs a name")
    if any(old_fields[f["key"]]["kind"] != f["kind"] for f in fields if f["key"] in old_fields):
        raise _refuse("the kind of a field does not change; add a field instead")
    if any((field["kind"] == "choice") != bool(field["options"]) for field in fields):
        raise _refuse("a field with choices needs its choices, and only such a field")
    kept_lanes, kept_fields = {lane["key"] for lane in lanes}, {field["key"] for field in fields}
    if gone := set(old_lanes) - kept_lanes:
        await db.execute(
            update(TrackerItem)
            .where(TrackerItem.user_id == user.id, TrackerItem.lane.in_(gone))
            .values(lane=None, updated_at=TrackerItem.updated_at)
        )
    if set(old_fields) - kept_fields:  # what a removed field held is deleted, not hidden
        rows = await db.execute(select(TrackerItem).where(TrackerItem.user_id == user.id).with_for_update())
        for card in rows.scalars():
            if card.extra:
                card.extra = {k: v for k, v in card.extra.items() if k in kept_fields} or None
    board.lanes, board.fields, board.version = lanes, fields, version + 1
    db.add(board)
    await db.flush()
    return board


def _value(field: dict[str, Any], raw: str, previous: str | None = None) -> str:
    raw, kind = raw.strip(), field["kind"]
    try:
        if kind == "number":
            number = Decimal(raw)
            if not number.is_finite():
                raise ValueError(raw)
            return format(number, "f")
        if kind == "date":
            return date.fromisoformat(raw).isoformat()
    except (ValueError, InvalidOperation) as exc:
        raise Problem(422, "invalid-field", f"{field['name']}: not a {kind}") from exc
    if kind == "link":
        parts = urlsplit(raw)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise Problem(422, "invalid-field", f"{field['name']}: not a link")
    # Removing an option affects new selections. A card can still retain its own saved choice.
    if kind == "choice" and raw != previous and raw not in field["options"]:
        raise Problem(422, "invalid-field", f"{field['name']}: not one of the choices")
    return raw


async def settle(
    db: AsyncSession, user_id: uuid.UUID, changes: dict[str, Any], *, current: TrackerItem | None = None
) -> None:
    """Make ``lane``, ``stage`` and ``extra`` of a change agree with the person's board."""
    if not {"lane", "stage", "extra"} & set(changes):
        return
    board = await of(db, user_id)
    was = current.stage if current is not None else None
    if changes.get("lane"):
        lane = next((lane for lane in board.lanes if lane["key"] == changes["lane"]), None)
        if lane is None:
            raise Problem(422, "invalid-field", "unknown lane")
        if changes.get("stage") not in (None, lane["stage"]):
            raise Problem(422, "invalid-field", "the lane belongs to another stage")
        changes["stage"] = lane["stage"]
        if current is not None and current.lane is None and was == lane["stage"]:
            # A card from an event is shown in the first lane. Resubmitting that default
            # is not a manual move and must not stop subsequent application updates.
            first = next(item for item in board.lanes if item["stage"] == was)
            if lane["key"] == first["key"]:
                changes["lane"] = None
    elif changes.get("stage") not in (None, was):
        changes["lane"] = None  # the first lane of the new stage
    if "extra" in changes:
        fields = {field["key"]: field for field in board.fields}
        given = {k: v for k, v in (changes["extra"] or {}).items() if v.strip()}
        if not set(given) <= set(fields):
            raise Problem(422, "invalid-field", "unknown field")
        saved = current.extra if current is not None and current.extra else {}
        changes["extra"] = {key: _value(fields[key], value, saved.get(key)) for key, value in given.items()} or None


def lane_name(board: Pipeline, item: TrackerItem) -> str | None:
    """The person's own name for where a card stands; None when the page's name for the stage is meant."""
    own = next((lane for lane in board.lanes if lane["key"] == item.lane and lane["stage"] == item.stage), None)
    first = next(lane for lane in board.lanes if lane["stage"] == item.stage)
    name: str | None = (own or first)["name"]
    return name
