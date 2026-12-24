"""Outbox relay, consumed events, DSR and erasure, reminders."""

import json
from datetime import timedelta

import httpx
import pytest
import yaml
from jaryan_common.clock import utcnow
from jaryan_common.core_client import CoreError, get_core_client
from jaryan_common.models import (
    Alert,
    CardFile,
    JobReport,
    OutboxEvent,
    ProcessedEvent,
    Reminder,
    SavedJob,
    Source,
    SourceClaim,
    TrackerActivity,
    TrackerItem,
    User,
    UserSettings,
)
from jaryan_common.outbox import job_closed, job_indexed
from jaryan_testkit import REPO, auth
from sqlalchemy import func, select

from app.background.reminders import send_due
from app.events import consumer, relay

ME = auth("usr_a")


def event(type_, data, ident="evt_1", **extra):
    return {"specversion": "1.0", "id": ident, "type": type_, "source": "resana/core", "data": data, **extra}


async def rows(session, model):
    return await session.scalar(select(func.count()).select_from(model))


def test_every_consumed_event_of_the_manifest_has_a_handler():
    manifest = yaml.safe_load((REPO / "deploy/resana/product.yaml").read_text())
    assert set(consumer.HANDLERS) == set(manifest["events"]["consumes"])


# relay ----------------------------------------------------------------------


class Broker:
    def __init__(self, fail_at=None):
        self.sent, self.fail_at = [], fail_at

    async def send_and_wait(self, topic, value, key):
        if len(self.sent) == self.fail_at:
            raise ConnectionError("broker is away")
        self.sent.append((topic, json.loads(value), key))


async def test_relay_publishes_in_order_and_stops_at_a_failure(sessions, session, add_job):
    job = await add_job()
    async with sessions() as db:
        job_indexed(db, job, source="test")
        await db.commit()
        job_closed(db, job, "expired", source="test")
        await db.commit()
    broken = Broker(fail_at=1)
    assert await relay.publish_pending(sessions, broken) == 1
    waiting = (await session.execute(select(OutboxEvent).where(OutboxEvent.published.is_(False)))).scalar_one()
    assert waiting.event_type == "jaryan.job.closed" and waiting.attempts == 1 and "away" in waiting.last_error
    broker = Broker()
    assert await relay.publish_pending(sessions, broker) == 1
    assert await relay.publish_pending(sessions, broker) == 0
    topic, sent, key = broker.sent[0]
    assert topic == "jaryan.job" and key == str(job.id).encode()
    assert sent["type"] == "jaryan.job.closed" and sent["specversion"] == "1.0"
    assert sent["data"] == {"job_id": str(job.id), "version": 1, "reason": "expired"}


class MessageSizeTooLargeError(Exception):
    """Kafka's own answer has this name."""


class Picky:
    """A broker that refuses single events, or everything."""

    def __init__(self, bad=None, away=False):
        self.sent, self.asked, self.bad, self.away = [], 0, bad or {}, away

    async def send_and_wait(self, topic, value, key):
        self.asked += 1
        name = f"{key.decode()}{json.loads(value)['data']['n']}"
        if self.away:
            raise ConnectionError("broker is away")
        if name in self.bad:
            raise self.bad[name]
        self.sent.append(name)


async def write(session, *names):
    """``a1`` is the first event about record ``a``."""
    for place, name in enumerate(names):
        session.add(
            OutboxEvent(
                event_type="jaryan.job.closed",
                aggregate_type="job",
                aggregate_id=name[0],
                payload={"id": f"evt_{name}", "data": {"n": int(name[1])}},
                created_at=utcnow() - timedelta(seconds=100 - place),
            )
        )
    await session.commit()


async def set_aside(sessions):
    async with sessions() as db:
        found = await db.execute(select(OutboxEvent.last_error).where(OutboxEvent.set_aside_at.is_not(None)))
        return found.scalars().all()


async def test_one_failed_record_cannot_occupy_every_batch(sessions, session):
    await write(session, "a1", "a2", "a3", "b1")
    broker = Picky(bad={"a1": ConnectionError()})
    assert await relay.publish_pending(sessions, broker, batch=2) == 1
    assert broker.sent == ["b1"]
    broker.bad.clear()
    assert await relay.publish_pending(sessions, broker) == 3
    assert broker.sent == ["b1", "a1", "a2", "a3"]


async def test_an_event_that_can_never_be_sent_is_set_aside_and_the_rest_goes_on(sessions, session):
    await write(session, "a1", "a2", "b1", "a3")
    broker = Picky({"a1": MessageSizeTooLargeError()})
    assert await relay.publish_pending(sessions, broker) == 3
    assert broker.sent == ["a2", "b1", "a3"]
    assert await set_aside(sessions) == ["MessageSizeTooLargeError"]
    assert await relay.publish_pending(sessions, broker) == 0 and broker.asked == 4  # not tried for ever


async def test_one_that_is_not_taken_holds_back_only_its_own_record(sessions, session):
    await write(session, "a1", "a2", "b1", "c1", "b2")
    broker = Picky({"a1": ConnectionError()})
    assert await relay.publish_pending(sessions, broker) == 3
    assert broker.sent == ["b1", "c1", "b2"]
    broker.bad.clear()
    assert await relay.publish_pending(sessions, broker) == 2
    assert broker.sent[3:] == ["a1", "a2"]


async def test_a_broker_that_is_away_loses_nothing(sessions, session):
    names = ["a1", "b1", "c1", "d1", "e1", "f1"]
    await write(session, *names)
    broker = Picky(away=True)
    assert await relay.publish_pending(sessions, broker) == 0
    assert broker.asked == 3  # it does not wait for a dead broker once per event
    assert await set_aside(sessions) == []
    broker.away = False
    assert await relay.publish_pending(sessions, broker) == 6
    assert broker.sent == names


# refused by Core --------------------------------------------------------------


def to_delete(person, dsr_id):
    data = {"dsr_id": dsr_id, "kind": "delete", "subject": {"user_id": person}}
    return event("core.dsr.requested", data, f"evt_{dsr_id}")


@pytest.mark.parametrize("status", [403, 404, 422])
async def test_an_answer_core_refuses_stays_open_and_others_go_on(session, sessions, core, status, caplog):
    session.add_all([User(core_user_id="usr_a"), User(core_user_id="usr_b")])
    await session.commit()
    core.refused["/dsr/one"] = status
    await consumer.take(sessions, get_core_client(), to_delete("usr_a", "one"))  # returns, so the offset moves on
    assert await consumer.take(sessions, get_core_client(), to_delete("usr_b", "two"))
    assert await rows(session, User) == 0  # both are erased; only the answer for one is owed
    assert len(core.sent("/dsr/two/result")) == 1
    caplog.clear()
    await consumer.answer_waiting(sessions, get_core_client())
    assert "ALARM" in caplog.text  # in every round
    core.refused.clear()
    await consumer.answer_waiting(sessions, get_core_client())
    await consumer.answer_waiting(sessions, get_core_client())
    assert core.sent("/dsr/one/result")[-1]["summary"]["deleted"]["account"] == 1
    assert (await session.execute(select(ProcessedEvent.pending_answer))).scalars().all() == [None, None]


async def test_a_deletion_that_core_refuses_half_way_is_done_later(session, sessions, core, caplog):
    person = User(core_user_id="usr_a")
    session.add(person)
    await session.flush()
    card = TrackerItem(user_id=person.id, title="x", stage="saved", origin="user", version=1)
    session.add(card)
    await session.flush()
    file = {"core_file_id": "fil_1", "name": "a.pdf", "content_type": "application/pdf", "size": 1}
    session.add(CardFile(user_id=person.id, tracker_item_id=card.id, **file))
    await session.commit()
    core.files.add("fil_1")
    core.refused["/files/"] = 403
    gone = event("core.user.deleted", {"user_id": "usr_a"}, "evt_gone")
    assert not await consumer.take(sessions, get_core_client(), gone)
    assert await rows(session, User) == 1 and "ALARM" in caplog.text
    core.refused.clear()
    await consumer.answer_waiting(sessions, get_core_client())
    assert await rows(session, User) == 0 and core.files == set()


async def test_while_core_is_away_a_deletion_is_not_lost(session, sessions, core):
    session.add(User(core_user_id="usr_a"))
    await session.commit()
    core.down = True
    await consumer.take(sessions, get_core_client(), to_delete("usr_a", "one"))
    core.down = False
    await consumer.answer_waiting(sessions, get_core_client())
    assert len(core.sent("/dsr/one/result")) == 1


async def test_a_malformed_event_is_passed_over_with_a_record_but_a_deletion_stays_open(session, sessions, core):
    assert not await consumer.take(sessions, get_core_client(), event("vaght.booking.created", {}, "evt_x"))
    unknown = event("core.dsr.requested", {"dsr_id": "d", "kind": "forget"}, "evt_y")
    assert not await consumer.take(sessions, get_core_client(), unknown)
    kept = {row.event_id: row for row in (await session.execute(select(ProcessedEvent))).scalars()}
    assert kept["evt_x"].pending_answer is None and "booking_id" in kept["evt_x"].last_error
    assert kept["evt_y"].pending_answer["event"]["data"]["kind"] == "forget"


async def test_the_numbers_behind_the_alerts_come_from_the_worker_and_not_from_the_public_api(
    api, session, sessions, core
):
    from app.worker import app as worker

    async def numbers():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=worker), base_url="http://worker") as http:
            answer = await http.get("/metrics")
        assert answer.status_code == 200 and answer.headers["content-type"].startswith("text/plain")
        lines = [line for line in answer.text.splitlines() if not line.startswith("#")]
        return [int(line.rsplit(" ", 1)[1]) for line in lines]  # data requests, entries, oldest

    assert (await api.get("/metrics")).status_code == 404
    assert await numbers() == [0, 0, 0]
    await write(session, "a1")
    [requests, entries, oldest] = await numbers()
    assert (requests, entries) == (0, 0) and 99 <= oldest < 130
    await relay.publish_pending(sessions, Picky({"a1": MessageSizeTooLargeError()}))
    await consumer.take(sessions, get_core_client(), event("vaght.booking.created", {}, "evt_x"))
    assert await numbers() == [0, 2, 0]
    core.refused["/dsr/"] = 404
    await consumer.take(sessions, get_core_client(), to_delete("usr_a", "one"))
    assert await numbers() == [1, 2, 0]


# privacy ----------------------------------------------------------------------


async def everything_of(api, add_job, session, person="usr_a"):
    """One row of every kind for ``person``."""
    job = await add_job()
    me = auth(person)
    assert (await api.post("/v1/me/saved", json={"job_id": str(job.id)}, headers=me)).status_code == 201
    assert (await api.post("/v1/alerts", json={"query": "python"}, headers=me)).status_code == 201
    card = await api.post("/v1/me/tracker", json={"job_id": str(job.id), "notes": "private note"}, headers=me)
    body = {"scheduled_at": "2099-01-01T00:00:00Z", "tracker_item_id": card.json()["id"]}
    assert (await api.post("/v1/me/reminders", json=body, headers=me)).status_code == 201
    assert (await api.post(f"/v1/jobs/{job.id}/reports", json={"reason": "scam"}, headers=me)).status_code == 201
    assert (await api.put("/v1/me/integrations/core_applications", headers=me)).status_code == 200
    source = Source(
        slug=f"src-{person}", name="S", kind="rss", access_mode="rss", url="https://s.example.test", claimed_by=person
    )
    session.add(source)
    await session.flush()
    session.add(SourceClaim(source_id=source.id, core_user_id=person, method="dns_txt", code="x", expires_at=utcnow()))
    await session.commit()
    return job


@pytest.mark.parametrize("identifier", [True, 123])
async def test_incomplete_request_id_does_no_work(session, sessions, core, identifier):
    session.add(User(core_user_id="usr_a"))
    await session.commit()
    with pytest.raises(CoreError, match="dsr_id"):
        await consumer.handle(sessions, get_core_client(), to_delete("usr_a", identifier))
    assert await rows(session, User) == 1
    assert await rows(session, ProcessedEvent) == 0


async def test_dsr_explicitly_addressed_to_no_products(session, sessions, core):
    session.add(User(core_user_id="usr_a"))
    await session.commit()
    request = to_delete("usr_a", "dsr_1")
    request["data"]["products"] = []
    await consumer.handle(sessions, get_core_client(), request)
    assert await rows(session, User) == 1
    assert not core.sent("/dsr/dsr_1/result")


async def test_incomplete_erasure_subject_keeps_person_and_allows_correction(session, sessions, core):
    session.add(User(core_user_id="usr_a"))
    await session.commit()
    client = get_core_client()
    for bad in (None, False, 123, "", "  "):
        malformed = event("core.user.deleted", {"user_id": bad})
        with pytest.raises((consumer.Invalid, CoreError), match="user_id"):
            await consumer.handle(sessions, client, malformed)
        request = to_delete(bad, "dsr_1")
        with pytest.raises((consumer.Invalid, CoreError), match="user_id"):
            await consumer.handle(sessions, client, request)
    for bad_subject in ({"emails": "invalid"}, {"phones": [True]}, {"emails": [12]}, {"phones": [None]}):
        request = to_delete("usr_a", "dsr_1")
        request["data"]["subject"].update(bad_subject)
        with pytest.raises(consumer.Invalid, match="emails|phones"):
            await consumer.handle(sessions, client, request)
    assert await rows(session, User) == 1
    assert await rows(session, ProcessedEvent) == 0
    assert not core.sent("/dsr/dsr_1/result")
    malformed["data"]["user_id"] = "usr_a"
    assert await consumer.handle(sessions, client, malformed)
    assert await rows(session, User) == 0


async def test_dsr_delete_erases_one_person_and_answers_core_once(api, add_job, session, sessions, core):
    await everything_of(api, add_job, session, "usr_a")
    await everything_of(api, add_job, session, "usr_b")
    before = {m: await rows(session, m) for m in (User, SavedJob, Alert, TrackerItem, JobReport, SourceClaim)}
    assert set(before.values()) == {2}
    asked = event(
        "core.dsr.requested",
        {"dsr_id": "dsr_1", "kind": "delete", "subject": {"user_id": "usr_a", "emails": [], "phones": []}},
    )
    assert await consumer.handle(sessions, get_core_client(), asked) is True
    assert await consumer.handle(sessions, get_core_client(), asked) is False
    for model in (User, UserSettings, SavedJob, Alert, TrackerItem, TrackerActivity, Reminder, JobReport, SourceClaim):
        assert await rows(session, model) == 1, model.__name__
    assert (await session.execute(select(User.core_user_id))).scalar_one() == "usr_b"
    assert (await session.execute(select(Source.claimed_by).order_by(Source.slug))).scalars().all() == [None, "usr_b"]
    answers = core.sent("/dsr/dsr_1/result")
    assert len(answers) == 1 and answers[0]["status"] == "completed"
    assert answers[0]["summary"]["deleted"]["saved_jobs"] == 1
    assert answers[0]["summary"]["deleted"]["account"] == 1


async def test_dsr_answer_is_kept_until_core_takes_it(api, add_job, session, sessions, core):
    await everything_of(api, add_job, session)
    core.down = True
    asked = event("core.dsr.requested", {"dsr_id": "dsr_2", "kind": "delete", "subject": {"user_id": "usr_a"}})
    with pytest.raises(CoreError):
        await consumer.handle(sessions, get_core_client(), asked)
    assert await rows(session, User) == 0  # erased all the same
    core.down = False
    await consumer.answer_waiting(sessions, get_core_client())
    assert core.sent("/dsr/dsr_2/result")[0]["summary"]["deleted"]["alerts"] == 1
    assert (await session.execute(select(ProcessedEvent.pending_answer))).scalar_one() is None


async def test_dsr_access_answers_with_the_data(api, add_job, session, sessions, core):
    await everything_of(api, add_job, session)
    asked = event("core.dsr.requested", {"dsr_id": "dsr_3", "kind": "access", "subject": {"user_id": "usr_a"}})
    assert await consumer.handle(sessions, get_core_client(), asked)
    summary = core.sent("/dsr/dsr_3/result")[0]["summary"]
    assert summary["exported"]["tracker_items"] == 1
    assert summary["data"]["tracker_items"][0]["notes"] == "private note"
    assert not core.sent("/files/direct")  # Jaryan's client may not store files in Core
    # somebody Jaryan has never seen gets a true, empty answer
    asked = event("core.dsr.requested", {"dsr_id": "dsr_4", "kind": "access", "subject": {"user_id": "usr_z"}}, "evt_2")
    await consumer.handle(sessions, get_core_client(), asked)
    assert not any(core.sent("/dsr/dsr_4/result")[0]["summary"]["exported"].values())


async def test_an_export_that_waits_for_core_holds_no_copy_of_the_data(api, add_job, session, sessions, core):
    await everything_of(api, add_job, session)
    core.down = True
    asked = event("core.dsr.requested", {"dsr_id": "dsr_6", "kind": "access", "subject": {"user_id": "usr_a"}})
    with pytest.raises(CoreError):
        await consumer.handle(sessions, get_core_client(), asked)
    waiting = (await session.execute(select(ProcessedEvent.pending_answer))).scalar_one()
    assert "private note" not in str(waiting)
    core.down = False
    await consumer.answer_waiting(sessions, get_core_client())
    assert core.sent("/dsr/dsr_6/result")[0]["summary"]["data"]["tracker_items"][0]["notes"] == "private note"


async def test_dsr_finds_old_rows_by_email(session, sessions, core):
    session.add(User(email="old@example.test"))
    await session.commit()
    subject = {"user_id": "usr_q", "emails": ["Old@example.test"], "phones": []}
    asked = event("core.dsr.requested", {"dsr_id": "dsr_5", "kind": "delete", "subject": subject})
    await consumer.handle(sessions, get_core_client(), asked)
    assert await rows(session, User) == 0


async def test_a_deleted_core_user_is_erased(api, add_job, session, sessions, core):
    await everything_of(api, add_job, session)
    assert await consumer.handle(sessions, get_core_client(), event("core.user.deleted", {"user_id": "usr_a"}))
    assert await rows(session, User) == 0 and await rows(session, TrackerItem) == 0


async def test_a_person_exports_and_erases_themselves(api, add_job, session):
    await everything_of(api, add_job, session)
    exported = (await api.get("/v1/me/export.json", headers=ME)).json()
    assert exported["tracker_items"][0]["notes"] == "private note"
    assert (await api.delete("/v1/me", headers=ME)).status_code == 204
    assert await rows(session, User) == 0


# plan, consent and applications ----------------------------------------------------------


async def test_a_plan_change_is_read_from_core_at_once(api, sessions, core):
    core.users["usr_a"] = {"id": "usr_a", "orgs": [{"id": "org_1"}]}
    core.plans["org_1"] = {"limits": {"alerts_instant": 3}}
    assert (await api.get("/v1/me/entitlements", headers=ME)).json()["alerts_instant"]["limit"] == 3
    core.plans["org_1"] = {"limits": {"alerts_instant": 9}}
    assert (await api.get("/v1/me/entitlements", headers=ME)).json()["alerts_instant"]["limit"] == 3
    await consumer.handle(
        sessions, get_core_client(), event("core.entitlement.changed", {"org_id": "org_1", "product": "jaryan"})
    )
    assert (await api.get("/v1/me/entitlements", headers=ME)).json()["alerts_instant"]["limit"] == 9


async def test_applications_reach_only_people_who_asked(api, add_job, session, sessions, core):
    job = await add_job("Data Engineer")
    core.applications["mapp_1"] = {
        "id": "mapp_1",
        "user_id": "usr_a",
        "external_job_id": str(job.id),
        "grant_id": "grt_1",
        "status": "submitted",
    }
    created = {"application_id": "mapp_1", "job_id": "job_9", "external_job_id": str(job.id), "product": "jaryan"}
    client = get_core_client()
    await api.get("/v1/me/saved", headers=ME)
    await consumer.handle(sessions, client, event("core.application.created", created, "evt_1"))
    assert await rows(session, TrackerItem) == 0
    await api.put("/v1/me/integrations/core_applications", headers=ME)
    await consumer.handle(sessions, client, event("core.application.created", created, "evt_2"))
    card = (await api.get("/v1/me/tracker", headers=ME)).json()["items"][0]
    assert (card["title"], card["stage"], card["origin"]) == ("Data Engineer", "applied", "core_application")

    def moved(status, ident):
        return event("core.application.status_changed", {"application_id": "mapp_1", "status": status}, ident)

    await consumer.handle(sessions, client, moved("interview", "evt_3"))
    await consumer.handle(sessions, client, moved("viewed", "evt_4"))  # late, and must not move the card back
    path = f"/v1/me/tracker/{card['id']}"
    assert (await api.get(path, headers=ME)).json()["stage"] == "interview"
    # the person's own choice wins over later events
    await api.patch(path, json={"stage": "withdrawn"}, headers=ME)
    await consumer.handle(sessions, client, moved("offer", "evt_5"))
    assert (await api.get(path, headers=ME)).json()["stage"] == "withdrawn"
    await consumer.handle(sessions, client, event("core.consent.revoked", {"grant_id": "grt_1"}, "evt_6"))
    row = (await session.execute(select(TrackerItem))).scalar_one()
    assert row.grant_id is None and row.core_application_id is None


async def test_an_application_core_does_not_show_changes_nothing(session, sessions, core):
    unknown = event("core.application.created", {"application_id": "mapp_x", "job_id": "j", "product": "kadr"})
    assert await consumer.handle(sessions, get_core_client(), unknown)
    assert await rows(session, TrackerItem) == 0


async def test_core_away_leaves_the_event_for_later(session, sessions, core):
    core.down = True
    asked = event("core.application.created", {"application_id": "mapp_1", "job_id": "j", "product": "jaryan"})
    with pytest.raises(CoreError):
        await consumer.handle(sessions, get_core_client(), asked)
    assert await rows(session, ProcessedEvent) == 0


async def test_jooya_application(api, add_job, session, sessions, core):
    job = await add_job("Designer")
    await api.put("/v1/me/integrations/jooya_applications", headers=ME)

    def sent(ident, ref, core_id=None):
        data = {
            "application_id": f"a{ident}",
            "user_id": "usr_a",
            "job_ref": {"source": "url", "id": ref},
            "employer_key": "emp_1",
            "channel": "assisted",
            "mode": "assisted",
            "approval_id": None,
            "core_application_id": core_id,
            "submitted_at": "2026-12-20T08:00:00Z",
        }
        return event("jooya.application.submitted", data, f"evt_{ident}")

    await consumer.handle(sessions, get_core_client(), sent(1, str(job.id), "mapp_7"))
    card = (await session.execute(select(TrackerItem))).scalar_one()
    assert (card.title, card.stage, card.origin) == ("Designer", "applied", "jooya")
    assert card.core_application_id == "mapp_7"
    # a job Jaryan does not have is noted, without a card that says nothing
    await consumer.handle(sessions, get_core_client(), sent(2, "an-opportunity-of-jooya"))
    assert await rows(session, TrackerItem) == 1
    (fact,) = (await api.get("/v1/me/outside", headers=ME)).json()["items"]
    assert (fact["product"], fact["ref_id"], fact["state"]) == ("jooya", "a2", "sent")


# reminders -------------------------------------------------------------------


async def due(session, **fields):
    user = User(core_user_id="usr_a")
    session.add(user)
    await session.flush()
    values = {"title": "Interview", "message": "Soon", "scheduled_at": utcnow() - timedelta(minutes=1), **fields}
    reminder = Reminder(user_id=user.id, **values)
    session.add(reminder)
    await session.commit()
    return reminder


async def test_due_reminders_are_sent_once_through_core(session, sessions, core):
    reminder = await due(session)
    session.add(Reminder(user_id=reminder.user_id, title="Later", scheduled_at=utcnow() + timedelta(hours=5)))
    await session.commit()
    assert await send_due(sessions, get_core_client()) == 1
    assert await send_due(sessions, get_core_client()) == 0
    sent = core.sent("/notifications")
    assert len(sent) == 1 and sent[0]["user_ids"] == ["usr_a"] and sent[0]["title"]["fa"] == "Interview"


async def test_a_reminder_core_dropped_is_not_called_sent(session, sessions, core):
    core.accepts = False
    reminder = await due(session)
    for _ in range(5):
        assert await send_due(sessions, get_core_client()) == 0
    await session.refresh(reminder)
    assert reminder.sent_at is None and reminder.failed_at and reminder.last_error
    assert await send_due(sessions, get_core_client()) == 0


async def test_an_outage_of_core_is_waited_out(session, sessions, core, monkeypatch):
    monkeypatch.setattr("anyio.sleep", _no_wait)
    core.down = True
    reminder = await due(session)
    for _ in range(6):
        await send_due(sessions, get_core_client())
    await session.refresh(reminder)
    assert reminder.failed_at is None
    core.down = False
    assert await send_due(sessions, get_core_client()) == 1


async def test_reminder_by_email_goes_to_the_address_core_has(session, sessions, core):
    core.users["usr_a"] = {"id": "usr_a", "email": "a@example.test"}
    await due(session, channel="email")
    assert await send_due(sessions, get_core_client()) == 1
    assert core.sent("/messages")[0]["to"] == "a@example.test"


async def _no_wait(_seconds):
    return None
