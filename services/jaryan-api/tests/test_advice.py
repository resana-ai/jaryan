"""Next steps by rule: the reason is a date of the person's own row, and "not useful" is remembered."""

from datetime import timedelta

from jaryan_common.clock import utcnow
from jaryan_testkit import auth

ME, OTHER = auth("usr_a"), auth("usr_b")


async def card_of(api, title, **fields):
    answer = await api.post("/v1/me/tracker", json={"title": title, **fields}, headers=ME)
    assert answer.status_code == 201, answer.text
    return answer.json()


async def advice(api, query="", who=ME):
    return (await api.get(f"/v1/me/advice{query}", headers=who)).json()


async def test_the_most_pressing_step_comes_first_and_one_card_gives_one(api):
    now = utcnow()
    at = lambda **more: (now + timedelta(**more)).isoformat() + "Z"  # noqa: E731
    old = (now - timedelta(days=20)).date().isoformat()
    silent = await card_of(api, "حسابدار", stage="applied", applied_at=old)
    interview = await card_of(api, "طراح", stage="interview", applied_at=old, interview_at=at(days=2))
    await card_of(api, "مدیر", stage="offer", next_action_at=at(days=1))
    await card_of(api, "نویسنده", stage="applied", next_action_at=at(days=30))
    await card_of(api, "رد شده", stage="rejected", applied_at=old)
    found = await advice(api)
    assert [(a["kind"], a["title"]) for a in found] == [
        ("interview_soon", "طراح"),
        ("offer_answer", "مدیر"),
        ("no_answer", "حسابدار"),
    ]
    assert found[2]["at"].startswith(old)
    assert [a["card_id"] for a in await advice(api, f"?card_id={silent['id']}")] == [silent["id"]]
    assert await advice(api, f"?card_id={interview['id']}", OTHER) == []
    assert await advice(api, who=OTHER) == []


async def test_not_useful_is_remembered_until_the_date_changes(api):
    now = utcnow()
    card = await card_of(api, "طراح", stage="interview", interview_at=(now + timedelta(days=2)).isoformat() + "Z")
    (first,) = await advice(api)
    assert (await api.post("/v1/me/advice/hidden", json={"key": first["key"]}, headers=ME)).status_code == 204
    await api.post("/v1/me/advice/hidden", json={"key": first["key"]}, headers=ME)
    assert await advice(api) == []
    moved = {"interview_at": (now + timedelta(days=3)).isoformat() + "Z"}
    await api.patch(f"/v1/me/tracker/{card['id']}", json=moved, headers=ME)
    assert [a["kind"] for a in await advice(api)] == ["interview_soon"]


async def test_a_kept_search_without_any_alert_is_worth_one(api):
    await api.post("/v1/me/searches", json={"name": "پایتون", "query": "پایتون", "filters": {}}, headers=ME)
    assert [(a["kind"], a["title"]) for a in await advice(api)] == [("search_alert", "پایتون")]
    await api.post("/v1/alerts", json={"query": "پایتون", "frequency": "daily", "channels": ["in_app"]}, headers=ME)
    assert await advice(api) == []


async def test_the_report_counts_what_came_of_each_application(api, add_job):
    job = await add_job()
    first = (await api.post("/v1/me/tracker", json={"job_id": str(job.id), "stage": "applied"}, headers=ME)).json()
    path = f"/v1/me/tracker/{first['id']}"
    for stage in ("interview", "rejected"):  # an interview that ended in a refusal is still an interview
        await api.patch(path, json={"stage": stage}, headers=ME)
    await api.delete(path, headers=ME)
    await card_of(api, "طراح", stage="applied", applied_at="2026-12-01", resume_version="نسخهٔ دو")
    await card_of(api, "حسابدار", stage="offer", applied_at="2026-12-04", resume_version="نسخهٔ دو")
    await card_of(api, "فقط ذخیره")
    report = (await api.get("/v1/me/tracker-report", headers=ME)).json()
    assert report["total"] == {"name": None, "applied": 3, "replied": 2, "interviews": 1, "offers": 1}
    assert report["by_resume"][0] == {"name": "نسخهٔ دو", "applied": 2, "replied": 1, "interviews": 0, "offers": 1}
    assert {row["name"] is None for row in report["by_source"]} == {True, False}
    assert "2026-11-28" in [row["name"] for row in report["by_week"]]  # a Saturday
    empty = (await api.get("/v1/me/tracker-report", headers=OTHER)).json()
    assert empty["total"]["applied"] == 0 and empty["by_week"] == []
