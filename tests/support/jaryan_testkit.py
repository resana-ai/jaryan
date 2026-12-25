"""Shared by the test suites: signed tokens, a stand-in for Core's HTTP API and a real PostgreSQL database.

Sign-in is the real code. Only the key is ours: a test RSA key replaces Core's published one.
Database tests need ``JARYAN_TEST_DATABASE_URL``, an empty database that they may wipe; the schema comes from Alembic.
"""

import json
import os
import subprocess
import sys
import time
import uuid
from collections.abc import AsyncIterator, Callable, Iterator
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jaryan_common import core_auth, core_client, db
from jaryan_common.clock import utcnow
from jaryan_common.models import CanonicalJob, JobSource
from jaryan_common.text import normalize, search_text
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

REPO = Path(__file__).resolve().parents[2]
ISSUER = "http://core.test"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)

PERSON_SCOPES = (
    "jaryan.jobs:read jaryan.saved:read jaryan.saved:write jaryan.alerts:read jaryan.alerts:write "
    "jaryan.tracker:read jaryan.tracker:write jaryan.settings:read jaryan.settings:write jaryan.sources:write"
)
STAFF_SCOPES = f"{PERSON_SCOPES} jaryan.ops:read jaryan.ops:write"


def make_token(
    sub: str = "usr_a",
    scope: str = PERSON_SCOPES,
    *,
    agent: str | None = None,
    service: bool = False,
    key: Any = KEY,
    headers: dict[str, str] | None = None,
    **claims: Any,
) -> str:
    now = int(time.time())
    body: dict[str, Any] = {
        "iss": ISSUER,
        "aud": "resana",
        "sub": sub,
        "scope": scope,
        "iat": now,
        "exp": now + 3600,  # made at import, and a busy machine needs more than five minutes
    }
    if agent:
        body |= {"aud": "jaryan", "token_type": "exchanged", "act": {"sub": agent}, "org_id": "org_1"}
    if service:
        body |= {"aud": "jaryan", "token_type": "service"}
    return jwt.encode(body | claims, key, algorithm="RS256", headers=headers)


def auth(*args: Any, **kwargs: Any) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(*args, **kwargs)}"}


class FakeCore:
    """Answers like Core's platform API and remembers what it was asked."""

    def __init__(self) -> None:
        self.requests: list[tuple[str, str, Any]] = []
        self.users: dict[str, dict[str, Any]] = {}
        self.plans: dict[str, dict[str, Any]] = {}
        self.applications: dict[str, dict[str, Any]] = {}
        self.products: list[dict[str, Any]] = []
        self.decision = "allow"
        self.down = False
        self.refused: dict[str, int] = {}  # path prefix -> status
        self.accepts = True
        self.scopes = "core.files:read core.files:write"
        self.files: set[str] = set()
        self.scan = "clean"
        self.job_search: dict[str, Any] | None = None
        self.job_search_asked: dict[str, str] = {}

    def sent(self, path: str) -> list[Any]:
        return [body for _, asked, body in self.requests if asked == path]

    def _answer(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/oauth/token":
            return httpx.Response(200, json={"access_token": "service-token", "expires_in": 300, "scope": self.scopes})
        if self.down:
            return httpx.Response(503, json={"detail": "down"})
        path = path.removeprefix("/platform/v1")
        kind = request.headers.get("content-type", "")
        body: Any = request.content
        if kind.startswith("application/json"):
            body = json.loads(body)
        elif kind.startswith("application/x-www-form-urlencoded"):
            body = parse_qs(body.decode())
        self.requests.append((request.method, path, body))
        for prefix, status in self.refused.items():
            if path.startswith(prefix):
                return httpx.Response(status, json={"detail": "refused by the test"})
        missing = httpx.Response(404, json={"detail": "not found"})
        if path.startswith("/users/"):
            user = self.users.get(path.rsplit("/", 1)[1])
            return httpx.Response(200, json=user) if user else missing
        if path == "/entitlements":
            plan = self.plans.get(request.url.params["org_id"])
            return httpx.Response(200, json=plan) if plan else missing
        if path.startswith("/applications/"):
            found = self.applications.get(path.rsplit("/", 1)[1])
            return httpx.Response(200, json=found) if found else missing
        if path == "/products":  # Core lists them only for core.products:read, which Jaryan has not
            return httpx.Response(403, json={"code": "insufficient_scope"})
        if path.startswith("/products/"):
            product = next((p for p in self.products if path == f"/products/{p['id']}"), None)
            return httpx.Response(200, json=product) if product else missing
        if path == "/job-search" and self.job_search is None:
            return httpx.Response(404, json={"title": "Not found", "status": 404})
        if path == "/job-search":
            self.using_search_identity = request.headers["authorization"] != "Bearer service-token"
            self.job_search_asked = dict(request.url.params)
            return httpx.Response(200, json=self.job_search)
        if path == "/files/direct":
            made = f"fil_{len(self.requests)}"
            self.files.add(made)
            return httpx.Response(201, json={"file_id": made, "scan": self.scan})
        if path.startswith("/files/"):
            file_id = path.split("/")[2]
            if file_id not in self.files:
                return missing
            if request.method == "DELETE":
                self.files.remove(file_id)
                return httpx.Response(204)
            return httpx.Response(200, json={"url": f"{ISSUER}/content/{file_id}?sig=x", "ttl": 60})
        if path == "/notifications":
            return httpx.Response(202, json={"id": "ntf_1", "accepted": int(self.accepts)})
        if path == "/messages":
            return httpx.Response(202, json={"id": "msg_1", "status": "queued"})
        if path == "/policies/check":
            return httpx.Response(200, json={"decision": self.decision})
        if path == "/approvals":
            return httpx.Response(201, json={"approval_id": "apr_1"})
        if path.startswith("/dsr/"):
            return httpx.Response(200, json={"status": "completed"})
        return missing


@pytest.fixture(autouse=True)
def core(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeCore]:
    fake = FakeCore()
    monkeypatch.setenv("CORE_ISSUER", ISSUER)
    monkeypatch.setenv("CORE_API_URL", ISSUER)
    monkeypatch.setenv("CORE_CLIENT_SECRET", "test")
    monkeypatch.setattr(core_auth, "signing_key", lambda token: KEY.public_key())
    client = core_client.CoreClient(httpx.MockTransport(fake._answer))

    async def stay_open() -> None:
        """An app that stops within a test must not close the client the test goes on using."""

    monkeypatch.setattr(client, "aclose", stay_open)
    monkeypatch.setattr(core_client, "_client", client)
    yield fake


@pytest.fixture(scope="session")
def database_url() -> str:
    url = os.environ.get("JARYAN_TEST_DATABASE_URL")
    if not url:
        pytest.skip("JARYAN_TEST_DATABASE_URL is not set")
    subprocess.run(  # noqa: S603
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=REPO / "services" / "jaryan-api",
        env={**os.environ, "DATABASE_URL": url},
        check=True,
        capture_output=True,
    )
    return url


@pytest.fixture
async def sessions(
    database_url: str, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    monkeypatch.setenv("DATABASE_URL", database_url)
    await db.dispose()
    tables = ", ".join(t.name for t in db.Base.metadata.sorted_tables)
    async with db.get_engine().begin() as connection:
        await connection.execute(text(f"TRUNCATE {tables} CASCADE"))
    yield db.session_factory()
    await db.dispose()


@pytest.fixture
async def session(sessions: async_sessionmaker[AsyncSession]) -> AsyncIterator[AsyncSession]:
    async with sessions() as open_session:
        yield open_session


@pytest.fixture
def add_job(sessions: async_sessionmaker[AsyncSession]) -> Callable[..., Any]:
    """Stores one open synthetic job with one source and returns it."""

    async def add(title: str = "Backend Developer", **fields: Any) -> CanonicalJob:
        values: dict[str, Any] = {
            "company": "Example Co",
            "location_city": "تهران",
            "description": "Synthetic posting for tests.",
            "skills": [],
            "first_seen_at": utcnow(),
            "published_at": utcnow(),
            **fields,
        }
        if values.get("salary_min") or values.get("salary_max"):
            values.setdefault("salary_currency", "IRR")  # as the normalizer stores it
        values["skills"] = [normalize(s) for s in values["skills"]]
        values.setdefault(
            "search_text",
            search_text(title, values["company"], values["location_city"], values["description"], *values["skills"]),
        )
        ident = uuid.uuid4()
        job = CanonicalJob(id=ident, title=title, **values)
        source = JobSource(
            canonical_job_id=ident,
            source_slug="example",
            source_name="Example Jobs",
            source_url=f"https://jobs.example.test/{ident}",
            is_canonical=True,
        )
        async with sessions() as db_session:
            db_session.add_all([job, source])
            await db_session.commit()
        return job

    return add
