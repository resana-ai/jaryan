"""The local user behind a Core user id, and the limits of their plan."""

import logging
import time
from datetime import timedelta
from typing import Any
from weakref import WeakKeyDictionary

from jaryan_common.clock import utcnow
from jaryan_common.core_auth import Principal
from jaryan_common.core_client import CoreClient, CoreError, get_core_client
from jaryan_common.models import (
    FREE_INSTANT_ALERTS,
    FREE_TRACKER_ITEMS,
    User,
    UserOrg,
    UserSettings,
)
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)
LIMITS_FRESH_FOR = timedelta(hours=1)
PAUSE = 60.0  # seconds without another try after Core did not answer
_paused: WeakKeyDictionary[CoreClient, float] = WeakKeyDictionary()


async def user_by_core_id(db: AsyncSession, core_user_id: str, *, lock: bool = False) -> User:
    """Find or create, safely when two first requests arrive together."""
    await db.execute(
        insert(User).values(core_user_id=core_user_id).on_conflict_do_nothing(index_elements=["core_user_id"])
    )
    query = select(User).where(User.core_user_id == core_user_id)
    user = (await db.execute(query.with_for_update() if lock else query)).scalar_one()
    await db.execute(insert(UserSettings).values(user_id=user.id).on_conflict_do_nothing(index_elements=["user_id"]))
    return user


async def local_user(db: AsyncSession, principal: Principal, *, lock: bool = False) -> User:
    if lock:  # something is going to be added, which needs the limits of the plan
        await limits_ahead(db, principal.sub)
    return await user_by_core_id(db, principal.sub, lock=lock)


async def settings_of(db: AsyncSession, user: User) -> UserSettings:
    return (await db.execute(select(UserSettings).where(UserSettings.user_id == user.id))).scalar_one()


def _best(plans: list[dict[str, Any]], key: str, free: int) -> int | None:
    """The most generous of a person's organisations. ``None`` in a plan means without a limit."""
    found = [p["limits"][key] for p in plans if key in (p.get("limits") or {})]
    if not found:
        return free
    return None if any(v is None or int(v) < 0 for v in found) else max(int(v) for v in found)


async def _plans(core: CoreClient, core_user_id: str) -> tuple[list[str], list[dict[str, Any]]]:
    """The organisations come from Core too, never from a header the caller sent."""
    account = await core.user(core_user_id)
    orgs = [str(o["id"]) for o in account.get("orgs") or []]
    plans = []
    for org_id in orgs:
        try:
            plans.append(await core.entitlements(org_id))
        except CoreError as exc:
            if exc.status not in (403, 404):  # no plan for Jaryan there
                raise
    return orgs, plans


def _stale(settings: UserSettings) -> bool:
    checked = settings.limits_checked_at
    old = checked is None or checked < utcnow() - LIMITS_FRESH_FOR
    return old and time.monotonic() >= _paused.get(get_core_client(), 0.0)


async def refresh_limits(db: AsyncSession, user: User, settings: UserSettings) -> None:
    core = get_core_client()
    try:
        orgs, plans = await _plans(core, str(user.core_user_id))
    except CoreError as exc:
        # A missing or inaccessible account says nothing about Core's availability to other members.
        if exc.status >= 500 or exc.status in (408, 429):
            _paused[core] = time.monotonic() + PAUSE
        raise
    settings.instant_alerts_quota = _best(plans, "alerts_instant", FREE_INSTANT_ALERTS)
    settings.tracker_cards_limit = _best(plans, "tracker_max_items", FREE_TRACKER_ITEMS)
    settings.limits_checked_at = utcnow()
    await db.execute(delete(UserOrg).where(UserOrg.user_id == user.id))
    db.add_all(UserOrg(user_id=user.id, org_id=org_id) for org_id in dict.fromkeys(orgs))


async def limits_of(db: AsyncSession, user: User, settings: UserSettings | None = None) -> UserSettings:
    """Settings with limits at most an hour old. When Core is away the last limits it gave still hold."""
    settings = settings or await settings_of(db, user)
    if _stale(settings):
        try:
            await refresh_limits(db, user, settings)
        except CoreError as exc:
            logger.warning("limits not refreshed from Core: %s", exc.detail)
    return settings


async def limits_ahead(db: AsyncSession, core_user_id: str) -> None:
    """The same, before the real work begins: the connection goes back while Core is asked, and no row is locked."""
    user = await user_by_core_id(db, core_user_id)
    settings = await settings_of(db, user)
    if not _stale(settings):
        return
    await db.commit()
    await limits_of(db, user, settings)
    await db.commit()
