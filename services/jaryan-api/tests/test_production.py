"""Production refuses development settings, and no request may be larger than a card's file."""

import httpx
import pytest
from fastapi import FastAPI, Request
from jaryan_common import production
from jaryan_common.limits import Limits
from jaryan_common.models import RateCount, TrackerItem
from jaryan_testkit import auth
from sqlalchemy import select

from app.handlers.clickout import CLICK_RATE_LIMIT
from app.services import people

GOOD = {
    "ENVIRONMENT": "production",
    "DATABASE_URL": "postgresql://jaryan:a-long-made-up-one@db/jaryan",
    "CORE_API_URL": "http://core.core.svc:8080",
    "CORE_CLIENT_SECRET": "0123456789abcdef0123",
    "CORE_ISSUER": "https://core.example.test",
    "ALLOWED_ORIGINS": '["https://jaryan.example.test"]',
}


@pytest.mark.parametrize(
    ("change", "named"),
    [
        ({}, []),
        ({"DATABASE_URL": "postgresql://jaryan:jaryan@db/jaryan"}, ["DATABASE_URL"]),
        ({"DATABASE_URL": "postgresql://jaryan:password@db/jaryan"}, ["DATABASE_URL"]),
        ({"DATABASE_URL": ""}, ["DATABASE_URL"]),
        ({"CORE_CLIENT_SECRET": "jaryan-api-dev-secret"}, ["CORE_CLIENT_SECRET"]),
        ({"CORE_ISSUER": "http://localhost:8080"}, ["CORE_ISSUER"]),
        ({"LOG_LEVEL": "debug"}, ["LOG_LEVEL"]),
        ({"ENVIRONMENT": "development", "DATABASE_URL": ""}, []),
    ],
)
def test_production_names_what_is_not_fit(change, named):
    assert production.unfit(GOOD | change, core=True, public=("CORE_ISSUER",)) == named


def test_the_service_does_not_start_and_prints_no_value(monkeypatch):
    for name, value in (GOOD | {"CORE_CLIENT_SECRET": "jaryan-api-dev-secret", "ALLOWED_ORIGINS": '["*"]'}).items():
        monkeypatch.setenv(name, value)
    with pytest.raises(SystemExit) as stopped:
        production.check("ALLOWED_ORIGINS", "KAFKA_BOOTSTRAP", core=True)
    text = str(stopped.value)
    assert all(name in text for name in ("CORE_CLIENT_SECRET", "ALLOWED_ORIGINS", "KAFKA_BOOTSTRAP"))
    assert "dev-secret" not in text


async def test_a_request_over_the_limit_is_refused_with_and_without_its_length():
    app = FastAPI()

    @app.post("/")
    async def size(request: Request) -> int:
        return len(await request.body())

    async def parts():
        for _ in range(3):
            yield b"x" * 5

    transport = httpx.ASGITransport(app=Limits(app, max_body=10))
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as client:
        fine = await client.post("/", content=b"x" * 10)
        assert (fine.status_code, fine.text, fine.headers["x-content-type-options"]) == (200, "10", "nosniff")
        assert (await client.post("/", content=b"x" * 11)).status_code == 413
        assert (await client.post("/", content=parts())).status_code == 413


async def test_the_31st_click_in_a_minute_is_blocked_and_no_address_is_kept(api, add_job, session):
    job = await add_job()
    codes = [(await api.post(f"/v1/jobs/{job.id}/click", json={})).status_code for _ in range(CLICK_RATE_LIMIT + 1)]
    assert codes == [200] * CLICK_RATE_LIMIT + [429]
    (row,) = (await session.execute(select(RateCount))).scalars()
    assert (row.count, len(row.key)) == (CLICK_RATE_LIMIT + 1, 64)
    row.until = row.until.replace(year=2020)
    await session.commit()
    assert (await api.post(f"/v1/jobs/{job.id}/click", json={})).status_code == 200


async def test_a_long_board_comes_in_parts_with_its_whole_count(api, session):
    me = auth("usr_a")
    await api.get("/v1/me/tracker", headers=me)
    user = await people.user_by_core_id(session, "usr_a")
    settings = await people.settings_of(session, user)
    settings.tracker_cards_limit = None
    session.add_all(TrackerItem(user_id=user.id, title=f"card {n}", stage="saved", origin="manual") for n in range(7))
    await session.commit()
    first = (await api.get("/v1/me/tracker?limit=5", headers=me)).json()
    rest = (await api.get("/v1/me/tracker?limit=5&offset=5", headers=me)).json()
    assert (first["total"], len(first["items"]), len(rest["items"])) == (7, 5, 2)
    assert len({c["id"] for c in first["items"] + rest["items"]}) == 7
    assert (await api.get("/v1/me/tracker?limit=5000", headers=me)).status_code == 422


async def test_core_is_not_asked_again_and_again_while_it_is_away(api, core):
    me = auth("usr_a")
    core.down = True
    for title in ("a", "b"):
        assert (await api.post("/v1/me/tracker", json={"title": title}, headers=me)).status_code == 201
    asked = len(core.requests)
    await api.post("/v1/me/tracker", json={"title": "c"}, headers=me)
    assert len(core.requests) == asked
