"""Everything a person can do on the pages an agent can do too, or the reason is written down."""

import re
from types import SimpleNamespace

import pytest
import yaml
from jaryan_common.models import Alert, JobReport, ReviewItem, TrackerItem
from jaryan_testkit import REPO, auth
from mcp.server.mcpserver.exceptions import ToolError
from sqlalchemy import select
from test_mcp import AGENT, mcp  # noqa: F401

from app.mcp import CLASSES, SCOPES, actions
from app.mcp.actions import ACTIONS, BY_HAND, NO_TOOL

SOURCES = REPO / "specs/001-jaryan-mvp/contracts/sources-api.yaml"


def _bare(path):
    return re.sub(r"{\w+}", "{}", path)


def test_every_route_has_a_tool_or_a_reason():
    from app.main import create_app

    found = actions.routes_of(create_app())
    offered = {name for name, route in found.items() if route.include_in_schema and route.path.startswith("/v1")}
    for path, methods in yaml.safe_load(SOURCES.read_text())["paths"].items():
        if path.startswith("/v1"):
            offered |= {f"{m.upper()} {path}" for m in methods if m in ("get", "post", "put", "patch", "delete")}
    covered = {a.route for a in ACTIONS} | {r for routes in BY_HAND.values() for r in routes} | set(NO_TOOL)
    assert {_bare(r) for r in offered} == {_bare(r) for r in covered}
    assert not {a.route for a in ACTIONS} & set(NO_TOOL)


def test_the_table_for_people_is_the_registry():
    from app.mcp.tools import CLASSES as HAND

    assert (REPO / "docs/agent-actions.md").read_text() == actions.table(HAND)
    manifest = yaml.safe_load((REPO / "deploy/resana/product.yaml").read_text())
    assert manifest["tools"] == CLASSES
    open_to_agents = {s["name"] for s in manifest["scopes"] if s.get("agent")}
    assert set(SCOPES.values()) <= open_to_agents
    assert set(actions.PAGES) == set(actions.Page.__args__)


async def test_read_lists_a_few_rows_with_their_pages(mcp, session):  # noqa: F811
    for n in range(3):
        await mcp("create_alert", {"query": {"text": f"q{n}"}, "frequency": "daily"})
    failed, found = await mcp("list_alerts")
    assert not failed and (found["total"], found["shown"]) == (3, "1-3 of 3") and "more" not in found
    assert found["items"][0]["url"] == f"http://localhost:3310/alerts/{found['items'][0]['id']}"
    assert (await mcp("list_alerts", {}, auth("usr_b", agent="agt_1")))[1]["items"] == []


async def test_write_changes_and_says_how_to_undo(mcp, session):  # noqa: F811
    _, made = await mcp("create_alert", {"query": {"text": "طراح"}, "frequency": "daily"})
    failed, done = await mcp("update_alert", {"alert_id": made["alert_id"], "active": False})
    assert not failed and done["before"] == {"active": True} and done["undo"].startswith("update_alert")
    assert done["url"].endswith(f"/alerts/{made['alert_id']}")
    alert = (await session.execute(select(Alert))).scalar_one()
    assert (alert.active, alert.query, alert.frequency) == (False, "طراح", "daily")  # only what was asked


async def test_a_card_from_start_to_archive_and_back(mcp, session):  # noqa: F811
    _, card = await mcp("track_application", {"external_url": "https://example.test/1", "title": "طراح"})
    ident = {"item_id": card["item_id"]}
    failed, done = await mcp(
        "update_application",
        ident | {"interview_at": "2030-01-05T10:00:00+03:30", "contact_name": "نرگس", "tags": ["تهران"]},
    )
    assert not failed and done["interview_at"] == "2030-01-05T06:30:00Z" and "contact_name" not in done
    _, read = await mcp("get_application", ident)
    assert (read["contact_name"], read["tags"]) == ("نرگس", ["تهران"])
    _, done = await mcp("update_application", ident | {"clear": ["contact_name"]})
    assert done["before"] == {"contact_name": "نرگس"}
    failed, text = await mcp("update_application", ident | {"stage": "offer", "version": 1})
    assert failed and "version-conflict" in text and "Read it again" in text
    assert (await mcp("archive_application", ident))[1]["undo"] == "restore_application"
    assert (await mcp("list_tracked_applications"))[1]["items"] == []
    assert not (await mcp("restore_application", ident))[0]
    assert len((await mcp("list_tracked_applications"))[1]["items"]) == 1
    _, steps = await mcp("get_application_history", ident)
    assert [s["kind"] for s in steps["items"]][:2] == ["restored", "archived"]
    stored = (await session.execute(select(TrackerItem))).scalar_one()
    assert stored.contact_name is None and stored.title == "طراح"


async def test_reminders_and_searches_come_back_from_the_answer(mcp):  # noqa: F811
    _, made = await mcp("create_reminder", {"title": "پیگیری", "scheduled_at": "2030-01-05T10:00:00"})
    assert made["undo"] == "delete_reminder" and made["scheduled_at"] == "2030-01-05T06:30:00Z"
    _, gone = await mcp("delete_reminder", {"reminder_id": made["id"]})
    assert gone["before"]["title"] == "پیگیری" and (await mcp("list_reminders"))[1]["items"] == []
    _, kept = await mcp("keep_search", {"name": "تهران", "query": "طراح", "filters": {"location_city": ["تهران"]}})
    _, gone = await mcp("forget_search", {"search_id": kept["id"]})
    assert gone["before"]["filters"] == {"location_city": ["تهران"]}
    failed, text = await mcp("create_reminder", {"title": "x", "scheduled_at": "2001-01-01T10:00:00"})
    assert failed and "invalid-time" in text and "still to come" in text


async def test_the_board_grows_but_removing_is_for_the_person(mcp):  # noqa: F811
    _, board = await mcp("get_board")
    lanes = [*board["lanes"], {"name": "تماس تلفنی", "stage": "interview", "tone": "info"}]
    failed, done = await mcp("update_board", {"lanes": lanes, "fields": [], "version": board["version"]})
    assert not failed and len(done["lanes"]) == 7 and len(done["before"]["lanes"]) == 6
    failed, text = await mcp("update_board", {"lanes": board["lanes"], "fields": [], "version": done["version"]})
    assert failed and "needs-the-person" in text and "/tracker/board" in text


async def test_report_tool_requires_explicit_anonymity(mcp):  # noqa: F811
    listed = (await mcp.send("tools/list", {}))["result"]["tools"]
    schema = next(t["inputSchema"] for t in listed if t["name"] == "report_job")
    assert "anonymous" in schema["required"]
    assert schema["properties"]["anonymous"]["type"] == "boolean"


@pytest.mark.parametrize("options", [{}, *({"anonymous": value} for value in (None, 0, 1, "true", "false", "1"))])
async def test_report_privacy_is_not_inferred_or_coerced(mcp, add_job, session, core, options):  # noqa: F811
    job = await add_job()
    core.decision = "approval"
    failed, _ = await mcp("report_job", {"job_id": str(job.id), "reason": "scam", **options})
    assert failed
    assert not core.sent("/policies/check") and not core.sent("/approvals")
    assert await session.scalar(select(JobReport)) is None
    assert await session.scalar(select(ReviewItem)) is None


@pytest.mark.parametrize("anonymous", [True, False])
async def test_outward_waits_for_a_yes(mcp, add_job, session, core, anonymous):  # noqa: F811
    job = await add_job()
    asked = {"job_id": str(job.id), "reason": "scam", "description": "بیعانه می‌خواهد", "anonymous": anonymous}
    core.decision = "approval"
    failed, answer = await mcp("report_job", asked)
    assert not failed and answer == {"status": "pending_approval", "approval_id": "apr_1"}
    assert core.sent("/approvals")[0]["payload"] == asked
    assert (await session.execute(select(JobReport))).first() is None
    core.decision = "allow"  # the person said yes: Core lets the same call through once
    assert (await mcp("report_job", asked))[1]["status"] == "pending"
    report = (await session.execute(select(JobReport))).scalar_one()
    assert report.reason == "scam" and report.is_anonymous is anonymous
    assert (await session.execute(select(ReviewItem))).scalar_one().status == "pending"


@pytest.mark.parametrize("tool", sorted(SCOPES))
async def test_no_tool_works_without_its_permission(mcp, tool):  # noqa: F811
    others = " ".join(sorted(set(SCOPES.values()) - {SCOPES[tool]}))
    from app.mcp import build_mcp

    server, _ = build_mcp()
    needed = next(t for t in await server.list_tools() if t.name == tool).input_schema
    sample = {
        "lanes": [], "version": 1, "filters": {}, "query": {"text": "x"}, "frequency": "daily", "page": "settings",
        "scheduled_at": "2030-01-05T10:00:00", "starts_at": "2030-01-05T10:00:00", "reason": "scam",
        "booking_id": "bkg_1", "q": "python", "anonymous": True,
    }  # fmt: skip
    lanes = [{"name": "a", "stage": "saved"}] * 6
    given = {name: sample.get(name, "x") for name in needed.get("required", [])}
    given |= {"lanes": lanes} if "lanes" in given else {}
    failed, text = await mcp(tool, given, auth("usr_a", agent="agt_1", scope=others))
    assert failed and "forbidden" in text, text


async def test_what_only_the_person_may_do_is_a_link(mcp):  # noqa: F811
    _, made = await mcp("create_alert", {"query": {"text": "طراح"}, "frequency": "daily"})
    failed, page = await mcp("open_page", {"page": "delete_alert", "id": made["alert_id"]})
    assert not failed and page["url"] == f"http://localhost:3310/alerts/{made['alert_id']}"
    assert (await mcp("open_page", {"page": "delete_my_data"}))[1]["url"].endswith("/account")
    assert len((await mcp("list_alerts"))[1]["items"]) == 1  # nothing happened yet
    assert (await mcp("open_page", {"page": "delete_alert", "id": "../../x"}))[0]


async def test_an_offer_opens_in_separ(mcp, core):  # noqa: F811
    from app.services import outside

    outside._known = (0.0, [])
    core.products = [{"id": "separ", "public_url": "https://separ.example.test"}]
    _, card = await mcp("track_application", {"external_url": "https://example.test/2", "title": "طراح"})
    failed, text = await mcp("compare_offer", {"item_id": card["item_id"]})
    assert failed and "offer stage" in text
    await mcp("track_application", {"item_id": card["item_id"], "stage": "offer"})
    _, done = await mcp("compare_offer", {"item_id": card["item_id"]})
    assert done["url"].startswith("https://separ.example.test/offers?from=jaryan&handover=")
    outside._known = (0.0, [])


OUTSIDE = ["", ".", "..", "../", "..%2f", "%2e%2e%2f", "a/b", "a\\b", "a?b", "a#b", "a b", "x/../../me", "x\n"]


async def test_no_id_leads_a_tool_to_another_address(mcp, monkeypatch):  # noqa: F811
    """The value is refused by name, before anybody is asked to agree and before any route is called."""
    reached = []

    async def seen(*given, **_):
        reached.append(given)

    async def anybody(*_):
        return None

    app = actions._inside()
    routes = actions.routes_of(app)
    ctx = SimpleNamespace(request_context=SimpleNamespace(request=SimpleNamespace(headers={})))
    with_ids = [(a, names) for a in ACTIONS if (names := re.findall(r"{(\w+)}", a.route))]
    assert len(with_ids) > 12
    with monkeypatch.context() as patched:
        patched.setattr(actions, "caller", anybody)
        patched.setattr(actions, "outward_gate", seen)
        patched.setattr(actions, "httpx", SimpleNamespace(ASGITransport=lambda **_: None, AsyncClient=seen))
        for action, names in with_ids:
            tool = actions._tool(app, action, routes[action.route])
            for name in names:
                for value in OUTSIDE:
                    with pytest.raises(ToolError, match=f"invalid-request: {name} "):
                        await tool(ctx, **dict.fromkeys(names, "a-1") | {name: value, "part": 1})
    assert not reached
    failed, text = await mcp("get_application", {"item_id": "x/../../me"})
    assert failed and "item_id" in text
    failed, text = await mcp("open_page", {"page": "add_file", "id": "x/../../me"})
    assert failed and "id is not an id" in text
    assert actions.in_address("id", "job:9b-1_x.2") == "job%3A9b-1_x.2"
