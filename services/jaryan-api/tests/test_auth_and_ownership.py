"""Who may do what, over the real routes, the real sign-in code and PostgreSQL."""

import time

import pytest
from jaryan_testkit import OTHER_KEY, PERSON_SCOPES, STAFF_SCOPES, auth, make_token

PUBLIC = {
    ("GET", "/v1/jobs"),
    ("GET", "/v1/jobs/search"),
    ("POST", "/v1/jobs/search"),
    ("POST", "/v1/jobs/read-sentence"),
    ("GET", "/v1/jobs/{job_id}"),
    ("POST", "/v1/jobs/{job_id}/click"),
    ("POST", "/v1/jobs/{job_id}/clickout"),
    ("GET", "/v1/jobs/{job_id}/out"),
    ("GET", "/v1/clickout/{job_id}"),
    ("GET", "/v1/calendar-feeds/{token}"),  # the address is the key
}


def routes():
    from app import handlers as h

    modules = (
        h.jobs,
        h.clickout,
        h.alerts,
        h.searches,
        h.files,
        h.offers,
        h.outside,
        h.pipeline,
        h.feeds,
        h.advice,
        h.report,
        h.wider,
        h.tracker,
        h.saved,
        h.settings,
        h.reminders,
        h.me,
        h.review,
    )
    return sorted(
        {(method, "/v1" + r.path) for m in modules for r in m.router.routes for method in r.methods - {"HEAD"}}
    )


def test_the_route_list_is_not_empty():
    assert len(routes()) > 40
    assert set(routes()) >= PUBLIC


@pytest.mark.parametrize(("method", "path"), [r for r in routes() if r not in PUBLIC])
async def test_every_other_route_needs_a_token(api, method, path):
    for ident in ("{job_id}", "{item_id}", "{alert_id}", "{reminder_id}", "{file_id}", "{search_id}", "{handover_id}"):
        path = path.replace(ident, "00000000-0000-0000-0000-000000000001")
    path = path.replace("{kind}", "core_applications")
    assert (await api.request(method, path, json={})).status_code == 401
    assert (await api.request(method, path, json={}, headers={"X-User-ID": "usr_a"})).status_code == 401
    nobody = await api.request(method, path, json={}, headers=auth(scope="openid"))
    assert nobody.status_code == 403


@pytest.mark.parametrize(
    "token",
    [
        make_token(key=OTHER_KEY),
        make_token(exp=int(time.time()) - 10),
        make_token(aud="kadr"),
        make_token(iss="http://elsewhere.test"),
        "test-token-usr_a",
        "eyJhbGciOiJub25lIn0.eyJzdWIiOiJ1c3JfYSIsImF1ZCI6InJlc2FuYSJ9.",
    ],
    ids=["forged", "expired", "wrong-audience", "wrong-issuer", "test-prefix", "unsigned"],
)
async def test_bad_tokens_are_refused(api, token):
    response = await api.get("/v1/me/saved", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
    assert response.headers["content-type"] == "application/problem+json"


async def test_missing_scope(api):
    headers = auth(scope="jaryan.saved:read")
    assert (await api.get("/v1/me/saved", headers=headers)).status_code == 200
    assert (await api.post("/v1/me/saved", json={"job_id": "x"}, headers=headers)).status_code == 403


async def test_settings_and_erasure_are_closed_to_agents_and_services(api):
    for headers in (auth(agent="agt_1"), auth(service=True)):
        assert (await api.get("/v1/settings", headers=headers)).status_code == 403
        assert (await api.delete("/v1/me", headers=headers)).status_code == 403


async def test_review_is_for_staff_scopes_and_never_for_agents(api):
    assert (await api.get("/v1/review/queue", headers=auth())).status_code == 403
    assert (await api.get("/v1/review/queue", headers=auth(scope=STAFF_SCOPES, agent="agt_1"))).status_code == 403
    assert (await api.get("/v1/review/queue", headers=auth(scope=STAFF_SCOPES))).status_code == 200


async def test_batch_get_is_for_services(api, add_job):
    job = await add_job()
    hidden = await add_job("Hidden", status="hidden")
    body = {"ids": [str(job.id), str(hidden.id), "nonsense"]}
    assert (await api.post("/v1/jobs/batch-get", json=body, headers=auth())).status_code == 403
    found = (await api.post("/v1/jobs/batch-get", json=body, headers=auth(service=True))).json()
    assert found[str(job.id)]["title"] == "Backend Developer"
    assert found[str(hidden.id)] is None
    assert found["nonsense"] is None


async def test_rows_of_someone_else_look_missing(api, add_job):
    """The answer for another person's row is the same, byte for byte, as for one that does not exist."""
    job = await add_job()
    mine, theirs = auth("usr_a"), auth("usr_b")
    alert = (await api.post("/v1/alerts", json={"query": "python", "frequency": "daily"}, headers=mine)).json()
    card = (await api.post("/v1/me/tracker", json={"job_id": str(job.id)}, headers=mine)).json()
    saved = (await api.post("/v1/me/saved", json={"job_id": str(job.id)}, headers=mine)).json()
    when = "2099-01-01T09:00:00Z"
    reminder = (await api.post("/v1/me/reminders", json={"title": "Call", "scheduled_at": when}, headers=mine)).json()
    missing = "00000000-0000-0000-0000-000000000001"
    calls = [
        ("GET", "/v1/alerts/{}", alert["id"], None),
        ("PATCH", "/v1/alerts/{}", alert["id"], {"name": "x"}),
        ("DELETE", "/v1/alerts/{}", alert["id"], None),
        ("GET", "/v1/me/tracker/{}", card["id"], None),
        ("PATCH", "/v1/me/tracker/{}", card["id"], {"stage": "offer"}),
        ("DELETE", "/v1/me/tracker/{}", card["id"], None),
        ("DELETE", "/v1/me/saved/{}", saved["id"], None),
        ("GET", "/v1/me/reminders/{}", reminder["id"], None),
        ("PATCH", "/v1/me/reminders/{}", reminder["id"], {"title": "x"}),
        ("DELETE", "/v1/me/reminders/{}", reminder["id"], None),
    ]
    for method, path, ident, body in calls:
        other = await api.request(method, path.format(ident), json=body, headers=theirs)
        absent = await api.request(method, path.format(missing), json=body, headers=theirs)
        assert other.status_code == absent.status_code == 404, (method, path)
        assert other.text.replace(ident, missing) == absent.text
    # a reminder cannot be hung on somebody else's card either
    body = {"title": "x", "scheduled_at": when, "tracker_item_id": card["id"]}
    assert (await api.post("/v1/me/reminders", json=body, headers=theirs)).status_code == 404
    # and nothing changed for the owner
    assert (await api.get(f"/v1/me/tracker/{card['id']}", headers=mine)).json()["stage"] == "saved"
    assert (await api.get("/v1/me/saved", headers=theirs)).json() == {"items": [], "total": 0}


async def test_an_agent_acts_for_its_person(api, add_job):
    job = await add_job()
    acting = auth("usr_a", scope=PERSON_SCOPES, agent="agt_1")
    assert (await api.post("/v1/me/saved", json={"job_id": str(job.id)}, headers=acting)).status_code == 201
    assert (await api.get("/v1/me/saved", headers=auth("usr_a"))).json()["total"] == 1


async def test_nothing_is_served_beside_v1(api):
    for path in ("/alerts", "/me/tracker", "/tracker", "/settings", "/review/queue", "/api/v1/jobs"):
        assert (await api.get(path)).status_code == 404


async def test_me_names_the_person_their_workspaces_and_whether_they_are_staff(api, core):
    core.users["usr_a"] = {"name": "Sara", "orgs": [{"id": "org_1", "name": "A"}, {"id": "org_2", "name": "B"}]}
    me = (await api.get("/v1/me", headers=auth("usr_a", org_id="org_2"))).json()
    assert me == {
        "id": "usr_a",
        "name": "Sara",
        "org_id": "org_2",
        "orgs": [{"id": "org_1", "name": "A"}, {"id": "org_2", "name": "B"}],
        "is_staff": False,
    }
    assert (await api.get("/v1/me", headers=auth("usr_a", org_id="org_x"))).json()["org_id"] == "org_1"
    assert (await api.get("/v1/me", headers=auth("usr_b", STAFF_SCOPES))).json()["is_staff"] is True


async def test_me_answers_while_core_is_away(api, core):
    core.down = True
    answer = await api.get("/v1/me", headers=auth("usr_a", name="Sara"))
    assert answer.status_code == 200
    assert answer.json()["name"] == "Sara"
    assert answer.json()["orgs"] == []
