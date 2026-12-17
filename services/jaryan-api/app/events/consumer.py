"""What Jaryan does when Core or a sibling product announces something. Every event is handled once."""

import logging
import uuid
from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Any

from jaryan_common.clock import to_utc, utcnow
from jaryan_common.core_client import CoreClient, CoreError, path_id
from jaryan_common.models import (
    CanonicalJob,
    ProcessedEvent,
    TrackerItem,
    User,
    UserIntegration,
    UserOrg,
    UserSettings,
)
from sqlalchemy import String, cast, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.events.refusals import lasting
from app.services import outside, people, privacy, tracker

logger = logging.getLogger(__name__)
Event = dict[str, Any]


class Invalid(ValueError):
    """The event cannot be understood, now or later."""


def _user_id(data: dict[str, Any]) -> str:
    value = data.get("user_id")
    if not isinstance(value, str):
        raise Invalid("invalid user_id")
    path_id("user_id", value)
    return value


async def _dsr(db: AsyncSession, core: CoreClient, event: Event) -> dict[str, Any] | None:
    """Export or erase. The answer to Core is returned, and sent only after this transaction is committed."""
    data = event["data"]
    products = data.get("products", ["jaryan"])
    if not isinstance(products, list) or "jaryan" not in products:
        return None
    dsr_id, kind, subject = data.get("dsr_id"), data.get("kind"), data.get("subject")
    if not dsr_id or kind not in ("access", "delete"):
        raise Invalid(f"unknown DSR kind {kind!r}")
    # The erasure commits before the receipt goes to Core. Check its ID first.
    path_id("dsr_id", dsr_id)
    if not isinstance(subject, dict):
        raise Invalid("invalid data request subject")
    if "user_id" in subject:
        _user_id(subject)
    for field in ("emails", "phones"):
        contacts = subject.get(field, [])
        if not isinstance(contacts, list) or any(not isinstance(s, str) or not s.strip() for s in contacts):
            raise Invalid(f"invalid {field}")
    if kind == "delete":
        return {"dsr_id": dsr_id, "summary": {"deleted": await privacy.erase(db, subject)}}
    return {"dsr_id": dsr_id, "export_of": subject}  # made when it is sent, so that no copy of the data waits here


async def _user_deleted(db: AsyncSession, core: CoreClient, event: Event) -> None:
    await privacy.erase(db, {"user_id": _user_id(event["data"])})


async def _consent_revoked(db: AsyncSession, core: CoreClient, event: Event) -> None:
    """Cards made under this grant stay with the person as their own notes, and no longer follow the application."""
    grant_id = event["data"].get("grant_id")
    if not grant_id:
        raise Invalid("no grant_id")
    await db.execute(
        update(TrackerItem)
        .where(TrackerItem.grant_id == grant_id)
        .values(grant_id=None, core_application_id=None, version=TrackerItem.version + 1)
    )


async def _entitlement_changed(db: AsyncSession, core: CoreClient, event: Event) -> None:
    """The next request or alert of each member reads the new limits from Core."""
    data = event["data"]
    if data.get("product") not in (None, "jaryan"):
        return
    members = select(UserOrg.user_id).where(UserOrg.org_id == str(data.get("org_id")))
    await db.execute(update(UserSettings).where(UserSettings.user_id.in_(members)).values(limits_checked_at=None))


async def _opted_in(db: AsyncSession, core_user_id: str, kind: str) -> User | None:
    return (
        await db.execute(
            select(User)
            .join(UserIntegration, UserIntegration.user_id == User.id)
            .where(User.core_user_id == core_user_id, UserIntegration.kind == kind, UserIntegration.enabled.is_(True))
            .with_for_update(of=User)
        )
    ).scalar_one_or_none()


async def _track(
    db: AsyncSession,
    *,
    core_user_id: str,
    integration: str,
    application_id: str,
    stage: str,
    origin: str,
    job_ref: str | None,
    grant_id: str | None,
) -> bool:
    """``False`` when no card was found or made although the person asked for them."""
    user = await _opted_in(db, core_user_id, integration)
    if user is None:
        return True
    card = (
        await db.execute(
            select(TrackerItem).where(TrackerItem.user_id == user.id, TrackerItem.core_application_id == application_id)
        )
    ).scalar_one_or_none()
    job = None
    if card is None and job_ref:
        # compared as text: the id may belong to another product and need not be a UUID
        job = (
            await db.execute(select(CanonicalJob).where(cast(CanonicalJob.id, String) == str(job_ref)))
        ).scalar_one_or_none()
        if job is not None:
            card = await tracker.find(db, user, job_id=job.id, url=None)
    if card is None:
        if job is None:
            logger.info("application %s names no job Jaryan knows; no card is made", application_id)
            return False
        limit = (await people.limits_of(db, user)).tracker_cards_limit
        if limit is not None and await tracker.active_count(db, user.id) >= limit:
            logger.info("the tracker is full; no card for application %s", application_id)
            return False
        card = TrackerItem(
            user_id=user.id,
            job_id=job.id,
            title=job.title[:500],
            company_name=job.company,
            stage="saved",
            stage_set_by_user=False,
            origin=origin,
            version=1,
        )
        db.add(card)
        await db.flush()
        tracker.log(db, card, "created", to="saved", actor=origin)
    card.core_application_id = application_id
    card.grant_id = grant_id
    await tracker.advance(db, card, stage, actor=origin)
    return True


async def _application(db: AsyncSession, core: CoreClient, event: Event) -> None:
    """Core's event has no applicant, so the application is read from Core. Core answers only for applications
    whose job belongs to Jaryan; for every other one there is nobody to show a card to, and nothing happens."""
    data = event["data"]
    application_id = data.get("application_id")
    if not application_id:
        raise Invalid("no application_id")
    try:
        application = await core.call(
            "GET", f"/applications/{path_id('application_id', application_id)}", org_id=event.get("tenantid")
        )
    except CoreError as exc:
        if exc.status in (400, 403, 404):
            logger.info("Core does not show application %s to Jaryan (%s)", application_id, exc.status)
            return
        raise
    stage = tracker.CORE_STAGE.get(str(data.get("status") or application.get("status") or "submitted"))
    if stage is None:
        raise Invalid(f"unknown application status {data.get('status')!r}")
    person = str(application["user_id"])
    await _track(
        db,
        core_user_id=person,
        integration="core_applications",
        application_id=str(application_id),
        stage=stage,
        origin="core_application",
        job_ref=application.get("external_job_id"),
        grant_id=application.get("grant_id"),
    )
    step = data.get("step")
    user = await _opted_in(db, person, "core_applications") if isinstance(step, dict) else None
    if user is None or not isinstance(step, dict):
        return
    card = (
        await db.execute(
            select(TrackerItem)
            .where(TrackerItem.user_id == user.id, TrackerItem.core_application_id == str(application_id))
            .with_for_update()
        )
    ).scalar_one_or_none()
    if card is None:
        return
    when = step.get("starts_at") or step.get("respond_by")
    try:
        moment = to_utc(datetime.fromisoformat(str(when))) if when else None
    except ValueError as exc:
        raise Invalid("a step with a broken time") from exc
    await outside.next_step(
        db,
        card,
        application_id=str(application_id),
        kind=str(step.get("kind")),
        state=str(step.get("state")),
        when=moment,
        at=_at(event),
    )


async def _jooya(db: AsyncSession, core: CoreClient, event: Event) -> None:
    """Jooya names the job by its own id or Core's, without a title. When it is not a job of Jaryan the application
    is noted, and the person opens it in Jooya."""
    data = event["data"]
    person, application_id = data.get("user_id"), data.get("application_id")
    if not person or not application_id:
        raise Invalid("no user_id or application_id")
    on_a_card = await _track(
        db,
        core_user_id=str(person),
        integration="jooya_applications",
        # the same application also comes from Core when Jooya sent it through Core: one card for both
        application_id=str(data.get("core_application_id") or f"jooya:{application_id}"),
        stage="applied",
        origin="jooya",
        job_ref=(data.get("job_ref") or {}).get("id"),
        grant_id=None,
    )
    user = None if on_a_card else await _opted_in(db, str(person), "jooya_applications")
    if user is not None:
        await outside.record(db, user, product="jooya", ref_id=application_id, state="sent", at=_at(event))


def _at(event: Event) -> datetime:
    try:
        return to_utc(datetime.fromisoformat(str(event["time"])))
    except (KeyError, ValueError):
        return utcnow()


async def _booked(db: AsyncSession, core: CoreClient, event: Event) -> None:
    """Vaght's event has no time and no names. The person sees those when they open the tracker, from Vaght itself."""
    data = event["data"]
    if not data.get("booking_id"):
        raise Invalid("no booking_id")
    guest = data.get("guest_resana_user_id")
    user = await _opted_in(db, str(guest), "vaght_meetings") if guest else None
    if user is not None:
        await outside.record(db, user, product="vaght", ref_id=data["booking_id"], state="booked", at=_at(event))


async def _booking_changed(db: AsyncSession, core: CoreClient, event: Event) -> None:
    data = event["data"]
    if not data.get("booking_id"):
        raise Invalid("no booking_id")
    old = data.get("previous_booking_id")
    await outside.meeting_changed(
        db,
        ref_id=old or data["booking_id"],
        new_ref=data["booking_id"],
        state="moved" if old else "cancelled",
        at=_at(event),
    )


async def _practised(db: AsyncSession, core: CoreClient, event: Event) -> None:
    data = event["data"]
    if not data.get("user_id") or not data.get("session_id"):
        raise Invalid("no user_id or session_id")
    user = await _opted_in(db, str(data["user_id"]), "sohbat_practice")
    if user is not None:
        minutes = max(1, round(int(data.get("duration_sec") or 0) / 60))
        await outside.record(
            db, user, product="sohbat", ref_id=data["session_id"], state="practised", at=_at(event), minutes=minutes
        )


async def _resume_made(db: AsyncSession, core: CoreClient, event: Event) -> None:
    """A résumé that Vitrin made for a posting of Jaryan: the card remembers which version it was."""
    data = event["data"]
    made_for = data.get("tailored_for") or {}
    if made_for.get("source") != "jaryan":
        return
    if not data.get("owner_id") or not data.get("resume_id") or not data.get("version_id"):
        raise Invalid("no owner_id, resume_id or version_id")
    user = await _opted_in(db, str(data["owner_id"]), "vitrin_resumes")
    try:
        job_id = uuid.UUID(str(made_for.get("ref")))
    except ValueError:
        return
    card = await tracker.find(db, user, job_id=job_id, url=None) if user else None
    if user is None or card is None:
        return
    await outside.record(
        db,
        user,
        product="vitrin",
        ref_id=f"{data['resume_id']}:{data['version_id']}",
        state=f"resume_{str(data.get('format'))[:10]}",
        at=_at(event),
        card=card,
    )
    tracker.log(db, card, "resume_made", actor="vitrin")


HANDLERS: dict[str, Callable[[AsyncSession, CoreClient, Event], Awaitable[dict[str, Any] | None]]] = {
    "core.dsr.requested": _dsr,
    "core.user.deleted": _user_deleted,
    "core.consent.revoked": _consent_revoked,
    "core.entitlement.changed": _entitlement_changed,
    "core.application.created": _application,
    "core.application.status_changed": _application,
    "jooya.application.submitted": _jooya,
    "vaght.booking.created": _booked,
    "vaght.booking.rescheduled": _booking_changed,
    "vaght.booking.cancelled": _booking_changed,
    "sohbat.practice.completed": _practised,
    "vitrin.resume.exported": _resume_made,
}


DATA_REQUESTS = {"core.dsr.requested", "core.user.deleted"}


async def handle(sessions: async_sessionmaker[AsyncSession], core: CoreClient, event: Event) -> bool:
    """Handle one event. ``False`` when it was already done or is not for Jaryan.

    Raises ``CoreError`` when Core is away: nothing is committed and the same event must come again.
    An erasure is committed together with the answer it owes; only the answer is repeated until Core takes it.
    """
    handler = HANDLERS.get(event["type"])
    if handler is None or not isinstance(event.get("data"), dict):
        return False
    async with sessions() as db:
        first = await db.scalar(
            insert(ProcessedEvent)
            .values(event_id=event["id"], event_type=event["type"], processed_at=utcnow())
            .on_conflict_do_nothing()
            .returning(ProcessedEvent.event_id)
        )
        if first is not None:
            answer = await handler(db, core, event)
            if answer is not None:
                await db.execute(
                    update(ProcessedEvent).where(ProcessedEvent.event_id == event["id"]).values(pending_answer=answer)
                )
            await db.commit()
    await answer_core(sessions, core, event["id"])
    return first is not None


async def take(sessions: async_sessionmaker[AsyncSession], core: CoreClient, event: Event) -> bool:
    """Handle one event of the topic. Raises only when a service is away: then the same event comes again.

    One that can never be handled is passed over with a record of why, so that it does not hold up everybody else.
    A data request is never passed over: it stays open, and ``answer_waiting`` tries it again until it is done.
    """
    for attempt in (1, 2):
        try:
            return await handle(sessions, core, event)
        except Exception as exc:
            if isinstance(exc, IntegrityError) and attempt == 1:
                continue  # may be a race with a request of the same person
            if not await _kept(sessions, event, exc):
                raise
    return False


async def _kept(sessions: async_sessionmaker[AsyncSession], event: Event, exc: Exception) -> bool:
    """Whether the event may be left: its work is done and only the answer waits, or it can never be handled."""
    is_open = event["type"] in DATA_REQUESTS
    async with sessions() as db:
        done = await db.get(ProcessedEvent, event["id"])
        if done is None:
            if not lasting(exc):
                return False
            db.add(
                ProcessedEvent(
                    event_id=event["id"],
                    event_type=event["type"],
                    pending_answer={"event": event} if is_open else None,
                    last_error=repr(exc)[:500],
                )
            )
            await db.commit()
    if is_open:
        logger.error("ALARM data request %s stays open: %r", event["id"], exc)
    else:
        logger.error("passed over %s %s: %r", event["type"], event["id"], exc)
    return True


async def answer_core(sessions: async_sessionmaker[AsyncSession], core: CoreClient, event_id: str) -> None:
    async with sessions() as db:
        row = (
            await db.execute(
                select(ProcessedEvent)
                .where(ProcessedEvent.event_id == event_id, ProcessedEvent.pending_answer.is_not(None))
                .with_for_update()
            )
        ).scalar_one_or_none()
        if row is None or row.pending_answer is None:
            return
        answer = dict(row.pending_answer)
        if (event := answer.get("event")) is not None:  # the request itself could not be done yet
            answer = await HANDLERS[event["type"]](db, core, event) or {}
            row.pending_answer, row.last_error = answer or None, None
            await db.commit()
            if answer:
                await answer_core(sessions, core, event_id)
            return
        if (subject := answer.pop("export_of", None)) is not None:
            # Core puts the summary into the file that the person downloads
            held = await privacy.export(db, subject)
            answer["summary"] = {"exported": privacy.counts(held), "data": privacy.as_json(held)}
        await core.dsr_result(**answer)
        row.pending_answer = None
        await db.commit()


async def answer_waiting(sessions: async_sessionmaker[AsyncSession], core: CoreClient) -> None:
    """Data requests that are still open, and results Core did not take. Each on its own: one that Core refuses stays
    open and raises an alarm in every round, and the others go on."""
    async with sessions() as db:
        waiting = select(ProcessedEvent.event_id).where(ProcessedEvent.pending_answer.is_not(None))
        ids = (await db.execute(waiting.order_by(ProcessedEvent.processed_at))).scalars().all()
    for event_id in ids:
        try:
            await answer_core(sessions, core, event_id)
        except Exception as exc:
            logger.error("ALARM data request %s is still open: %r", event_id, exc)
