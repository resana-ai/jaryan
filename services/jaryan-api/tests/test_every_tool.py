"""Every tool of the manifest once with real values, a repeated call, a slow one, and lists longer than one answer."""

import asyncio
import uuid
from datetime import timedelta
from itertools import count

import pytest
from jaryan_common.clock import utcnow
from jaryan_common.models import (
    Alert,
    CardFile,
    OutsideFact,
    Reminder,
    SavedJob,
    ToolCall,
    TrackerActivity,
    TrackerItem,
)
from jaryan_testkit import auth
from sqlalchemy import func, select
from test_mcp import AGENT, mcp  # noqa: F401

from app.mcp import CLASSES, once
from app.services import outside, people

WHEN = "2030-01-05T10:00:00"


def keyed(key, sub="usr_a"):
    return auth(sub, agent="agt_1") | {"Idempotency-Key": key}


async def test_every_tool_reaches_its_route_and_one_key_acts_once(mcp, add_job, core, session):  # noqa: F811
    used, keys = set(), count()
    outside._known = (0.0, [])
    core.products = [{"id": "separ", "public_url": "https://separ.example.test"}]
    core.job_search = {"total": 0, "items": [], "sources": []}

    async def do(tool, **given):
        used.add(tool)
        headers = keyed(f"key-{next(keys)}")
        if tool == "search_records":
            headers = auth("usr_a", agent="resana-core", azp="resana-copilot")
        failed, answer = await mcp(tool, given, headers)
        assert not failed, f"{tool}: {answer}"
        if CLASSES[tool] != "read":
            assert await mcp(tool, given, headers) == (False, answer), f"{tool} acted twice"
        return answer

    first, second = str((await add_job()).id), str((await add_job("طراح")).id)
    assert (await do("search_jobs"))["shown"] == "1-2 of 2"
    assert (await do("get_job", job_id=first))["job_id"] == first
    await do("search_other_sites", q="python")

    await do("save_job", job_id=first)
    assert (await do("list_saved_jobs"))["shown"] == "1-1 of 1"
    await do("unsave_job", job_id=first)
    await do("dismiss_job", job_id=second)
    await do("restore_job", job_id=second)
    await do("report_job", job_id=second, reason="scam", anonymous=False)

    search = await do("keep_search", name="تهران", query="طراح")
    assert (await do("list_saved_searches"))["total"] == 1
    await do("forget_search", search_id=search["id"])

    await do("preview_alert", query="طراح")
    alert = await do("create_alert", query={"text": "طراح"}, frequency="daily")
    assert (await do("list_alerts"))["total"] == 1
    assert (await do("update_alert", alert_id=alert["alert_id"], active=False))["before"] == {"active": True}

    card = {"item_id": (await do("track_application", job_id=first, stage="applied"))["item_id"]}
    assert (await do("list_tracked_applications"))["shown"] == "1-1 of 1"
    assert (await do("search_records", q=(await do("get_job", job_id=first))["title"]))["total"] == 1
    await do("update_application", **card, tags=["تهران"], next_action_at="2020-01-05T10:00:00")
    assert (await do("get_application", **card))["tags"] == ["تهران"]
    assert (await do("get_application_history", **card))["total"] >= 1
    await do("list_application_files", **card)
    await do("count_applications")
    assert (await do("get_application_report"))["groups"]["by_source"] == 1
    steps = (await do("get_next_steps"))["items"]
    await do("hide_next_step", key=steps[0]["key"])
    await do("link_interview", **card, booking_id="bkg_1", starts_at=WHEN)
    assert (await do("list_linked_events"))["items"][0]["ref_id"] == "bkg_1"
    await do("track_application", **card, stage="offer")
    assert "separ.example.test" in (await do("compare_offer", **card))["url"]
    await do("archive_application", **card)
    await do("restore_application", **card)

    board = await do("get_board")
    lanes = [*board["lanes"], {"name": "تماس تلفنی", "stage": "interview", "tone": "info"}]
    await do("update_board", lanes=lanes, fields=[], version=board["version"])
    reminder = await do("create_reminder", title="پیگیری", scheduled_at=WHEN)
    assert (await do("list_reminders"))["total"] >= 1
    await do("update_reminder", reminder_id=reminder["id"], title="تماس")
    await do("delete_reminder", reminder_id=reminder["id"])
    await do("open_page", page="settings")

    outside._known = (0.0, [])
    assert used == set(CLASSES)
    assert await session.scalar(select(func.count()).select_from(TrackerItem)) == 1


async def test_saved_job_to_board_preserves_one_card_and_respects_current_permissions(
    mcp,  # noqa: F811
    add_job,
    session,
):
    job = await add_job()
    args = {"job_id": str(job.id)}
    saved = keyed("save")
    first = await mcp("save_job", args, saved)
    assert not first[0] and first[1]["already_saved"] is False
    assert await mcp("save_job", args, saved) == first
    reader = auth("usr_a", scope="jaryan.saved:read", agent="agt_1") | {"Idempotency-Key": "save"}
    failed, message = await mcp("save_job", args, reader)
    assert failed and "forbidden" in message
    assert await session.scalar(select(func.count()).select_from(TrackerItem)) == 0
    assert await session.scalar(select(func.count()).select_from(SavedJob)) == 1

    request = args | {"note": "Bring a short portfolio."}
    failed, card = await mcp("track_application", request, keyed("board"))
    assert not failed and card["created"] and card["stage"] == "saved"
    assert await mcp("track_application", request, keyed("board")) == (False, card)
    assert not (await mcp("unsave_job", args, keyed("unsave")))[0]
    assert (await mcp("list_saved_jobs", {}, reader))[1]["items"] == []
    assert (await mcp("list_tracked_applications", {}, keyed("list", "usr_b")))[1]["items"] == []
    [item] = (await session.scalars(select(TrackerItem))).all()
    assert str(item.id) == card["item_id"] and item.job_id == job.id
    assert item.notes == request["note"] and item.stage == "saved"


async def test_two_calls_with_one_key_at_the_same_time_make_one_record(mcp, session):  # noqa: F811
    given = {"title": "پیگیری", "scheduled_at": WHEN}
    answers = await asyncio.gather(*(mcp("create_reminder", given, keyed("k")) for _ in range(3)))
    assert answers[0] == answers[1] == answers[2] and not answers[0][0]
    assert await session.scalar(select(func.count()).select_from(Reminder)) == 1
    await mcp("create_reminder", given, keyed("k", "usr_b"))  # somebody else's key is another key
    await mcp("create_reminder", given | {"title": "دیگر"}, keyed("k"))  # and so is another input
    assert await session.scalar(select(func.count()).select_from(Reminder)) == 3


async def test_what_changed_nothing_can_be_tried_again_with_the_same_key(mcp, add_job, core, session):  # noqa: F811
    failed, text = await mcp("create_reminder", {"title": "x", "scheduled_at": "2001-01-01T10:00:00"}, keyed("bad"))
    assert failed and "invalid-time" in text
    asked = {"job_id": str((await add_job()).id), "reason": "scam", "anonymous": True}
    core.decision = "approval"
    assert (await mcp("report_job", asked, keyed("ask")))[1]["status"] == "pending_approval"
    core.decision = "allow"
    assert (await mcp("report_job", asked, keyed("ask")))[1]["status"] == "pending"
    assert await session.scalar(select(func.count()).select_from(ToolCall)) == 1


async def test_a_call_that_takes_too_long_ends_in_time_and_leaves_nothing(mcp, session, monkeypatch):  # noqa: F811
    real = people.local_user

    async def slow(db, principal, **given):
        user = await real(db, principal, **given)
        await asyncio.sleep(5)
        return user

    monkeypatch.setattr(once, "LONGEST", 0.5)
    monkeypatch.setattr(people, "local_user", slow)
    for headers in (AGENT, keyed("late")):
        given = {"title": "پیگیری", "scheduled_at": WHEN}
        failed, text = await mcp("create_reminder", given, headers)
        assert failed and "took too long" in text
    assert await session.scalar(select(func.count()).select_from(Reminder)) == 0
    monkeypatch.setattr(people, "local_user", real)
    monkeypatch.setattr(once, "LONGEST", 25.0)
    assert not (await mcp("create_reminder", given, keyed("late")))[0]


@pytest.fixture
async def many(session, add_job, core):
    """45 rows of everything a person can have many of."""
    user = await people.user_by_core_id(session, "usr_a")
    now = utcnow()
    jobs = [await add_job(f"Python Developer {n}") for n in range(45)]
    card = TrackerItem(user_id=user.id, title="کارت")
    session.add(card)
    await session.flush()
    for n, job in enumerate(jobs):
        at = now + timedelta(days=1, minutes=n)
        session.add_all(
            [
                SavedJob(user_id=user.id, job_id=job.id),
                Alert(user_id=user.id, name=f"a{n}", query="x", frequency="daily"),
                Reminder(user_id=user.id, title=f"r{n}", scheduled_at=at),
                TrackerActivity(user_id=user.id, tracker_item_id=card.id, activity_type="updated", new_value="user"),
                CardFile(
                    user_id=user.id, tracker_item_id=card.id, core_file_id=f"f{n}", name="x", content_type="y", size=1
                ),
                OutsideFact(user_id=user.id, product="jooya", ref_id=f"s{n}", state="sent", happened_at=now),
            ]
        )
        if n < 44:
            session.add(TrackerItem(user_id=user.id, title=f"c{n}", stage="applied", resume_version=f"v{n}"))
    await session.commit()
    job = {"title": "Python", "sources": [{"source": "ponisha", "url": "https://ponisha.example/1"}]}
    found = [job | {"url": f"https://ponisha.example/{uuid.uuid4()}"} for _ in range(45)]
    core.job_search = {"total": 90, "items": found, "sources": []}
    return {"item_id": str(card.id)}


PARTS = ["search_other_sites", "list_alerts", "list_reminders", "list_linked_events"]
PARTS += ["get_application_history", "list_application_files"]


@pytest.mark.parametrize("tool", PARTS)
async def test_a_long_list_says_what_it_shows_and_leads_to_the_rest(mcp, many, tool):  # noqa: F811
    given = many if tool in ("get_application_history", "list_application_files") else {}
    total = 90 if tool == "search_other_sites" else 45
    _, one = await mcp(tool, given)
    assert (len(one["items"]), one["shown"]) == (20, f"1-20 of {total}") and "part 2" in one["more"]
    _, last = await mcp(tool, given | {"part": 3})
    assert (len(last["items"]), last["shown"]) == (5, f"41-45 of {total}")
    assert ("narrow the search" in last["more"]) if tool == "search_other_sites" else "more" not in last
    _, beyond = await mcp(tool, given | {"part": 9})
    assert beyond["items"] == [] and beyond["shown"] == f"0 of {total}"


@pytest.mark.parametrize("tool", ["search_jobs", "list_saved_jobs", "list_tracked_applications"])
async def test_pages_with_a_cursor_say_how_many_there_are(mcp, many, tool):  # noqa: F811
    seen, cursor = [], None
    for shown in ("1-20 of 45", "21-40 of 45", "41-45 of 45"):
        _, page = await mcp(tool, {"limit": 20} | ({"cursor": cursor} if cursor else {}))
        assert page["shown"] == shown
        seen += [str(row.get("item_id") or row["job_id"]) for row in page["items"]]
        cursor = page["next_cursor"]
    assert cursor is None and len(set(seen)) == 45


async def test_the_report_says_how_many_rows_it_leaves_out(mcp, many):  # noqa: F811
    _, short = await mcp("get_application_report")
    assert (len(short["by_resume"]), short["groups"]["by_resume"]) == (12, 44)
    assert len((await mcp("get_application_report", {"rows": 100}))[1]["by_resume"]) == 44
