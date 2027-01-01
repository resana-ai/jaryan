"""The application date is a local calendar day, including when a card is moved without a date."""

from datetime import datetime
from uuid import UUID

import pytest
from jaryan_common.models import TrackerItem
from jaryan_testkit import auth

from app.services import tracker

ME = auth("usr_a")
CARDS = "/v1/me/tracker"


@pytest.mark.parametrize(
    ("zone", "instant", "expected"),
    [
        (None, "2027-12-31T20:29:59", "2027-12-31"),
        (None, "2027-12-31T20:30:00", "2028-01-01"),
        ("UTC", "2027-12-31T20:30:00", "2027-12-31"),
        ("Europe/Berlin", "2027-06-30T22:30:00", "2027-07-01"),
        ("Europe/Berlin", "2027-12-31T22:30:00", "2027-12-31"),
    ],
)
async def test_create_applied_card_uses_the_account_day(api, monkeypatch, zone, instant, expected):
    monkeypatch.setattr(tracker, "utcnow", lambda: datetime.fromisoformat(instant))
    if zone:
        changed = await api.patch("/v1/settings", headers=ME, json={"timezone": zone})
        assert changed.status_code == 200
    created = await api.post(CARDS, headers=ME, json={"title": "طراح محصول", "stage": "applied"})
    assert created.status_code == 201
    card = created.json()
    assert card["applied_at"] == expected
    reopened = await api.get(f"{CARDS}/{card['id']}", headers=ME)
    assert reopened.json()["applied_at"] == expected


@pytest.mark.parametrize("chosen", [None, "2027-12-28"])
async def test_moving_and_editing_an_application_keeps_the_chosen_day(api, monkeypatch, chosen):
    monkeypatch.setattr(tracker, "utcnow", lambda: datetime(2027, 12, 31, 22))
    created = await api.post(CARDS, headers=ME, json={"title": "Copy editor", "applied_at": chosen})
    assert created.status_code == 201
    path = f"{CARDS}/{created.json()['id']}"
    moved = await api.patch(path, headers=ME, json={"stage": "applied", "version": created.json()["version"]})
    assert moved.status_code == 200
    expected = chosen or "2028-01-01"
    assert moved.json()["applied_at"] == expected
    monkeypatch.setattr(tracker, "utcnow", lambda: datetime(2028, 1, 4, 11))
    saved = await api.patch(path, headers=ME, json={"notes": "Follow up", "version": moved.json()["version"]})
    assert saved.status_code == 200
    assert (await api.get(path, headers=ME)).json()["applied_at"] == expected


async def test_automatic_advancement_records_the_same_day_once(api, session, monkeypatch):
    monkeypatch.setattr(tracker, "utcnow", lambda: datetime(2027, 12, 31, 22))
    created = await api.post(CARDS, headers=ME, json={"title": "Copy editor"})
    assert created.status_code == 201
    key = UUID(created.json()["id"])
    card = await session.get_one(TrackerItem, key, with_for_update=True)
    assert await tracker.advance(session, card, "applied", actor="core")
    monkeypatch.setattr(tracker, "utcnow", lambda: datetime(2028, 1, 4, 11))
    assert not await tracker.advance(session, card, "applied", actor="core")
    assert await tracker.advance(session, card, "interview", actor="core")
    await session.commit()
    assert (await api.get(f"{CARDS}/{key}", headers=ME)).json()["applied_at"] == "2028-01-01"
