"""Core ends a tool call after 30 seconds, and its next try carries the same ``Idempotency-Key``.

No tool here waits for a model, so each has to finish in time: one that does not is stopped and what it began is rolled
back. ``once`` keeps the first answer under the key, so that a change is made one time whichever replica is asked.
"""

import asyncio
import functools
import hashlib
import inspect
import json
import time
from collections.abc import Awaitable, Callable
from datetime import timedelta
from typing import Any

from jaryan_common.clock import utcnow
from jaryan_common.db import session_factory
from jaryan_common.models import ToolCall
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from pydantic_core import to_jsonable_python
from sqlalchemy import and_, delete, select, update
from sqlalchemy.dialects.postgresql import insert

from app.mcp.auth import caller

LONGEST = 25.0  # seconds, and five less than Core waits
LOOK_AGAIN = 0.3
LOST = timedelta(minutes=2)  # no call takes so long: the process that made it has ended
_running: set[asyncio.Task[Any]] = set()


def _key(tool: str, header: str, org_id: str | None, given: Any) -> str:
    said = json.dumps([tool, header, org_id, to_jsonable_python(given)], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(said.encode()).hexdigest()


async def _claim(person: str, key: str) -> bool:
    """True for the one call that has to do the work."""
    now = utcnow()
    row = insert(ToolCall).values(core_user_id=person, key=key, started_at=now)
    row = row.on_conflict_do_update(
        index_elements=[ToolCall.core_user_id, ToolCall.key],
        set_={"started_at": now},
        where=and_(ToolCall.answer.is_(None), ToolCall.started_at < now - LOST),
    )
    async with session_factory()() as db:
        mine = await db.scalar(row.returning(ToolCall.key))
        await db.commit()
    return mine is not None


async def _keep(person: str, key: str, work: Callable[[], Awaitable[Any]]) -> Any:
    mine = and_(ToolCall.core_user_id == person, ToolCall.key == key)
    done = False
    try:
        answer = to_jsonable_python(await work())
        done = answer.get("status") != "pending_approval"  # after the person's yes the same call does it
    finally:
        async with session_factory()() as db:
            await db.execute(
                update(ToolCall).where(mine).values(answer=answer) if done else delete(ToolCall).where(mine)
            )
            await db.commit()
    return answer


async def once(person: str, key: str, work: Callable[[], Awaitable[Any]]) -> Any:
    """The answer of the first call with this key, also while that one still runs."""
    until = time.monotonic() + LONGEST
    while time.monotonic() < until:
        if await _claim(person, key):
            task = asyncio.create_task(_keep(person, key, work))
            _running.add(task)
            task.add_done_callback(_running.discard)
            return await asyncio.shield(task)  # it ends even when the caller has gone
        async with session_factory()() as db:
            answer = await db.scalar(
                select(ToolCall.answer).where(ToolCall.core_user_id == person, ToolCall.key == key)
            )
        if answer is not None:
            return answer
        await asyncio.sleep(LOOK_AGAIN)
    raise ToolError("unavailable: it is not known whether this was done. Read the list before trying again")


def guarded(name: str, scope: str, tool: Callable[..., Any], *, changes: bool) -> Callable[..., Any]:
    """``tool`` within the time Core waits, and a change one time for each ``Idempotency-Key`` of the same person."""

    async def in_time(ctx: Context, given: dict[str, Any]) -> Any:
        try:
            async with asyncio.timeout(LONGEST):
                return await tool(ctx, **given)
        except TimeoutError as exc:
            what = "Look whether it was done before trying again" if changes else "Ask for less, or try once more"
            raise ToolError(f"unavailable: this took too long and was stopped. {what}") from exc

    @functools.wraps(tool)
    async def call(ctx: Context, **given: Any) -> Any:
        request = ctx.request_context.request
        header = request.headers.get("idempotency-key") if changes and request is not None else None
        if not header:
            return await in_time(ctx, given)
        person = await caller(ctx, scope)
        return await once(person.sub, _key(name, header, person.org_id, given), lambda: in_time(ctx, given))

    call.__annotations__ = tool.__annotations__
    call.__signature__ = inspect.signature(tool)  # type: ignore[attr-defined]
    return call
