"""One made-up posting on its whole way: feed, job, search, alert, notification, opt-out.

Every service runs in a process of its own, as in production. The API is a real server that checks tokens against a
published key. Only Core is a stand-in: a small HTTP server that signs people in and takes notifications.
"""

import json
import os
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import jwt
import pytest
from jaryan_testkit import KEY, PERSON_SCOPES, REPO, STAFF_SCOPES, make_token

FEED = """<rss version="2.0"><channel><item><title>برنامه‌نویس پایتون</title><link>https://feed.example.test/1</link>
<guid>1</guid><description>شرکت: نمونه‌پرداز
محل کار: تهران
به یک برنامه‌نویس با تجربهٔ Python و Django نیاز داریم. حقوق ۴۰ تا ۵۰ میلیون تومان. تمام وقت.</description></item>
</channel></rss>"""

COLLECT = """
import asyncio, sys
from sqlalchemy import select
from jaryan_common.db import dispose, session_factory
from jaryan_common.models import Source
from app.collector import store
from app.connectors.feeds import parse_xml

async def main():
    async with session_factory()() as session:
        source = (await session.execute(select(Source))).scalar_one()
        assert source.status == "active"
        print(await store(session, source, parse_xml(sys.stdin.buffer.read(), source.url)))
        await session.commit()
    await dispose()

asyncio.run(main())
"""
NORMALISE = """
import asyncio
from jaryan_common.db import dispose, session_factory
from app.pipeline.processor import drain

async def main():
    print(await drain(session_factory()))
    await dispose()

asyncio.run(main())
"""
ALERT = """
import asyncio
from jaryan_common.core_client import get_core_client
from jaryan_common.db import dispose, session_factory
from app.delivery.notifier import deliver_all
from app.matcher import match_all

async def main():
    print(await match_all(session_factory()), await deliver_all(session_factory(), get_core_client()))
    await get_core_client().aclose()
    await dispose()

asyncio.run(main())
"""


class Core(BaseHTTPRequestHandler):
    notifications: list = []

    def _json(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # noqa: N802
        if self.path == "/.well-known/jwks.json":
            key = jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key(), as_dict=True)
            return self._json(200, {"keys": [key | {"kid": "test", "use": "sig", "alg": "RS256"}]})
        return self._json(404, {})

    def do_POST(self):  # noqa: N802
        body = self.rfile.read(int(self.headers.get("content-length", 0)))
        if self.path == "/oauth/token":
            return self._json(200, {"access_token": "service", "expires_in": 300})
        if self.path == "/platform/v1/notifications" and self.headers["authorization"] == "Bearer service":
            self.notifications.append(json.loads(body))
            return self._json(202, {"id": "ntf_1", "accepted": 1})
        return self._json(404, {})

    def log_message(self, *_):
        pass


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def world(sessions, database_url):
    core = ThreadingHTTPServer(("127.0.0.1", 0), Core)
    Core.notifications = []
    threading.Thread(target=core.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{core.server_port}"
    env = {
        **os.environ,
        "DATABASE_URL": database_url,
        "CORE_ISSUER": address,
        "CORE_API_URL": address,
        "CORE_CLIENT_SECRET": "test",
        "PUBLIC_WEB_URL": "https://jaryan.test",
    }
    env.pop("CORE_JWKS_URL", None)
    servers, urls = [], {}
    for service in ("jaryan-api", "jaryan-sources"):
        port = _free_port()
        urls[service] = f"http://127.0.0.1:{port}"
        servers.append(
            subprocess.Popen(  # noqa: S603
                [sys.executable, "-m", "app.main"],
                cwd=REPO / "services" / service,
                env=env | {"PORT": str(port), "PUBLIC_API_URL": urls[service]},
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        )
    try:
        for url in urls.values():
            for _ in range(150):
                try:
                    if httpx.get(f"{url}/readyz").status_code == 200:
                        break
                except httpx.HTTPError:
                    time.sleep(0.2)
            else:
                pytest.fail(f"{url} did not start")

        def run(service, code, text=""):
            done = subprocess.run(  # noqa: S603
                [sys.executable, "-c", code],
                cwd=REPO / "services" / service,
                env=env,
                input=text.encode(),
                capture_output=True,
            )
            assert done.returncode == 0, done.stderr.decode()
            return done.stdout.decode().strip()

        def signed(scope=PERSON_SCOPES, sub="usr_a", **claims):
            claims = {"iss": address, "headers": {"kid": "test"}} | claims
            return {"Authorization": f"Bearer {make_token(sub, scope, **claims)}"}

        yield urls["jaryan-api"], urls["jaryan-sources"], run, signed
    finally:
        for server in servers:
            server.terminate()
        for server in servers:
            server.wait(timeout=20)
        core.shutdown()


def test_from_a_feed_to_a_notification_and_out_again(world):
    api, sources, run, signed = world
    staff = signed(STAFF_SCOPES, "usr_staff")

    # staff register a source, record its policy and activate it
    new = {
        "slug": "example",
        "name": "Example Feed",
        "kind": "rss",
        "access_mode": "partnership_feed",
        "url": "https://feed.example.test/rss",
        "domain": "feed.example.test",
    }
    source = httpx.post(f"{sources}/v1/ops/sources", headers=staff, json=new).json()
    path = f"{sources}/v1/ops/sources/{source['id']}"
    policy = {"allowed_access_modes": ["partnership_feed"], "tos_reviewed": True, "redistribution": True}
    assert httpx.put(f"{path}/policy", headers=staff, json=policy).status_code == 200
    # the collector must not visit the made-up address, so the source counts as read already
    run("jaryan-sources", MARK_READ)
    assert httpx.patch(path, headers=staff, json={"status": "active"}).json()["status"] == "active"

    # a person makes an alert
    alert = {"name": "پایتون", "query": "پایتون", "filters": {"location_city": ["تهران"], "salary_min": 300_000_000}}
    settings = {"quiet_hours_start": None, "quiet_hours_end": None}
    assert httpx.patch(f"{api}/v1/settings", headers=signed(), json=settings).status_code == 200
    made = httpx.post(f"{api}/v1/alerts", headers=signed(), json=alert)
    assert made.status_code == 201, made.text
    forged = {"Authorization": signed()["Authorization"][:-6] + "AAAAAA"}
    assert httpx.post(f"{api}/v1/alerts", headers=forged, json=alert).status_code == 401

    # the posting becomes a job that the search and the agents' tool find
    assert run("jaryan-sources", COLLECT, FEED) == "1"
    assert run("jaryan-normalizer", NORMALISE) == "1"
    [job] = httpx.get(f"{api}/v1/jobs", params={"q": "پایتون"}).json()["jobs"]
    assert (job["company"], job["location_city"], job["salary_min"]) == ("نمونه‌پرداز", "تهران", 400_000_000)
    call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call"}
    call["params"] = {"name": "search_jobs", "arguments": {"q": "پایتون"}}
    accept = {"Accept": "application/json, text/event-stream"}
    agent = signed(agent="agt_1", org_id="org_1")
    answer = httpx.post(f"{api}/mcp/", headers=agent | accept, json=call)
    assert answer.status_code == 200, answer.text
    assert answer.json()["result"].get("isError") is not True and job["id"] in answer.text

    # the person hears of it once
    assert run("jaryan-alerts", ALERT) == "1 1"
    assert run("jaryan-alerts", ALERT) == "0 0"
    [sent] = Core.notifications
    assert sent["user_ids"] == ["usr_a"] and sent["link"] == f"https://jaryan.test/jobs/{job['id']}"

    # and once the source leaves, nothing of it is found
    left = httpx.post(f"{path}/opt-out", headers=staff, json={"reason": "asked by mail"})
    assert left.json()["jobs_closed"] == 1
    assert httpx.get(f"{api}/v1/jobs", params={"q": "پایتون"}).json()["jobs"] == []
    events = run("jaryan-api", EVENTS).split()
    assert events == ["jaryan.job.indexed", "jaryan.alert.matched", "jaryan.job.closed"]


MARK_READ = """
import asyncio
from sqlalchemy import update
from jaryan_common.clock import utcnow
from jaryan_common.db import dispose, session_factory
from jaryan_common.models import Source

async def main():
    async with session_factory()() as session:
        await session.execute(update(Source).values(last_fetched_at=utcnow()))
        await session.commit()
    await dispose()

asyncio.run(main())
"""
EVENTS = """
import asyncio
from sqlalchemy import select
from jaryan_common.db import dispose, session_factory
from jaryan_common.models import OutboxEvent

async def main():
    async with session_factory()() as session:
        print(*(await session.execute(select(OutboxEvent.event_type).order_by(OutboxEvent.created_at))).scalars())
    await dispose()

asyncio.run(main())
"""
