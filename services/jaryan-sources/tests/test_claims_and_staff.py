"""Claims are proven by the source itself, and staff routes are for staff."""

from datetime import timedelta

import httpx
import pytest
from jaryan_common.clock import utcnow
from jaryan_common.models import RawPosting, Source, SourceClaim
from jaryan_testkit import OTHER_KEY, PERSON_SCOPES, STAFF_SCOPES, auth
from sqlalchemy import select

from app import verification


@pytest.fixture
def claim(api):
    async def start(source, method, who="usr_a", **extra):
        body = {"claim_method": method, **extra}
        return await api.post(f"/v1/sources/{source.id}/claim", headers=auth(who), json=body)

    return start


@pytest.fixture
def verify(api):
    async def check(source, who="usr_a", **body):
        return await api.post(f"/v1/sources/{source.id}/claim/verify", headers=auth(who), json=body)

    return check


async def owner(session, source):
    return await session.scalar(select(Source.claimed_by).where(Source.id == source.id))


async def test_a_dns_record_proves_a_domain(add_source, claim, verify, session, monkeypatch):
    records = []

    async def txt(domain):
        assert domain == "example.example.test"
        return records

    monkeypatch.setattr(verification, "_txt_records", txt)
    source = await add_source()
    started = await claim(source, "dns_txt")
    assert started.status_code == 201 and started.json()["status"] == "pending"
    record = started.json()["steps"]["dns_record"]
    # knowing the code is not proof
    refused = await verify(source, code=record.split("=")[1])
    assert refused.status_code == 422 and refused.json()["type"].endswith("claim-verification-failed")
    assert await owner(session, source) is None
    records.append(record)
    assert (await verify(source)).json()["status"] == "verified"
    assert await owner(session, source) == "usr_a"
    assert (await claim(source, "dns_txt", "usr_b")).status_code == 409


async def test_a_file_proves_a_domain_but_not_after_a_redirect(add_source, claim, verify, web, session):
    source = await add_source()
    steps = (await claim(source, "well_known")).json()["steps"]
    web["https://elsewhere.example.test/file"] = steps["file_content"]
    web[steps["url"]] = httpx.Response(302, headers={"location": "https://elsewhere.example.test/file"})
    assert (await verify(source)).status_code == 422
    web[steps["url"]] = steps["file_content"] + "\n"
    assert (await verify(source)).status_code == 200
    assert await owner(session, source) == "usr_a"


async def test_a_channel_is_proven_by_its_description(add_source, claim, verify, web, monkeypatch, session):
    fields = {"kind": "telegram", "access_mode": "mtproto_public", "channel_handle": "jobs_test", "domain": None}
    source = await add_source("channel", **fields)
    steps = (await claim(source, "channel_code")).json()["steps"]
    assert steps["bio_tag"].startswith("JARYAN-VERIFY-")
    assert (await verify(source)).status_code == 503  # no bot token: say so, do not verify
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test")
    chat = {"description": "jobs"}
    web["https://api.telegram.org/bottest/getChat"] = lambda _: httpx.Response(200, json={"ok": True, "result": chat})
    assert (await verify(source)).status_code == 422
    chat["description"] = f"jobs {steps['bio_tag']}"
    assert (await verify(source)).status_code == 200
    assert await owner(session, source) == "usr_a"


async def test_a_mailed_code_goes_only_to_the_domain(add_source, claim, verify, core, session):
    source = await add_source()
    assert (await claim(source, "email_domain")).status_code == 422
    assert (await claim(source, "email_domain", mailbox="someone")).status_code == 422
    started = await claim(source, "email_domain", mailbox="postmaster")
    [mail] = core.sent("/messages")
    assert mail["to"] == "postmaster@example.example.test"
    code = next(w for w in mail["body"].split() if len(w) == 24)
    assert code not in started.text
    stored = (await session.execute(select(SourceClaim.code).where(SourceClaim.status == "pending"))).scalar_one()
    assert stored != code
    for wrong in (None, "", "0" * 24, stored):
        assert (await verify(source, code=wrong)).status_code == 422
    assert (await verify(source, "usr_b", code=code)).status_code == 404
    assert (await verify(source, code=code)).status_code == 200


async def test_no_code_is_promised_when_core_is_down(add_source, claim, core, session, monkeypatch):
    async def no_wait(_seconds):
        return None

    monkeypatch.setattr("anyio.sleep", no_wait)
    core.down = True
    source = await add_source()
    assert (await claim(source, "email_domain", mailbox="admin")).status_code == 503
    assert (await session.execute(select(SourceClaim))).first() is None


async def test_guesses_and_old_claims_run_out(add_source, claim, verify, session):
    source = await add_source()
    await claim(source, "email_domain", mailbox="admin")
    row = (await session.execute(select(SourceClaim))).scalar_one()
    row.attempts = 20
    await session.commit()
    assert (await verify(source, code="x")).status_code == 429
    row.attempts, row.expires_at = 0, utcnow() - timedelta(minutes=1)
    await session.commit()
    assert (await verify(source, code="x")).status_code == 410


async def test_a_claim_is_private_and_needs_a_person(api, add_source, claim):
    source = await add_source()
    await claim(source, "dns_txt")
    path = f"/v1/sources/{source.id}/claim"
    assert (await api.get(f"{path}/status", headers=auth())).json()["status"] == "pending"
    assert (await api.get(f"{path}/status", headers=auth("usr_b"))).status_code == 404
    assert (await api.get(f"{path}/status")).status_code == 401
    body = {"claim_method": "dns_txt"}
    assert (await api.post(path, headers=auth(agent="agt_1"), json=body)).status_code == 403
    assert (await api.post(path, headers=auth(scope="jaryan.jobs:read"), json=body)).status_code == 403
    assert (await claim(source, "channel_code")).status_code == 422


@pytest.mark.parametrize(
    "headers",
    [
        lambda: auth(key=OTHER_KEY),
        lambda: auth(exp=1),
        lambda: auth(aud="hamkar"),
        lambda: auth(iss="http://evil.test"),
        lambda: {"X-User-ID": "usr_a"},
    ],
)
async def test_bad_tokens_are_refused(api, add_source, headers):
    source = await add_source()
    answer = await api.post(f"/v1/sources/{source.id}/claim", headers=headers(), json={"claim_method": "dns_txt"})
    assert answer.status_code == 401


# staff -------------------------------------------------------------------------------

NEW = {
    "slug": "board",
    "name": "Board",
    "kind": "rss",
    "access_mode": "partnership_feed",
    "url": "https://board.example.test/feed",
    "domain": "board.example.test",
}
POLICY = {"allowed_access_modes": ["partnership_feed"], "tos_reviewed": True}


async def test_staff_routes_are_for_staff(api, add_source):
    source = await add_source()
    calls = [
        ("GET", "/v1/ops/sources"),
        ("POST", "/v1/ops/sources"),
        ("PATCH", f"/v1/ops/sources/{source.id}"),
        ("PUT", f"/v1/ops/sources/{source.id}/policy"),
        ("POST", f"/v1/ops/sources/{source.id}/opt-out"),
    ]
    for method, path in calls:
        assert (await api.request(method, path, json={})).status_code == 401, path
        assert (await api.request(method, path, json={}, headers=auth(scope=PERSON_SCOPES))).status_code == 403, path
        agent = auth(scope=STAFF_SCOPES, agent="agt_1")
        assert (await api.request(method, path, json={}, headers=agent)).status_code == 403, path


async def test_a_source_is_read_only_after_its_policy(api):
    staff = auth("usr_s", STAFF_SCOPES)
    made = await api.post("/v1/ops/sources", headers=staff, json=NEW)
    assert made.status_code == 201 and made.json()["status"] == "pending_review"
    assert (await api.post("/v1/ops/sources", headers=staff, json=NEW)).status_code == 409
    path = f"/v1/ops/sources/{made.json()['id']}"
    refused = await api.patch(path, headers=staff, json={"status": "active"})
    assert refused.status_code == 409 and refused.json()["decision"] == "deny"
    assert (await api.get("/v1/sources")).json() == []
    assert (await api.get("/v1/sources/board")).status_code == 404
    await api.put(f"{path}/policy", headers=staff, json=POLICY | {"tos_reviewed": False})
    refused = await api.patch(path, headers=staff, json={"status": "active"})
    assert refused.json()["decision"] == "tos_review_required"
    assert (await api.put(f"{path}/policy", headers=staff, json=POLICY)).json()["policy"]["tos_reviewed_at"]
    assert (await api.patch(path, headers=staff, json={"status": "active"})).json()["status"] == "active"
    assert [s["slug"] for s in (await api.get("/v1/sources")).json()] == ["board"]
    # a policy that no longer allows it stops the reading
    stopped = await api.put(f"{path}/policy", headers=staff, json=POLICY | {"allowed_access_modes": []})
    assert stopped.json()["status"] == "paused"


async def test_a_bale_channel_has_no_connector_yet(api):
    staff = auth("usr_s", STAFF_SCOPES)
    body = NEW | {"slug": "bale-jobs", "kind": "bale", "channel_handle": "bale_jobs", "domain": None}
    made = (await api.post("/v1/ops/sources", headers=staff, json=body)).json()
    await api.put(f"/v1/ops/sources/{made['id']}/policy", headers=staff, json=POLICY)
    answer = await api.patch(f"/v1/ops/sources/{made['id']}", headers=staff, json={"status": "active"})
    assert answer.status_code == 409 and "connector" in answer.json()["detail"]


async def test_a_new_display_rule_reaches_existing_jobs(api, session, add_source):
    source = await add_source()
    session.add(
        RawPosting(
            source_id=source.id, external_id="1", url="https://x.test", title="x", content_hash="x", status="done"
        )
    )
    await session.commit()
    body = POLICY | {"redistribution": True}
    await api.put(f"/v1/ops/sources/{source.id}/policy", headers=auth("usr_s", STAFF_SCOPES), json=body)
    assert (await session.execute(select(RawPosting.status))).scalars().all() == ["pending"]


async def test_my_sources(api, add_source):
    await add_source("a-feed", claimed_by="usr_a", status="paused")
    await add_source("b-feed", claimed_by="usr_b")
    mine = (await api.get("/v1/sources/mine", headers=auth())).json()
    assert [(s["slug"], s["status"]) for s in mine] == [("a-feed", "paused")]
    public = (await api.get("/v1/sources/b-feed")).json()
    assert public["claimed"] is True and "usr_b" not in str(public)
