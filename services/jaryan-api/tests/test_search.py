"""Search over 130 jobs: the whole stock, every spelling, filters together, and the same answer for the assistant."""

from datetime import timedelta
from time import perf_counter

import pytest
from jaryan_common.clock import utcnow
from jaryan_common.matching import JobFilters, job_matches
from jaryan_common.models import CanonicalJob
from sqlalchemy import text
from test_mcp import mcp  # noqa: F401 - a fixture

TITLE = "كارشناس برنامه‌نويسي آگهي ۱۲۳"


@pytest.fixture
async def stock(add_job):
    """The rare job is the oldest one, so it stands on the last page."""
    old = utcnow() - timedelta(days=20)
    for n in range(129):
        await add_job(
            f"Python Developer {n}",
            company=f"Example {n}",
            salary_min=(n + 1) * 10_000_000,
            remote_mode="remote" if n % 2 else "onsite",
        )
    return await add_job(TITLE, company="شرکت آبي", location_city="اصفهان", published_at=old)


async def found(api, **asked):
    answer = await api.get("/v1/jobs", params=asked)
    assert answer.status_code == 200, answer.text
    body = answer.json()
    return body["total"], [job["id"] for job in body["jobs"]]


SPELLINGS = [
    "برنامه‌نویسی",
    "برنامه نویسی",
    "برنامهنویسی",
    "نویس",
    "اگهی 123",
    "آگهی ۱۲۳",
    "كارشناس",
    "آبی اصفهان",
    "ابي",
]


@pytest.mark.parametrize("words", SPELLINGS)
async def test_a_job_of_the_last_page_is_found_in_every_spelling(api, stock, words):
    assert await found(api, q=words) == (1, [str(stock.id)])
    assert job_matches(stock, words, JobFilters())  # an alert decides the same


async def test_filters_find_every_spelling_too(api, stock):
    for asked in (
        {"company": "آبی"},
        {"company": "ابي"},
        {"location_city": "اصفهان"},
        {"q": "آبی", "sort": "date_asc"},
    ):
        assert await found(api, **asked) == (1, [str(stock.id)]), asked


async def test_filters_together_over_all_pages(api, stock):
    asked = {"q": "PYTHON developer", "remote_mode": "remote", "salary_min": 1_000_000_000, "sort": "salary_desc"}
    total, first = await found(api, **asked, page_size=10)
    _, second = await found(api, **asked, page_size=10, page=2)
    assert (total, len(first), len(second), len({*first, *second})) == (15, 10, 5, 15)
    every = [id_ for page in (1, 2) for id_ in (await found(api, page=page, page_size=100))[1]]
    assert len(set(every)) == 130


async def test_signs_find_nothing_and_break_nothing(api, stock):
    for signs in ("%", "'; --", "(*)", "\\", "c++"):
        assert await found(api, q=signs) == (0, []), signs
        assert not job_matches(stock, signs, JobFilters())


async def test_ten_thousand_jobs_are_searched_in_under_a_second(api, stock, sessions):
    """The rows are copied in the database, so that only the search is measured."""
    async with sessions() as db:
        columns = [c.name for c in CanonicalJob.__table__.columns if c.name not in ("id", "search_text", "title")]
        names = ", ".join(columns)
        await db.execute(
            text(
                f"INSERT INTO canonical_jobs (id, search_text, title, {names}) "
                f"SELECT gen_random_uuid(), 'filler ' || md5(n::text), 'Filler ' || n, {names} "
                "FROM canonical_jobs, generate_series(1, 10000) n WHERE canonical_jobs.id = :id"
            ),
            {"id": stock.id},
        )
        await db.commit()
        # what autovacuum does in the background: new entries leave the waiting list of the index
        await db.execute(text("SELECT gin_clean_pending_list('ix_canonical_jobs_search_text'::regclass)"))
        await db.execute(text("ANALYZE canonical_jobs"))
        plan = "\n".join(
            (
                await db.execute(text("EXPLAIN SELECT id FROM canonical_jobs WHERE search_text LIKE '%برنامه%'"))
            ).scalars()
        )
    assert "ix_canonical_jobs_search_text" in plan
    start = perf_counter()
    assert await found(api, q="برنامه نویسی") == (1, [str(stock.id)])
    assert perf_counter() - start < 1
    start = perf_counter()
    assert (await found(api, q="filler", sort="salary_desc", page=400))[0] == 10_000
    assert perf_counter() - start < 1


async def test_the_assistant_finds_the_same(mcp, stock):  # noqa: F811
    failed, said = await mcp("search_jobs", {"q": "برنامه نويسي"})
    assert not failed
    assert (said["total"], [job["job_id"] for job in said["items"]]) == (1, [str(stock.id)])
