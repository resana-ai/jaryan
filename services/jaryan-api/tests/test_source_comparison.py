"""Compare only the raw evidence that belongs to each normalized posting."""

from datetime import timedelta

from jaryan_common.clock import utcnow
from jaryan_common.models import JobSource, RawPosting, Source, SourcePolicy
from sqlalchemy import select


async def test_compare_pay_place_and_revisions_and_open_the_chosen_source(api, add_job, session):
    job = await add_job(salary_min=999_000_000)
    original = (await session.scalars(select(JobSource).where(JobSource.canonical_job_id == job.id))).one()
    for i, (name, place, pay) in enumerate([("alpha", "تهران، ونک", "۲۵ تا ۳۰"), ("beta", "تهران، آزادی", "۳۵ تا ۴۰")]):
        site = Source(slug=name, name=name, kind="rss", access_mode="rss", url=f"https://{name}.test", status="active")
        site.policy = SourcePolicy(allowed_access_modes=["rss"], redistribution=True)
        session.add(site)
        await session.flush()
        raw = RawPosting(
            source_id=site.id,
            external_id="1",
            url=site.url + "/jobs/42",
            title=job.title,
            description=f"حقوق {pay} میلیون تومان. Private raw data",
            location=place,
            content_hash="x",
            processed_at=utcnow() - timedelta(days=i + 1),
            status="done",
        )
        session.add(raw)
        await session.flush()
        link = JobSource(canonical_job_id=job.id) if i else original
        link.source_id, link.raw_posting_id = site.id, raw.id
        link.source_name, link.source_slug, link.source_url = name, name, raw.url
        session.add(link)
    await session.commit()
    url = f"/v1/jobs/{job.id}"
    response = await api.get(url)
    assert response.status_code == 200
    a, b = response.json()["sources"]
    assert "Private raw data" not in response.text
    assert (a["location"], a["salary_min_irr"], a["salary_max_irr"]) == ("تهران، ونک", 250_000_000, 300_000_000)
    assert (b["location"], b["salary_min_irr"], b["salary_max_irr"]) == ("تهران، آزادی", 350_000_000, 400_000_000)
    assert a["processed_at"] > b["processed_at"]
    for item in (a, b):
        link = await api.get(url + "/out?source_id=" + item["id"], follow_redirects=False)
        assert link.headers["location"] == item["source_url"]
    original.raw_posting_id = raw.id
    await session.commit()
    hidden, kept = (await api.get(url)).json()["sources"]
    assert hidden["location"] is None and kept["location"] == b["location"]
    site.policy.redistribution = False
    await session.commit()
    assert (await api.get(url)).json()["sources"][1]["salary_min_irr"] is None
