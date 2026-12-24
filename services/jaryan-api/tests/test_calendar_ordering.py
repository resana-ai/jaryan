"""Keep a simultaneous revocation from missing a new calendar address."""

import asyncio

import pytest
from jaryan_common.core_auth import Principal
from jaryan_testkit import auth
from sqlalchemy import text

from app.handlers.feeds import new_feed

PATH = "/v1/me/calendar-feed"
WAITING = text(
    "SELECT EXISTS (SELECT 1 FROM pg_locks WHERE NOT granted AND pg_backend_pid() = ANY(pg_blocking_pids(pid)))"
)


@pytest.mark.parametrize("replace_existing", [False, True])
async def test_revoke_waits_for_the_same_person_only(api, sessions, replace_existing):
    # The user already exists even when the feed does not.
    assert (await api.get(PATH, headers=auth())).status_code == 200
    if replace_existing:
        assert (await api.post(PATH, headers=auth())).status_code == 201
    async with sessions() as db:
        issued = await new_feed(db, Principal("usr_a", scopes=frozenset({"jaryan.tracker:write"})), "en")
        revoke = asyncio.create_task(api.delete(PATH, headers=auth()))
        try:
            async with asyncio.timeout(4):
                while not revoke.done() and not await db.scalar(WAITING):
                    await asyncio.sleep(0.01)
                assert not revoke.done(), "revocation acknowledged before issuance finished"
                other = await api.post(PATH, headers=auth("usr_b"))
                assert other.status_code == 201
                assert not revoke.done()
        finally:
            await db.commit()
            result = await asyncio.wait_for(revoke, 4)
    assert result.status_code == 204
    first = issued.url.rsplit("/", 1)[1]
    second = other.json()["url"].rsplit("/", 1)[1]
    assert (await api.get(f"/v1/calendar-feeds/{first}")).status_code == 404
    assert (await api.get(f"/v1/calendar-feeds/{second}")).status_code == 200
