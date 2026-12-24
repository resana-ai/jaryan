import os
import sys

# Ensure jaryan-sources is first in sys.path and app namespace is clean
SOURCES_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
while SOURCES_ROOT in sys.path:
    sys.path.remove(SOURCES_ROOT)
sys.path.insert(0, SOURCES_ROOT)

for mod_name in list(sys.modules.keys()):
    if mod_name == "app" or mod_name.startswith("app."):
        del sys.modules[mod_name]

sys.path.insert(1, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tests", "support"))

import httpx  # noqa: E402
import pytest  # noqa: E402
from jaryan_testkit import add_job, core, database_url, session, sessions  # noqa: E402, F401


@pytest.fixture
async def api(sessions):  # noqa: F811
    from app.main import create_app

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://localhost:8001") as client:
        yield client


@pytest.fixture
def web(monkeypatch):
    """The outside world: a dict from address to what it answers. Nothing leaves the machine."""
    from app import verification
    from app.connectors import http

    pages = {}

    def answer(request):
        found = pages.get(str(request.url), 404)
        if callable(found):
            found = found(request)
        if isinstance(found, httpx.Response):
            return found
        return httpx.Response(found) if isinstance(found, int) else httpx.Response(200, content=found)

    async def addresses(host):
        return ["10.0.0.5"] if host == "inside.example.test" else ["93.184.215.14"]

    monkeypatch.setattr(http, "_transport", httpx.MockTransport(answer))
    monkeypatch.setattr(http, "addresses", addresses)
    monkeypatch.setattr(verification, "_transport", httpx.MockTransport(answer))
    return pages


@pytest.fixture
def add_source(session):  # noqa: F811
    from jaryan_common.clock import utcnow
    from jaryan_common.models import Source, SourcePolicy

    async def add(slug="example", policy=(), **fields):
        values = {
            "name": slug.title(),
            "kind": "rss",
            "access_mode": "partnership_feed",
            "url": f"https://{slug}.example.test/feed",
            "domain": f"{slug}.example.test",
            "status": "active",
            **fields,
        }
        source = Source(slug=slug, **values)
        if policy is not None:
            allowed = {"allowed_access_modes": [values["access_mode"]], "tos_reviewed_at": utcnow(), **dict(policy)}
            source.policy = SourcePolicy(**allowed)
        session.add(source)
        await session.commit()
        return source

    return add
