"""What Jaryan tells Core about a person, "not for me", the calendar address, CSV files and Core's wider job search."""

import json
from datetime import timedelta

from jaryan_common.clock import utcnow
from jaryan_common.models import Alert, AlertDelivery, OutboxEvent, Reminder
from jaryan_testkit import REPO, auth
from jsonschema import Draft202012Validator
from sqlalchemy import func, select

from app.background.follow_ups import find_due

ME, OTHER = auth("usr_a"), auth("usr_b")


async def card_of(api, **fields):
    return (await api.post("/v1/me/tracker", json={"title": "طراح محصول", **fields}, headers=ME)).json()


async def told(session, type_):
    rows = await session.execute(select(OutboxEvent.payload).where(OutboxEvent.event_type == type_))
    events = list(rows.scalars())
    schema = json.loads((REPO / f"contracts/events/{type_}.json").read_text())["properties"]["data"]
    for event in events:
        Draft202012Validator(schema).validate(event["data"])
    return [event["data"] for event in events]


async def test_saving_and_an_interview_are_told_with_ids_only(api, add_job, session):
    job = await add_job()
    for _ in range(2):
        await api.post("/v1/me/saved", json={"job_id": str(job.id)}, headers=ME)
    assert await told(session, "jaryan.job.saved") == [{"user_id": "usr_a", "job_id": str(job.id)}]
    card = await card_of(api)
    path = f"/v1/me/tracker/{card['id']}"
    await api.patch(path, json={"notes": "x"}, headers=ME)
    await api.patch(path, json={"interview_at": "2099-01-01T10:00:00+03:30"}, headers=ME)
    await api.patch(path, json={"interview_at": None}, headers=ME)
    said = {"user_id": "usr_a", "card_id": card["id"]}
    states = await told(session, "jaryan.card.interview_changed")
    assert states == [said | {"state": "set"}, said | {"state": "removed"}]


async def test_a_due_step_and_a_silence_of_14_days_are_said_once(api, sessions, session):
    now = utcnow()
    soon = await card_of(api, next_action_at=(now + timedelta(hours=1)).isoformat() + "Z")
    old = (now - timedelta(days=15)).date().isoformat()
    silent = await card_of(api, title="حسابدار", stage="applied", applied_at=old)
    await card_of(api, title="تازه", stage="applied", applied_at=now.date().isoformat())
    await card_of(api, title="دارای برنامه", stage="applied", applied_at=old, next_action_at="2099-01-01T08:00:00Z")
    assert await find_due(sessions) == 1
    assert await find_due(sessions, now=now + timedelta(hours=2)) == 1
    assert await find_due(sessions, now=now + timedelta(hours=3)) == 0
    said = {(d["card_id"], d["reason"]) for d in await told(session, "jaryan.card.follow_up_due")}
    assert said == {(soon["id"], "planned"), (silent["id"], "no_answer")}
    kinds = set((await session.execute(select(Reminder.reminder_type))).scalars())
    assert kinds == {"follow_up_planned", "follow_up_no_answer"}


async def test_not_for_me_stops_the_news_and_saving_takes_it_back(api, add_job, session):
    job = await add_job()
    path = f"/v1/me/saved/dismissed/{job.id}"
    await api.post("/v1/me/saved", json={"job_id": str(job.id)}, headers=ME)
    alert = await api.post("/v1/alerts", json={"query": "x", "frequency": "daily", "channels": ["in_app"]}, headers=ME)
    made = (await session.execute(select(Alert.id, Alert.user_id))).one()
    assert alert.status_code == 201
    session.add(AlertDelivery(alert_id=made.id, user_id=made.user_id, job_id=job.id, channel="in_app"))
    await session.commit()
    assert (await api.put(path, json={"reason": "pay"}, headers=ME)).status_code == 204
    assert (await api.get("/v1/me/saved/dismissed", headers=ME)).json() == {"job_ids": [str(job.id)]}
    assert (await api.get("/v1/me/saved/dismissed", headers=OTHER)).json() == {"job_ids": []}
    assert (await api.get("/v1/me/saved", headers=ME)).json()["total"] == 0
    assert await session.scalar(select(func.count()).select_from(AlertDelivery)) == 0
    await api.post("/v1/me/saved", json={"job_id": str(job.id)}, headers=ME)
    assert (await api.get("/v1/me/saved/dismissed", headers=ME)).json() == {"job_ids": []}


async def test_a_calendar_address_is_secret_renewable_and_can_end(api):
    card = await card_of(api, interview_at="2099-01-01T10:00:00+03:30")
    assert (await api.get("/v1/me/calendar-feed", headers=ME)).json()["on"] is False
    first = (await api.post("/v1/me/calendar-feed", headers=ME)).json()["url"].rsplit("/", 1)[1]
    calendar = await api.get(f"/v1/calendar-feeds/{first}")
    assert calendar.headers["content-type"].startswith("text/calendar") and card["id"] in calendar.text
    state = (await api.get("/v1/me/calendar-feed", headers=ME)).json()
    assert state["on"] is True and state["url"] is None
    second = (await api.post("/v1/me/calendar-feed", headers=ME)).json()["url"].rsplit("/", 1)[1]
    assert (await api.get(f"/v1/calendar-feeds/{first}")).status_code == 404
    assert first not in (await api.get("/v1/me/export.json", headers=ME)).text
    await api.delete("/v1/me/calendar-feed", headers=ME)
    assert (await api.get(f"/v1/calendar-feeds/{second}")).status_code == 404


async def test_the_board_goes_out_and_comes_in_as_csv(api):
    await card_of(api, title="=HYPERLINK(1)", company_name="آوند", stage="applied", tags=["دورکار"])
    sheet = await api.get("/v1/me/tracker.csv", headers=ME)
    assert "'=HYPERLINK(1),آوند" in sheet.text
    again = await api.post("/v1/me/tracker/import", files={"file": ("b.csv", sheet.content, "text/csv")}, headers=ME)
    assert again.json() == {"added": 0, "skipped": [{"row": 2, "reason": "already-there"}]}
    moved = await api.post("/v1/me/tracker/import", files={"file": ("b.csv", sheet.content, "text/csv")}, headers=OTHER)
    assert moved.json()["added"] == 1
    (card,) = (await api.get("/v1/me/tracker", headers=OTHER)).json()["items"]
    assert (card["title"], card["stage"], card["tags"], card["origin"]) == (
        "=HYPERLINK(1)",
        "applied",
        ["دورکار"],
        "csv_import",
    )


async def test_a_persian_sheet_is_read_and_bad_rows_are_named(api):
    sheet = (
        "عنوان شغل;شرکت;لینک;وضعیت;تاریخ درخواست\n"
        "حسابدار;لوح;https://jobs.example/1;مصاحبه;2026-12-01\n;بی‌عنوان;;;\n"
        "طراح;x;javascript:alert(1);;\nمدیر;x;;نامعلوم;\nنویسنده;x;;;دیروز\n"
    )
    done = await api.post("/v1/me/tracker/import", files={"file": ("b.csv", sheet.encode(), "text/csv")}, headers=ME)
    reasons = [(s["row"], s["reason"]) for s in done.json()["skipped"]]
    assert done.json()["added"] == 1
    assert reasons == [(3, "no-title"), (4, "bad-link"), (5, "bad-stage"), (6, "bad-date")]
    for bad in (b"\xff\xfe\x00", "ستون\nx".encode()):
        answer = await api.post("/v1/me/tracker/import", files={"file": ("b.csv", bad, "text/csv")}, headers=ME)
        assert answer.status_code == 422 and answer.json()["type"].endswith("csv-not-read")


async def test_the_wider_search_is_cores_with_its_filters_and_links(api, core):
    path = "/v1/wider-jobs?q=python&place=تهران&remote=true&days=7&type=contract&sources=ponisha"
    assert (await api.get(path, headers=ME)).json()["ready"] is False  # a Core without this search
    item = {
        "title": "Python <b>dev</b>",
        "url": "https://ponisha.example/1",
        "pay": {"min": 1, "max": 2, "currency": "IRT", "period": None},
        "sources": [{"source": "ponisha", "id": "1", "url": "https://ponisha.example/1"}],
        "why": [],
    }
    bad = item | {"url": "javascript:alert(1)"}
    core.job_search = {
        "total": 2,
        "items": [item, bad],
        # as Core answers: names in both languages, and what keeps a source out
        "sources": [
            {"id": "ponisha", "name": {"en": "Ponisha", "fa": "پونیشا"}, "state": "ok", "count": 2}
            | {"fetched_at": "2026-12-25T08:00:00+00:00", "took_ms": 90},
            {"id": "jobinja", "name": {"en": "Jobinja", "fa": "جابینجا"}, "state": "not_connected", "count": 0}
            | {"fetched_at": None, "took_ms": None},
            {"id": "remoteok", "name": {"en": "Remote OK", "fa": "Remote OK"}, "state": "off", "count": 0},
        ],
    }
    found = (await api.get(path, headers=ME)).json()
    assert [(j["title"], j["sources"][0]["name"]) for j in found["items"]] == [("Python <b>dev</b>", "پونیشا")]
    assert [(s["name"], s["state"], s["fetched_at"]) for s in found["sources"]] == [
        ("پونیشا", "ok", "2026-12-25T08:00:00+00:00"),
        ("جابینجا", "not_connected", None),
    ]
    english = (await api.get(path, headers=ME | {"Accept-Language": "en"})).json()
    assert english["items"][0]["sources"][0]["name"] == "Ponisha"
    asked = core.job_search_asked
    assert (asked["q"], asked["place"], asked["remote"], asked["days"]) == ("python", "تهران", "true", "7")
    assert (asked["type"], asked["sources"]) == ("contract", "ponisha")


async def test_wider_search_uses_the_signed_in_person_for_personal_connectors(api, core):
    core.job_search = {"total": 0, "items": [], "sources": []}
    url = "/v1/wider-jobs?q=python"
    scope = "jaryan.jobs:read core.jobs:read"
    assert (await api.get(url, headers=auth(scope=scope))).status_code == 200
    assert core.using_search_identity
    assert (await api.get(url, headers=auth(scope=scope, agent="copilot"))).status_code == 200
    assert not core.using_search_identity
    assert (await api.get(url, headers=ME)).status_code == 200
    assert not core.using_search_identity
    core.refused["/job-search"] = 401
    assert (await api.get(url, headers=auth(scope=scope))).status_code == 401


async def test_the_wider_search_reads_skill_level_budget_and_projects_from_the_answer(api, core):
    def job(title, source, pay=None, **more):
        url = f"https://{source}.example/{abs(hash(title))}"
        return {"title": title, "url": url, "pay": pay, "sources": [{"source": source, "url": url}], **more}

    big = {"min": 20_000_000, "max": 30_000_000, "currency": "IRT", "period": None}
    core.job_search = {
        "total": 4,
        "items": [
            job("ساخت سایت با React", "ponisha", big, tags=["React"]),
            job("ساخت لوگو", "ponisha", big | {"min": 1_000_000, "max": 2_000_000}),
            job("Senior React Developer", "remotive", {"min": 1, "max": 9, "currency": "USD", "period": "hour"}),
            job("Senior Reactor Engineer", "remotive"),
        ],
        "sources": [],
    }

    async def titles(query):
        return [j["title"] for j in (await api.get(f"/v1/wider-jobs?{query}", headers=ME)).json()["items"]]

    assert await titles("skill=react") == ["ساخت سایت با React", "Senior React Developer"]
    assert await titles("skill=react&level=senior") == ["Senior React Developer"]
    assert await titles("projects=true") == ["ساخت سایت با React", "ساخت لوگو"]
    assert await titles("projects=true&pay_from=10000000") == ["ساخت سایت با React"]
    assert core.job_search_asked["limit"] == "200" and "live" not in core.job_search_asked
