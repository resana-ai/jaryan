"""The board as a person arranges it: lanes, colours, fields, and what happens to cards when it changes."""

from jaryan_common.models import TrackerItem
from jaryan_testkit import auth
from sqlalchemy import select

from app.services import tracker

ME, OTHER = auth("usr_a"), auth("usr_b")
BOARD, CARDS = "/v1/me/pipeline", "/v1/me/tracker"


async def arrange(api, *, extra_lanes=(), drop=(), fields=None, headers=ME):
    board = (await api.get(BOARD, headers=headers)).json()
    lanes = [lane for lane in board["lanes"] if lane["key"] not in drop]
    at = 1 + next(n for n, lane in enumerate(lanes) if lane["stage"] == "interview")
    lanes[at:at] = extra_lanes
    body = {"lanes": lanes, "fields": board["fields"] if fields is None else fields, "version": board["version"]}
    return await api.put(BOARD, json=body, headers=headers)


def key_of(board, name):
    return next(row["key"] for row in board["lanes"] + board["fields"] if row["name"] == name)


async def card(api, **fields):
    made = await api.post(CARDS, json={"title": "طراح محصول", **fields}, headers=ME)
    assert made.status_code == 201, made.text
    return made.json()


async def test_everybody_starts_with_the_same_board_and_changes_only_their_own(api):
    first = (await api.get(BOARD, headers=ME)).json()
    assert [lane["stage"] for lane in first["lanes"]] == list(tracker.ORDER)
    assert (first["version"], first["fields"]) == (0, [])
    saved = await arrange(api, extra_lanes=[{"name": " آزمون فنی ", "tone": "info", "stage": "interview"}])
    assert saved.status_code == 200, saved.text
    assert [lane["name"] for lane in saved.json()["lanes"]].count("آزمون فنی") == 1
    assert (await api.get(BOARD, headers=ME)).json() == saved.json()
    assert len((await api.get(BOARD, headers=OTHER)).json()["lanes"]) == 6


async def test_a_card_moves_between_lanes_and_the_history_keeps_their_names(api):
    board = (await arrange(api, extra_lanes=[{"name": "آزمون فنی", "stage": "interview"}])).json()
    test = key_of(board, "آزمون فنی")
    made = await card(api)
    moved = (await api.patch(f"{CARDS}/{made['id']}", json={"lane": test}, headers=ME)).json()
    assert (moved["stage"], moved["lane"]) == ("interview", test)
    steps = (await api.get(f"{CARDS}/{made['id']}/history", headers=ME)).json()
    assert [(s["to_stage"], s["lane"]) for s in steps if s["kind"] == "stage_change"] == [("interview", "آزمون فنی")]
    offered = (await api.patch(f"{CARDS}/{made['id']}", json={"stage": "offer"}, headers=ME)).json()
    assert (offered["stage"], offered["lane"]) == ("offer", None)
    for wrong in ({"lane": "nowhere"}, {"lane": test, "stage": "offer"}):
        answer = await api.patch(f"{CARDS}/{made['id']}", json=wrong, headers=ME)
        assert (answer.status_code, answer.json()["type"].split("/")[-1]) == (422, "invalid-field")


async def test_an_event_finds_a_lane_whatever_they_are_called(api, session):
    await arrange(api, extra_lanes=[{"name": "آزمون فنی", "stage": "interview"}])
    made = await card(api)
    row = (await session.execute(select(TrackerItem))).scalar_one()
    assert await tracker.advance(session, row, "interview", actor="core_application")
    await session.commit()
    now = (await api.get(f"{CARDS}/{made['id']}", headers=ME)).json()
    assert (now["stage"], now["lane"]) == ("interview", None)


async def test_resaving_the_displayed_lane_does_not_block_the_next_application_update(api, session):
    made = await card(api)
    path = f"{CARDS}/{made['id']}"
    row = (await session.execute(select(TrackerItem).with_for_update())).scalar_one()
    assert await tracker.advance(session, row, "applied", actor="core_application")
    await session.commit()
    current = (await api.get(path, headers=ME)).json()
    assert current["lane"] is None
    board = (await api.get(BOARD, headers=ME)).json()
    shown = next(lane["key"] for lane in board["lanes"] if lane["stage"] == current["stage"])
    # A browser submits the displayed lane even when only the notes changed.
    body = {"lane": shown, "notes": "Bring portfolio", "version": current["version"]}
    edited = await api.patch(path, json=body, headers=ME)
    assert edited.status_code == 200
    await session.refresh(row, with_for_update=True)
    assert await tracker.advance(session, row, "interview", actor="core_application")
    await session.commit()
    reopened = (await api.get(path, headers=ME)).json()
    assert (reopened["stage"], reopened["notes"]) == ("interview", "Bring portfolio")
    history = (await api.get(f"{path}/history", headers=ME)).json()
    assert sorted(step["to_stage"] for step in history if step["kind"] == "stage_change") == ["applied", "interview"]


async def test_an_explicit_move_within_a_stage_remains_the_persons_decision(api, session):
    board = (await arrange(api, extra_lanes=[{"name": "Shortlist", "stage": "saved"}])).json()
    destination = key_of(board, "Shortlist")
    made = await card(api)
    path = f"{CARDS}/{made['id']}"
    first = next(lane["key"] for lane in board["lanes"] if lane["stage"] == "saved")
    for lane in (destination, first):
        moved = await api.patch(path, headers=ME, json={"lane": lane})
        assert moved.status_code == 200
        assert moved.json()["lane"] == lane
    row = (await session.execute(select(TrackerItem).with_for_update())).scalar_one()
    assert not await tracker.advance(session, row, "applied", actor="core_application")


async def test_a_removed_lane_leaves_its_cards_in_their_stage(api):
    board = (await arrange(api, extra_lanes=[{"name": "آزمون فنی", "stage": "interview"}])).json()
    test = key_of(board, "آزمون فنی")
    made = await card(api)
    await api.patch(f"{CARDS}/{made['id']}", json={"lane": test}, headers=ME)
    assert (await arrange(api, drop=[test])).status_code == 200
    now = (await api.get(f"{CARDS}/{made['id']}", headers=ME)).json()
    assert (now["stage"], now["lane"]) == ("interview", None)


async def test_a_board_that_does_not_work_is_refused(api):
    board = (await api.get(BOARD, headers=ME)).json()
    lanes = board["lanes"]
    renamed_stage = [{**lanes[0], "stage": "applied"}, *lanes[1:], {"name": "تازه", "stage": "saved"}]
    for wrong in (
        {"lanes": [*lanes[:5], {"name": "تازه", "stage": "saved"}]},  # nothing left for withdrawn
        {"lanes": [*lanes, {"stage": "saved"}]},  # no name
        {"lanes": [*lanes, {**lanes[0]}]},  # the same lane twice
        {"lanes": [*lanes, {"key": "mine", "name": "تازه", "stage": "saved"}]},  # a key it never gave
        {"lanes": renamed_stage},
        {"lanes": lanes, "fields": [{"name": "شهر", "kind": "choice"}]},  # no choices
        {"lanes": lanes, "fields": [{"name": "شهر", "kind": "text", "options": ["تهران"]}]},
    ):
        answer = await api.put(BOARD, json={"version": 0, **wrong}, headers=ME)
        assert (answer.status_code, answer.json()["type"].split("/")[-1]) == (422, "invalid-pipeline"), wrong
    assert (await api.get(BOARD, headers=ME)).json()["version"] == 0


async def test_two_windows_do_not_overwrite_each_other(api):
    assert (await arrange(api)).status_code == 200
    late = await api.put(
        BOARD, json={"lanes": (await api.get(BOARD, headers=ME)).json()["lanes"], "version": 0}, headers=ME
    )
    assert (late.status_code, late.json()["type"].split("/")[-1]) == (409, "version-conflict")


async def test_own_fields_hold_what_fits_and_go_with_their_field(api):
    wanted = [
        {"name": "حقوق پیشنهادی", "kind": "number"},
        {"name": "مهلت", "kind": "date"},
        {"name": "پرونده", "kind": "link"},
        {"name": "اولویت", "kind": "choice", "options": ["بالا", "پایین"]},
    ]
    board = (await arrange(api, fields=wanted)).json()
    pay, until, link, rank = (key_of(board, field["name"]) for field in wanted)
    good = {pay: "70000000", until: "2099-01-02", link: "https://files.example/a", rank: "بالا"}
    made = await card(api, extra={**good})
    assert made["extra"] == good
    for key, value in ((pay, "زیاد"), (pay, "NaN"), (until, "فردا"), (link, "javascript:alert(1)"), (rank, "متوسط")):
        answer = await api.patch(f"{CARDS}/{made['id']}", json={"extra": {key: value}}, headers=ME)
        assert (answer.status_code, answer.json()["type"].split("/")[-1]) == (422, "invalid-field"), value
    assert (await api.patch(f"{CARDS}/{made['id']}", json={"extra": {"other": "x"}}, headers=ME)).status_code == 422
    assert (await arrange(api, fields=[f for f in board["fields"] if f["key"] != pay])).status_code == 200
    left = (await api.get(f"{CARDS}/{made['id']}", headers=ME)).json()["extra"]
    assert left == {k: v for k, v in good.items() if k != pay}


async def test_the_board_is_in_the_export_and_can_go_back_to_the_usual_one(api):
    board = (await arrange(api, fields=[{"name": "اولویت"}])).json()
    made = await card(api, extra={board["fields"][0]["key"]: "بالا"})
    exported = (await api.get("/v1/me/export.json", headers=ME)).json()
    assert "اولویت" in str(exported) and "بالا" in str(exported)
    assert (await api.delete(BOARD, headers=ME)).status_code == 204
    assert (await api.get(BOARD, headers=ME)).json()["version"] == 0
    assert (await api.get(f"{CARDS}/{made['id']}", headers=ME)).json()["extra"] == {}


async def test_retired_choice_survives_resave_only_on_its_own_card_and_field(api):
    options = ["بالا", "میانه", "پایین"]
    fields = [
        {"name": "اولویت", "kind": "choice", "options": options},
        {"name": "علاقه", "kind": "choice", "options": options},
    ]
    original = (await arrange(api, fields=fields)).json()
    priority, interest = [field["key"] for field in original["fields"]]
    saved = await card(api, extra={priority: "میانه", interest: "بالا"})
    other = await card(api)
    path = f"{CARDS}/{saved['id']}"
    reduced = [{**field, "options": ["بالا", "پایین"]} for field in original["fields"]]
    assert (await arrange(api, fields=reduced)).status_code == 200
    changed = {priority: "میانه", interest: "پایین"}
    patch = {"notes": "Call on Monday", "extra": changed, "version": saved["version"]}
    resaved = await api.patch(path, json=patch, headers=ME)
    assert resaved.status_code == 200
    reopened = (await api.get(path, headers=ME)).json()
    assert reopened["notes"] == patch["notes"]
    assert reopened["extra"] == changed

    # The old value cannot migrate to a different field, a different card or a new card.
    rejected = await api.patch(path, json={"extra": {interest: "میانه"}}, headers=ME)
    assert rejected.status_code == 422
    assert (await api.patch(f"{CARDS}/{other['id']}", json={"extra": changed}, headers=ME)).status_code == 422
    assert (await api.post(CARDS, json={"title": "Writer", "extra": changed}, headers=ME)).status_code == 422
    assert (await api.get(path, headers=ME)).json()["extra"] == changed

    replaced = await api.patch(path, json={"extra": {priority: "بالا", interest: "پایین"}}, headers=ME)
    assert replaced.status_code == 200
    assert (await api.patch(path, json={"extra": changed}, headers=ME)).status_code == 422
    assert (await api.get(path, headers=ME)).json()["extra"][priority] == "بالا"


async def test_card_can_explicitly_clear_a_retired_choice(api):
    board = (await arrange(api, fields=[{"name": "Route", "kind": "choice", "options": ["A", "B"]}])).json()
    field = board["fields"][0]
    saved = await card(api, extra={field["key"]: "B"})
    path = f"{CARDS}/{saved['id']}"
    assert (await arrange(api, fields=[{**field, "options": ["A"]}])).status_code == 200
    assert (await api.get(path, headers=ME)).json()["extra"] == {field["key"]: "B"}
    assert (await api.patch(path, json={"extra": {}}, headers=ME)).status_code == 200
    assert (await api.get(path, headers=ME)).json()["extra"] == {}
    assert (await api.patch(path, json={"extra": {field["key"]: "B"}}, headers=ME)).status_code == 422
