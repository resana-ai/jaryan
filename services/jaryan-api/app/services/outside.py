"""What other Resana products tell Jaryan about a person: meetings booked in Vaght, interviews practised in
Sohbat, applications sent with Jooya."""

import time
import uuid
from datetime import datetime
from typing import Any
from urllib.parse import urlsplit

from jaryan_common.clock import utcnow
from jaryan_common.core_client import CoreClient, CoreError, path_id
from jaryan_common.models import OutsideFact, TrackerItem, User
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import reminders, tracker


async def record(
    db: AsyncSession,
    user: User,
    *,
    product: str,
    ref_id: str,
    state: str,
    at: datetime,
    minutes: int | None = None,
    card: TrackerItem | None = None,
) -> None:
    await db.execute(
        insert(OutsideFact)
        .values(
            id=uuid.uuid4(),
            user_id=user.id,
            product=product,
            ref_id=str(ref_id)[:80],
            state=state,
            tracker_item_id=card.id if card else None,
            minutes=minutes,
            happened_at=at,
            received_at=utcnow(),
        )
        .on_conflict_do_nothing(constraint="uq_outside_fact")
    )


async def meeting_changed(db: AsyncSession, *, ref_id: str, new_ref: str, state: str, at: datetime) -> None:
    """A meeting moved or was cancelled. Its time leaves the card at once, so that nobody is reminded of a wrong hour.
    The event says no new time; the person sees it from Vaght and puts it on the card."""
    rows = await db.execute(
        select(OutsideFact)
        .where(OutsideFact.product == "vaght", OutsideFact.ref_id == ref_id)
        .order_by(OutsideFact.id)
        .with_for_update()
    )
    for fact in rows.scalars().all():  # more than one person may have put the same meeting on a card
        await _meeting_changed(db, fact, new_ref=new_ref, state=state, at=at)


async def _meeting_changed(db: AsyncSession, fact: OutsideFact, *, new_ref: str, state: str, at: datetime) -> None:
    was = fact.starts_at
    fact.ref_id, fact.state, fact.starts_at, fact.happened_at, fact.received_at = new_ref, state, None, at, utcnow()
    if fact.tracker_item_id is None:
        return
    card = await db.get(TrackerItem, fact.tracker_item_id, with_for_update=True)
    if card is None:
        return
    tracker.log(db, card, f"meeting_{state}", actor="vaght")
    if was is not None and card.interview_at == was:  # the person's own time stays
        card.interview_at = None
        await reminders.reschedule_interview(db, card, "fa")
    card.version += 1
    await db.flush()


STEPS = {
    ("interview", "scheduled"): "interview",
    ("interview", "rescheduled"): "interview_moved",
    ("interview", "cancelled"): "interview_off",
    ("offer", "sent"): "offer",
    ("offer", "rescheduled"): "offer",
    ("offer", "cancelled"): "offer_off",
}


async def next_step(
    db: AsyncSession,
    card: TrackerItem,
    *,
    application_id: str,
    kind: str,
    state: str,
    when: datetime | None,
    at: datetime,
) -> None:
    """The step the employer planned, as Core passes it on. It fills an empty date of the card or replaces the one an
    earlier step filled; a date that the person wrote stays. ``card`` must be locked."""
    known = STEPS.get((kind, state))
    if known is None:
        return
    ref = application_id if kind == "interview" else f"{application_id}:{kind}"
    fact = (
        await db.execute(
            select(OutsideFact)
            .where(OutsideFact.user_id == card.user_id, OutsideFact.product == "core", OutsideFact.ref_id == ref)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if fact is not None and fact.happened_at > at:
        return  # an older event that came late
    was = fact.starts_at if fact else None
    if fact is None:
        fact = OutsideFact(id=uuid.uuid4(), user_id=card.user_id, product="core", ref_id=ref)
        db.add(fact)
    when = None if state == "cancelled" else when
    fact.tracker_item_id, fact.state, fact.starts_at = card.id, known, when
    fact.happened_at, fact.received_at = at, utcnow()
    field = "interview_at" if kind == "interview" else "next_action_at"
    if getattr(card, field) in (None, was) and getattr(card, field) != when:
        setattr(card, field, when)
        if kind == "interview":
            await reminders.reschedule_interview(db, card, "fa")
    card.version += 1
    tracker.log(db, card, f"step_{known}", actor="core_application")
    await db.flush()


async def put_on_card(
    db: AsyncSession, user: User, card: TrackerItem, *, booking_id: str, starts_at: datetime, locale: str
) -> None:
    """The person's own choice: this meeting is the interview of this card. ``card`` must be locked."""
    changes: dict[str, Any] = {"interview_at": starts_at}
    if tracker.ORDER[card.stage] < tracker.ORDER["interview"]:
        changes["stage"] = "interview"
    await tracker.change(db, user, card, changes, actor="user", locale=locale)
    tracker.log(db, card, "meeting_linked", actor="vaght")
    values = {"tracker_item_id": card.id, "state": "booked", "starts_at": starts_at}
    await db.execute(
        insert(OutsideFact)
        .values(
            id=uuid.uuid4(),
            user_id=user.id,
            product="vaght",
            ref_id=booking_id,
            happened_at=utcnow(),
            received_at=utcnow(),
            **values,
        )
        .on_conflict_do_update(constraint="uq_outside_fact", set_=values)
    )
    await db.flush()


SIBLINGS = ("jooya", "vitrin", "sohbat", "shafaf", "separ", "tajrobe", "vaght")
_known: tuple[float, list[dict[str, str | None]]] = (0.0, [])


async def siblings(core: CoreClient) -> list[dict[str, str | None]]:
    """The products a card can lead to, with the address Core has for each. Kept for five minutes."""
    global _known
    until, items = _known
    if time.monotonic() < until:
        return items
    items = []
    for name in SIBLINGS:  # one by one: Core's whole list needs a scope that Jaryan does not have
        try:
            product = await core.call("GET", f"/products/{path_id('name', name)}")
        except CoreError as exc:
            if exc.status != 404:
                raise
            continue
        if not product.get("public_url"):
            continue
        mcp = urlsplit(str((product.get("mcp") or {}).get("url") or ""))
        items.append(
            {
                "id": name,
                "url": str(product["public_url"]).rstrip("/"),
                "api_url": f"{mcp.scheme}://{mcp.netloc}" if mcp.netloc else None,
            }
        )
    _known = (time.monotonic() + 300, items)
    return items
