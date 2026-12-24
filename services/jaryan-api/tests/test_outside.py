"""Jaryan beside Vaght and Sohbat: their events, the person's own choice, history, links and the calendar file."""

import json
from datetime import datetime

import pytest
from jaryan_common.clock import to_utc
from jaryan_common.core_client import get_core_client
from jaryan_common.models import OutsideFact, TrackerItem
from jaryan_common.outbox import job_closed, job_indexed, job_updated
from jaryan_testkit import REPO, auth
from jsonschema import Draft202012Validator
from sqlalchemy import func, select

from app.events import consumer
from app.services import outside

ME = auth("usr_a")
CONSUMED = REPO / "contracts/events/consumed"


def schema(folder, type_):
    found = json.loads((folder / f"{type_}.json").read_text())
    found.pop("allOf")  # Core's envelope lives in Core
    return Draft202012Validator(found)


def event(type_, data, ident):
    made = {"specversion": "1.0", "id": ident, "type": type_, "time": "2099-01-01T08:00:00Z", "data": data}
    schema(CONSUMED, type_).validate(made)  # what the producer promises, not what this test imagines
    return made


def booked(ident="evt_1", booking="bkg_1", guest="usr_a"):
    data = {
        "booking_id": booking,
        "tenant_id": "org_h",
        "event_type_id": "evt_x",
        "host_ids": ["hst_1"],
        "location_kind": "meet",
        "source": "page",
        "guest_resana_user_id": guest,
    }
    return event("vaght.booking.created", data, ident)


async def handle(sessions, *events):
    for one in events:
        await consumer.handle(sessions, get_core_client(), one)


async def card_of(api, **fields):
    made = await api.post("/v1/me/tracker", json={"title": "طراح محصول", "company_name": "آوند", **fields}, headers=ME)
    assert made.status_code == 201
    return made.json()


async def link(api, card, booking="bkg_1", at="2099-03-01T10:00:00+03:30", **extra):
    body = {"booking_id": booking, "starts_at": at, **extra}
    return await api.put(f"/v1/me/tracker/{card['id']}/meeting", json=body, headers=ME)


async def test_a_meeting_is_kept_only_for_a_person_who_asked(api, sessions, session):
    await api.get("/v1/me/tracker", headers=ME)
    await handle(sessions, booked("evt_1"))
    assert await session.scalar(select(func.count()).select_from(OutsideFact)) == 0
    assert (await api.put("/v1/me/integrations/vaght_meetings", headers=ME)).status_code == 200
    await handle(sessions, booked("evt_2"), booked("evt_2"), booked("evt_3"), booked("evt_4", "bkg_9", None))
    items = (await api.get("/v1/me/outside", headers=ME)).json()["items"]
    assert [(i["product"], i["ref_id"], i["state"], i["starts_at"]) for i in items] == [
        ("vaght", "bkg_1", "booked", None)
    ]
    assert items[0]["happened_at"].startswith("2099-01-01T08:00")
    assert (await api.get("/v1/me/outside", headers=auth("usr_b"))).json()["items"] == []


async def test_a_linked_meeting_sets_the_interview_and_follows_the_booking(api, sessions, session):
    await api.put("/v1/me/integrations/vaght_meetings", headers=ME)
    card = await card_of(api, stage="applied")
    await handle(sessions, booked())
    linked = (await link(api, card, version=card["version"])).json()
    assert (linked["stage"], linked["interview_at"]) == ("interview", "2099-03-01T06:30:00Z")
    reminders = (await api.get("/v1/me/reminders", headers=ME)).json()["items"]
    assert len(reminders) == 2
    moved = {"booking_id": "bkg_2", "previous_booking_id": "bkg_1", "tenant_id": "org_h", "rescheduled_by": "host"}
    await handle(sessions, event("vaght.booking.rescheduled", moved, "evt_5"))
    now = (await api.get(f"/v1/me/tracker/{card['id']}", headers=ME)).json()
    assert now["interview_at"] is None and now["stage"] == "interview" and now["version"] > linked["version"]
    assert (await api.get("/v1/me/reminders", headers=ME)).json()["items"] == []
    fact = (await api.get("/v1/me/outside", headers=ME)).json()["items"][0]
    assert (fact["ref_id"], fact["state"], fact["tracker_item_id"]) == ("bkg_2", "moved", card["id"])
    assert (await link(api, card, "bkg_2", "2099-03-02T10:00:00+03:30")).status_code == 200
    # the person's own hour stays when the meeting is cancelled
    await api.patch(f"/v1/me/tracker/{card['id']}", json={"interview_at": "2099-03-03T10:00:00Z"}, headers=ME)
    cancelled = {"booking_id": "bkg_2", "tenant_id": "org_h", "cancelled_by": "host"}
    await handle(sessions, event("vaght.booking.cancelled", cancelled, "evt_6"))
    assert (await api.get(f"/v1/me/tracker/{card['id']}", headers=ME)).json()["interview_at"] == "2099-03-03T10:00:00Z"
    steps = (await api.get(f"/v1/me/tracker/{card['id']}/history", headers=ME)).json()
    kinds = [(s["kind"], s["actor"]) for s in steps]
    assert kinds[0] == ("meeting_cancelled", "vaght") and ("meeting_moved", "vaght") in kinds
    assert kinds[-1] == ("created", "manual")


async def test_only_the_owner_links_and_reads_and_an_old_version_is_refused(api):
    card = await card_of(api)
    other = auth("usr_b")
    body = {"booking_id": "bkg_1", "starts_at": "2099-03-01T10:00:00Z"}
    path = f"/v1/me/tracker/{card['id']}"
    assert (await api.put(f"{path}/meeting", json=body, headers=other)).status_code == 404
    assert (await api.get(f"{path}/history", headers=other)).status_code == 404
    assert (await link(api, card, version=card["version"] + 1)).status_code == 409
    assert (await link(api, card, "../x")).status_code == 422


async def test_a_practice_session_is_noted(api, sessions):
    await api.put("/v1/me/integrations/sohbat_practice", headers=ME)
    data = {
        "session_id": "ses_1",
        "user_id": "usr_a",
        "language": "fa",
        "mode": "text",
        "duration_sec": 612,
        "competency_ids": [],
    }
    await handle(sessions, event("sohbat.practice.completed", data, "evt_7"))
    item = (await api.get("/v1/me/outside", headers=ME)).json()["items"][0]
    assert (item["product"], item["state"], item["minutes"]) == ("sohbat", "practised", 10)


@pytest.mark.parametrize("type_", ["vaght.booking.created", "vaght.booking.cancelled", "sohbat.practice.completed"])
async def test_an_event_without_its_id_is_refused(sessions, type_):
    with pytest.raises(consumer.Invalid):
        await consumer.handle(sessions, get_core_client(), {"id": "evt_8", "type": type_, "data": {}})


async def test_erasure_takes_these_facts_too(api, sessions, session):
    await api.put("/v1/me/integrations/vaght_meetings", headers=ME)
    await handle(sessions, booked())
    assert len((await api.get("/v1/me/export.json", headers=ME)).json()["outside_facts"]) == 1
    assert (await api.delete("/v1/me", headers=ME)).status_code == 204
    assert await session.scalar(select(func.count()).select_from(OutsideFact)) == 0


async def test_links_come_from_core_and_none_is_shown_without_it(api, core, monkeypatch):
    monkeypatch.setattr(outside, "_known", (0.0, []))
    core.down = True
    monkeypatch.setattr("anyio.sleep", _no_wait)
    assert (await api.get("/v1/me/siblings", headers=ME)).json() == []
    core.down = False
    core.products = [
        {"id": "vaght", "public_url": "https://vaght.test/", "mcp": {"url": "https://api.vaght.test/mcp/"}},
        {"id": "vitrin", "public_url": "https://vitrin.test", "mcp": None},
        {"id": "separ", "public_url": None},
        {"id": "kadr", "public_url": "https://kadr.test"},
    ]
    assert (await api.get("/v1/me/siblings", headers=ME)).json() == [
        {"id": "vitrin", "url": "https://vitrin.test", "api_url": None},
        {"id": "vaght", "url": "https://vaght.test", "api_url": "https://api.vaght.test"},
    ]
    monkeypatch.setattr(outside, "_known", (0.0, []))


async def test_the_calendar_file(api):
    await card_of(api, interview_at="2099-03-01T10:00:00+03:30", next_action_at="2099-02-01T09:00:00Z")
    await card_of(api, title="Old; one, here", interview_at="2020-01-01T10:00:00Z")
    answer = await api.get("/v1/me/calendar.ics", headers=ME)
    assert answer.headers["content-type"].startswith("text/calendar")
    text = answer.text.replace("\r\n ", "")
    assert text.count("BEGIN:VEVENT") == 2
    assert "DTSTART:20990301T063000Z" in text and "SUMMARY:مصاحبه: طراح محصول (آوند)" in text
    assert all(len(line.encode()) <= 75 for line in answer.text.split("\r\n"))


async def test_published_events_match_their_schemas(add_job, session):
    job = await add_job()
    for row in (
        job_indexed(session, job, source="x"),
        job_updated(session, job, ["title"], source="x"),
        job_closed(session, job, "expired", source="x"),
    ):
        schema(REPO / "contracts/events", row.event_type).validate(row.payload)


async def test_a_deleted_card_leaves_the_meeting(api, sessions, session):
    await api.put("/v1/me/integrations/vaght_meetings", headers=ME)
    card = await card_of(api)
    await handle(sessions, booked())
    await link(api, card)
    await session.delete((await session.execute(select(TrackerItem))).scalar_one())
    await session.commit()
    assert (await api.get("/v1/me/outside", headers=ME)).json()["items"][0]["tracker_item_id"] is None


async def _no_wait(_seconds):
    return None


async def test_a_meeting_on_the_cards_of_two_people_leaves_both(api, sessions):
    cards = []
    for person in (ME, auth("usr_b")):
        await api.put("/v1/me/integrations/vaght_meetings", headers=person)
        made = await api.post("/v1/me/tracker", json={"title": "طراح محصول"}, headers=person)
        path = f"/v1/me/tracker/{made.json()['id']}"
        body = {"booking_id": "bkg_1", "starts_at": "2099-03-01T10:00:00+03:30"}
        assert (await api.put(f"{path}/meeting", json=body, headers=person)).status_code == 200
        cards.append((path, person))
    await outside_cancel(sessions, "bkg_1")
    for path, person in cards:
        assert (await api.get(path, headers=person)).json()["interview_at"] is None


async def outside_cancel(sessions, booking):
    async with sessions() as db:
        at = to_utc(datetime.fromisoformat("2099-01-02T08:00:00+00:00"))
        await outside.meeting_changed(db, ref_id=booking, new_ref=booking, state="cancelled", at=at)
        await db.commit()


def moved(ident, status, step=None, time="2099-01-01T08:00:00Z"):
    data = {"application_id": "mapp_1", "status": status, "product": "kadr", **({"step": step} if step else {})}
    return event("core.application.status_changed", data, ident) | {"time": time, "tenantid": "org_h"}


async def test_the_employers_steps_fill_the_card_and_a_date_of_the_person_stays(api, sessions, core, add_job):
    job = await add_job("طراح محصول")
    core.applications["mapp_1"] = {"user_id": "usr_a", "external_job_id": str(job.id), "status": "interview"}
    await api.put("/v1/me/integrations/core_applications", headers=ME)
    step = {"kind": "interview", "state": "scheduled", "starts_at": "2099-02-01T09:30:00+00:00"}
    await handle(sessions, moved("evt_1", "interview", step))
    card = (await api.get("/v1/me/tracker", headers=ME)).json()["items"][0]
    assert (card["stage"], card["interview_at"]) == ("interview", "2099-02-01T09:30:00Z")
    later = {"kind": "interview", "state": "rescheduled", "starts_at": "2099-02-02T09:30:00+00:00"}
    await handle(sessions, moved("evt_2", "interview", later, "2099-01-03T08:00:00Z"))
    await handle(sessions, moved("evt_3", "interview", step, "2099-01-02T08:00:00Z"))  # late and older
    path = f"/v1/me/tracker/{card['id']}"
    assert (await api.get(path, headers=ME)).json()["interview_at"] == "2099-02-02T09:30:00Z"
    mine = "2099-02-05T09:30:00Z"
    await api.patch(path, json={"interview_at": mine}, headers=ME)
    off = {"kind": "interview", "state": "cancelled"}
    await handle(sessions, moved("evt_4", "interview", off, "2099-01-04T08:00:00Z"))
    assert (await api.get(path, headers=ME)).json()["interview_at"] == mine
    offer = {"kind": "offer", "state": "sent", "respond_by": "2099-03-01T12:00:00+00:00"}
    await handle(sessions, moved("evt_5", "offer", offer, "2099-01-05T08:00:00Z"))
    facts = (await api.get("/v1/me/outside", headers=ME)).json()["items"]
    assert {(f["product"], f["state"]) for f in facts} == {("core", "interview_off"), ("core", "offer")}
    assert all(f["tracker_item_id"] == card["id"] for f in facts)
    assert (await api.get(path, headers=ME)).json()["next_action_at"] == "2099-03-01T12:00:00Z"


def resume(ident, data):
    made = {"specversion": "1.0", "id": ident, "source": "vitrin/vitrin-api", "type": "vitrin.resume.exported"}
    made |= {"time": "2099-01-01T08:00:00Z", "data": data}
    Draft202012Validator(json.loads((CONSUMED / "vitrin.resume.exported.json").read_text())).validate(made)
    return made


async def test_a_resume_made_in_vitrin_for_this_posting_is_kept_with_the_card(api, sessions, add_job):
    job = await add_job("طراح محصول")
    card = await card_of(api, job_id=str(job.id))
    data = {
        "resume_id": "5d0c1c5e-3f0a-4a53-8d5b-0d2f6a6b1f10",
        "owner_id": "usr_a",
        "version_id": "9a52f0f0-8f0c-4d47-9a52-6f2d8f0c1a11",
        "export_id": "exp_1",
        "format": "pdf",
        "language": "fa",
        "template_id": "ats_classic_v1",
        "tailored_for": {"source": "jaryan", "ref": str(job.id)},
        "round_trip": "passed",
    }
    await handle(sessions, resume("evt_1", data))
    assert (await api.get("/v1/me/outside", headers=ME)).json()["items"] == []  # not asked for
    await api.put("/v1/me/integrations/vitrin_resumes", headers=ME)
    await handle(sessions, resume("evt_2", data), resume("evt_3", data | {"owner_id": "usr_b"}))
    (fact,) = (await api.get("/v1/me/outside", headers=ME)).json()["items"]
    assert (fact["product"], fact["state"], fact["tracker_item_id"]) == ("vitrin", "resume_pdf", card["id"])
    assert fact["ref_id"] == f"{data['resume_id']}:{data['version_id']}"
