"""The MCP server over HTTP, as Core's gateway calls it."""

import json

import httpx
import pytest
import yaml
from jaryan_common.core_auth import Principal
from jaryan_common.models import Alert, TrackerActivity, TrackerItem
from jaryan_testkit import REPO, auth, make_token
from mcp.server.mcpserver.exceptions import ToolError
from sqlalchemy import select

AGENT = auth("usr_a", agent="agt_1")


@pytest.fixture
async def mcp(sessions):
    """call(tool, arguments, headers) -> (failed, answer)."""
    from app.main import create_app

    async def send(method, params, headers=AGENT):
        app = create_app()  # the MCP session manager runs once in the life of an app
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost:9310") as http,
        ):
            response = await http.post(
                "/mcp/",
                json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
                headers={"Accept": "application/json, text/event-stream", **headers},
            )
        assert response.status_code == 200, response.text
        assert response.headers["content-type"].startswith("application/json")
        return response.json()

    async def call(tool, arguments=None, headers=AGENT):
        result = (await send("tools/call", {"name": tool, "arguments": arguments or {}}, headers))["result"]
        text = result["content"][0]["text"] if result["content"] else ""
        if result.get("isError"):
            return True, text
        return False, result.get("structuredContent") or json.loads(text)

    call.send = send
    return call


async def test_tools_are_exactly_those_of_the_manifest(mcp):
    from app.mcp import CLASSES, SCOPES

    manifest = yaml.safe_load((REPO / "deploy/resana/product.yaml").read_text())
    listed = (await mcp.send("tools/list", {}))["result"]["tools"]
    assert {t["name"] for t in listed} == set(manifest["tools"]) == set(SCOPES)
    assert "q" in next(t for t in listed if t["name"] == "search_jobs")["inputSchema"]["properties"]
    assert set(SCOPES.values()) <= {s["name"] for s in manifest["scopes"]}
    assert manifest["tools"] == CLASSES
    for name, authority in CLASSES.items():
        assert SCOPES[name].endswith(":write") or authority != "write", name


async def test_tools_need_a_valid_token_and_their_scope(mcp):
    failed, text = await mcp("search_jobs", {"q": "x"}, {})
    assert failed and "unauthenticated" in text
    failed, text = await mcp("search_jobs", {"q": "x"}, {"Authorization": f"Bearer {make_token(aud='kadr')}"})
    assert failed and "unauthenticated" in text
    failed, text = await mcp("save_job", {"job_id": "x"}, auth(scope="jaryan.saved:read", agent="agt_1"))
    assert failed and "forbidden" in text
    failed, text = await mcp("list_saved_jobs", {}, auth(service=True))
    assert failed and "forbidden" in text


async def test_search_records_uses_only_the_owners_active_cards(mcp, session):
    from jaryan_common.clock import utcnow

    from app.services.people import user_by_core_id

    user = await user_by_core_id(session, "usr_a")
    session.add_all(TrackerItem(user_id=user.id, title=f"Developer {n}", notes="internal") for n in range(125))
    rare = TrackerItem(user_id=user.id, title="كارشناس برنامه‌نويسي ۱۲۳", company_name="آبی")
    session.add_all([rare, TrackerItem(user_id=user.id, title="Developer", archived_at=utcnow())])
    await session.commit()
    owner = auth("usr_a", agent="resana-core", azp="resana-copilot")
    for who in (owner, auth("usr_a")):
        failed, answer = await mcp("search_records", {"q": "developer", "limit": 2}, who)
        assert not failed and answer["total"] == 125 and len(answer["items"]) == 2
        args = {"q": "developer", "limit": 2, "cursor": answer["next_cursor"]}
        _, next_page = await mcp("search_records", args, who)
        assert {item["id"] for item in next_page["items"]}.isdisjoint(item["id"] for item in answer["items"])
        _, final = await mcp("search_records", {**args, "cursor": "124"}, who)
        assert len(final["items"]) == 1 and "next_cursor" not in final
        assert (await mcp("search_records", {**args, "cursor": "bad"}, who))[0]
        _, found = await mcp("search_records", {"q": "ابی 123 برنامه نویسی"}, who)
        [card] = found["items"]
        assert card["id"] == str(rare.id) and card["url"].endswith(f"/tracker/{rare.id}")
        assert set(card) == {"id", "title", "kind", "note", "url"}
    other = auth("usr_b", agent="resana-core", azp="resana-copilot")
    for q, who in (("developer", other), ("internal", owner), ("?!", owner)):
        assert (await mcp("search_records", {"q": q}, who))[1] == {"total": 0, "items": []}
    for who in (auth(service=True), auth(scope="jaryan.jobs:read"), auth(agent="resana-core", azp="outside")):
        assert (await mcp("search_records", {"q": "developer"}, who))[0]


async def test_search_and_read(mcp, add_job):
    for n in range(3):
        await add_job(f"Python Developer {n}", salary_min=300_000_000)
    # 30 million toman is what the postings hold as 300 million rial
    failed, page = await mcp("search_jobs", {"q": "python", "limit": 2, "salary_min_toman": 30_000_000})
    assert not failed and len(page["items"]) == 2 and page["next_cursor"] == "2"
    assert page["items"][0]["salary"]["min_toman"] == 30_000_000
    _, none = await mcp("search_jobs", {"q": "python", "salary_min_toman": 90_000_000})
    assert none["items"] == []
    failed, text = await mcp("search_jobs", {"q": "python", "salary_min_toman": 25})
    assert failed and "salary_min_toman" in text  # "25" for 25 million is asked again
    _, rest = await mcp("search_jobs", {"q": "python", "limit": 2, "cursor": page["next_cursor"]})
    assert len(rest["items"]) == 1 and rest["next_cursor"] is None
    first = page["items"][0]
    assert first["employer"]["name"] == "Example Co" and first["sources"][0]["name"] == "Example Jobs"
    _, job = await mcp("get_job", {"job_id": first["job_id"]})
    assert job["out_url"].endswith(f"/v1/jobs/{first['job_id']}/out") and job["status"] == "active"
    failed, text = await mcp("get_job", {"job_id": "00000000-0000-0000-0000-000000000001"})
    assert failed and "job-not-found" in text


async def test_save_and_list(mcp, add_job):
    job = await add_job()
    assert (await mcp("save_job", {"job_id": str(job.id)}))[1]["already_saved"] is False
    assert (await mcp("save_job", {"job_id": str(job.id)}))[1]["already_saved"] is True
    _, saved = await mcp("list_saved_jobs")
    assert [i["job_id"] for i in saved["items"]] == [str(job.id)] and saved["items"][0]["status"] == "open"
    assert (await mcp("list_saved_jobs", {}, auth("usr_b", agent="agt_1")))[1]["items"] == []


async def test_create_alert(mcp, session):
    query = {"text": "طراح", "filters": {"city": ["شیراز"], "remote": ["remote"]}}
    failed, made = await mcp("create_alert", {"query": query, "frequency": "daily", "digest_hour": 7})
    assert not failed and made["active"] and made["channels_effective"] == ["in_app"]
    alert = (await session.execute(select(Alert))).scalar_one()
    assert alert.daily_hour == "07:00"
    assert alert.filters == {"location_city": ["شیراز"], "remote_mode": ["remote"]}
    asked = {"query": query, "frequency": "daily", "channels": ["telegram"]}
    failed, text = await mcp("create_alert", asked)
    assert failed and "channel-not-linked" in text
    failed, text = await mcp("create_alert", {"query": {}, "frequency": "daily"})
    assert failed and "invalid-filter" in text
    for n in range(3):
        assert not (await mcp("create_alert", {"query": {"text": f"q{n}"}, "frequency": "instant"}))[0]
    failed, text = await mcp("create_alert", {"query": {"text": "q4"}, "frequency": "instant"})
    assert failed and "alert-quota-exceeded" in text


async def test_track_application(mcp, add_job, session):
    job = await add_job()
    _, made = await mcp("track_application", {"job_id": str(job.id), "stage": "applied", "note": "sent"})
    assert made["created"] and made["stage"] == "applied"
    change = {"item_id": made["item_id"], "stage": "interview", "note": "call on Monday"}
    _, moved = await mcp("track_application", change)
    assert not moved["created"] and moved["stage"] == "interview"
    card = (await session.execute(select(TrackerItem))).scalar_one()
    assert card.notes == "sent\n\ncall on Monday" and card.applied_at and card.origin == "mcp"
    assert len((await session.execute(select(TrackerActivity))).scalars().all()) == 2
    _, listed = await mcp("list_tracked_applications", {"stage": ["interview"]})
    assert listed["items"][0]["item_id"] == made["item_id"] and "notes" not in listed["items"][0]
    failed, text = await mcp("track_application", change, auth("usr_b", agent="agt_1"))
    assert failed and "tracker-not-found" in text


async def test_metadata_names_core_as_the_issuer(api):
    for path in ("/.well-known/oauth-protected-resource", "/.well-known/oauth-protected-resource/mcp"):
        body = (await api.get(path)).json()
        assert body["authorization_servers"] == ["http://core.test"] and body["resource"].endswith("/mcp/")


async def test_an_outward_action_of_an_agent_waits_for_approval(core):
    from app.mcp.auth import outward_gate

    agent = Principal(sub="usr_a", kind="agent", agent="agt_1", org_id="org_1")
    asked = {"tool": "jaryan.example", "summary": "Do it", "arguments": {"note": None, "id": "a"}}
    assert await outward_gate(Principal(sub="usr_a"), **asked) is None
    assert core.requests == []
    assert await outward_gate(agent, **asked) is None
    core.decision = "approval"
    assert await outward_gate(agent, **asked) == {"status": "pending_approval", "approval_id": "apr_1"}
    core.decision = "deny"
    with pytest.raises(ToolError, match="forbidden"):
        await outward_gate(agent, **asked)
    core.down = True
    with pytest.raises(ToolError, match="unavailable"):
        await outward_gate(agent, **asked)


@pytest.mark.parametrize("root", ["", "/api"])
@pytest.mark.parametrize("path", ["/mcp", "/mcp/"])
async def test_the_server_answers_behind_a_path_prefix(monkeypatch, root, path):
    """The Helm chart sets ROOT_PATH=/api and takes the prefix off before the request arrives."""
    from app import main

    monkeypatch.setattr(main.settings, "ROOT_PATH", root)
    app = main.create_app()
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost:9310") as http,
    ):
        response = await http.post(path, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
    assert response.status_code == 200, response.text
    assert "search_jobs" in response.text


async def test_external_application_schema_accepts_complete_links(mcp):
    listed = (await mcp.send("tools/list", {}))["result"]["tools"]
    fields = next(tool for tool in listed if tool["name"] == "track_application")["inputSchema"]["properties"]
    external = fields["external_url"]
    options = external.get("anyOf", [external])
    link = next(option for option in options if option.get("type") == "string")
    pattern = link["pattern"]
    assert pattern.startswith("^") and pattern.endswith("$")
    assert link["maxLength"] == 1000
    for url in ("https://jobs.example.test/طراح?team=UX#apply", "http://example.test/jobs/2"):
        failed, item = await mcp("track_application", {"external_url": url, "title": "Designer"})
        assert not failed and item["item_id"]


@pytest.mark.parametrize("url", ["https://", "http:// ", "https://jobs.example.test/role two"])
async def test_external_application_rejects_incomplete_links(mcp, session, url):
    failed, _ = await mcp("track_application", {"external_url": url, "title": "Designer"})
    assert failed
    assert await session.scalar(select(TrackerItem)) is None
