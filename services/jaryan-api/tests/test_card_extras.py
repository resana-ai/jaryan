"""Files on a card, searches to keep, a sentence as filters, the way to Separ, and why a posting needs care."""

import pytest
from jaryan_common.models import CardFile, OfferHandover
from jaryan_testkit import auth
from sqlalchemy import func, select, update

ME, OTHER = auth("usr_a"), auth("usr_b")
PDF = ("رزومه.pdf", b"%PDF-1.7 synthetic", "application/pdf")


async def card_of(api, **fields):
    made = await api.post("/v1/me/tracker", json={"title": "طراح محصول", "company_name": "آوند", **fields}, headers=ME)
    return made.json()["id"]


async def test_a_file_is_scanned_kept_opened_and_removed(api, core):
    path = f"/v1/me/tracker/{await card_of(api)}/files"
    assert (await api.get(path, headers=ME)).json() == {"ready": True, "items": []}
    made = await api.post(path, files={"file": PDF}, headers=ME)
    assert made.status_code == 201, made.text
    file = made.json()
    assert (file["name"], file["size"]) == ("رزومه.pdf", 18)
    link = f"{path}/{file['id']}"
    assert "/content/fil_" in (await api.get(f"{link}/link", headers=ME)).json()["url"]
    assert (await api.get(f"{link}/link", headers=OTHER)).status_code == 404
    assert (await api.delete(link, headers=OTHER)).status_code == 404
    assert (await api.delete(link, headers=ME)).status_code == 204
    assert core.files == set() and (await api.get(path, headers=ME)).json()["items"] == []


async def test_infected_unscanned_and_unfit_files_leave_nothing_behind(api, core, session):
    path = f"/v1/me/tracker/{await card_of(api)}/files"
    for scan, status in (("infected", 422), ("pending", 503)):
        core.scan = scan
        assert (await api.post(path, files={"file": PDF}, headers=ME)).status_code == status
    bad = ("run.sh", b"#!/bin/sh", "application/x-sh")
    assert (await api.post(path, files={"file": bad}, headers=ME)).status_code == 422
    assert core.files == set() and await session.scalar(select(func.count()).select_from(CardFile)) == 0


async def test_files_are_off_while_core_has_not_allowed_them(api, core):
    core.scopes = "jaryan.jobs:read"
    path = f"/v1/me/tracker/{await card_of(api)}/files"
    assert (await api.get(path, headers=ME)).json()["ready"] is False
    refused = await api.post(path, files={"file": PDF}, headers=ME)
    assert refused.status_code == 503 and refused.json()["type"].endswith("files-off")


async def test_erasure_takes_the_files_out_of_core_first(api, core, session):
    path = f"/v1/me/tracker/{await card_of(api)}/files"
    await api.post(path, files={"file": PDF}, headers=ME)
    core.down = True
    assert (await api.delete("/v1/me", headers=ME)).status_code == 503
    assert await session.scalar(select(func.count()).select_from(CardFile)) == 1
    core.down = False
    assert (await api.delete("/v1/me", headers=ME)).status_code == 204
    assert core.files == set()


async def test_searches_are_kept_by_name_for_their_owner(api):
    filters = {"location_city": ["تهران"], "remote_mode": ["remote"]}
    body = {"name": "طراحی در تهران", "query": "طراح", "filters": filters}
    made = await api.post("/v1/me/searches", json=body, headers=ME)
    assert made.status_code == 201 and made.json()["filters"] == filters
    assert (await api.post("/v1/me/searches", json=body, headers=ME)).status_code == 409
    assert [s["name"] for s in (await api.get("/v1/me/searches", headers=ME)).json()] == ["طراحی در تهران"]
    assert (await api.get("/v1/me/searches", headers=OTHER)).json() == []
    path = f"/v1/me/searches/{made.json()['id']}"
    assert (await api.delete(path, headers=OTHER)).status_code == 404
    assert (await api.delete(path, headers=ME)).status_code == 204


SENTENCES = [
    (
        "دنبال کار برنامه‌نویس پایتون در اصفهان می‌گردم، دورکاری، بالای ۵۰ میلیون تومان، این هفته",
        "برنامه نویس",
        {
            "skills": ["Python"],
            "location_city": ["اصفهان"],
            "remote_mode": ["remote"],
            "salary_min": 500_000_000,
            "posted_within": "7d",
        },
    ),
    (
        "طراح محصول ارشد تمام‌وقت در تهران یا کرج",
        "طراح محصول",
        {"seniority_level": ["senior"], "employment_type": ["full_time"], "location_city": ["تهران", "کرج"]},
    ),
    (
        "junior Go developer job, hybrid, last week",
        "developer",
        {"skills": ["Go"], "seniority_level": ["junior"], "remote_mode": ["hybrid"], "posted_within": "7d"},
    ),
    ("حسابدار", "حسابدار", {}),
    ("حسابدار با حقوق ۴۰ تا ۵۰ میلیون", "حسابدار", {"salary_min": 400_000_000}),
]


@pytest.mark.parametrize(("text", "query", "filters"), SENTENCES)
async def test_a_sentence_becomes_words_and_filters(api, text, query, filters):
    found = (await api.post("/v1/jobs/read-sentence", json={"text": text})).json()
    assert found["query"] == query
    assert {k: v for k, v in found["filters"].items() if v} == filters
    assert found["skipped"] == []


async def test_what_no_filter_fits_is_said_and_not_searched_for(api):
    found = (await api.post("/v1/jobs/read-sentence", json={"text": "طراح به جز گرافیست، زیر ۳۰ میلیون"})).json()
    assert found["query"] == "طراح" and found["filters"]["salary_min"] is None
    assert [part.split()[0] for part in found["skipped"]] == ["به", "زیر"]


async def test_an_offer_goes_to_separ_by_id_and_only_its_owner_reads_it(api, add_job, session):
    job = await add_job("طراح محصول", location_city="تهران", company="آوند" * 50)
    card = await card_of(api, job_id=str(job.id))
    path = f"/v1/me/tracker/{card}/offer-handover"
    assert (await api.post(path, headers=ME)).status_code == 422  # not an offer yet
    await api.patch(f"/v1/me/tracker/{card}", json={"stage": "offer"}, headers=ME)
    made = (await api.post(path, headers=ME)).json()
    read = f"/v1/offer-handovers/{made['id']}"
    offer = (await api.get(read, headers=auth("usr_a", agent="separ-web"))).json()["offer"]
    assert (offer["job_title"], offer["city"], len(offer["company"])) == ("طراح محصول", "تهران", 120)
    assert offer["monthly_gross_irr"] is None and offer["answer_by"] is None
    assert (await api.get(read)).status_code == 401
    assert (await api.get(read, headers=OTHER)).status_code == 404
    await session.execute(update(OfferHandover).values(expires_at=OfferHandover.created_at))
    await session.commit()
    assert (await api.get(read, headers=ME)).status_code == 404


async def test_a_posting_says_which_words_need_care(api, add_job):
    job = await add_job("تایپ", description="پیش از شروع، تصویر کارت ملی را بفرستید.")
    warned = (await api.get(f"/v1/jobs/{job.id}")).json()["warnings"]
    assert warned == [{"rule": "identity_papers", "quote": "تصویر کارت ملی"}]
