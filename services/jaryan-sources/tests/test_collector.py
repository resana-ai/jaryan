"""Reading sources. Every feed here is made up and served from memory."""

import json
from datetime import datetime
from types import SimpleNamespace

import httpx
import pytest
from botocore.exceptions import EndpointConnectionError
from jaryan_common.models import CanonicalJob, JobSource, OutboxEvent, RawPosting, Source
from sqlalchemy import select

from app import collector
from app.collector import collect_due
from app.connectors import SourceError, http, plain, telegram
from app.connectors.feeds import parse_greenhouse, parse_xml
from app.storage.s3 import S3StorageConnector, StorageConfig, StorageError

RSS = """<?xml version="1.0"?><rss version="2.0" xmlns:job="https://jobs.example.test/ns"
  xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>
<title>Example</title>
<item><title>Python &amp; Django</title><link>/jobs/1</link><guid>job-1</guid><job:company>Example Co</job:company>
<job:location>Tehran</job:location><pubDate>Mon, 05 Oct 2026 10:00:00 +0330</pubDate>
<content:encoded><![CDATA[<p>Hello</p><script>alert(1)</script><ul><li>One</li></ul>]]></content:encoded></item>
<item><title>No date</title><link>https://example.example.test/jobs/2</link></item>
<item><title>Bad link</title><link>javascript:alert(1)</link></item>
<item><title></title><link>/jobs/4</link></item>
</channel></rss>"""
ATOM = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>tag:1</id><title>Designer</title>
<link rel="alternate" href="https://a.test/1"/><author><name>Studio</name></author>
<published>2026-10-05T10:00:00Z</published><summary type="html">&lt;b&gt;Draw&lt;/b&gt;</summary></entry></feed>"""
FEED = "https://example.example.test/feed"


def board(*ids):
    return json.dumps(
        {
            "jobs": [
                {
                    "id": i,
                    "title": f"Job {i}",
                    "absolute_url": f"https://b.test/{i}",
                    "content": "&lt;p&gt;Hi&lt;/p&gt;",
                }
                for i in ids
            ]
        }
    ).encode()


def test_rss():
    first, second = parse_xml(RSS.encode(), FEED).postings
    assert (first.external_id, first.url, first.title) == (
        "job-1",
        "https://example.example.test/jobs/1",
        "Python & Django",
    )
    assert (first.company, first.location) == ("Example Co", "Tehran")
    assert first.published_at == datetime(2026, 10, 5, 6, 30)
    assert first.description == "Hello\n\n- One" and "alert" not in first.description
    assert second.published_at is None and second.company is None


def test_atom():
    [entry] = parse_xml(ATOM.encode(), FEED).postings
    assert (entry.title, entry.company, entry.description, entry.url) == (
        "Designer",
        "Studio",
        "Draw",
        "https://a.test/1",
    )


def test_greenhouse():
    batch = parse_greenhouse(board(1, 2), FEED)
    assert batch.complete and [p.external_id for p in batch.postings] == ["1", "2"]
    assert batch.postings[0].description == "Hi" and batch.postings[0].company is None


@pytest.mark.parametrize(
    "body",
    [
        b"<html><body>login</body></html>",
        b"not xml",
        b'<!DOCTYPE x [<!ENTITY a "b">]><rss><channel>&a;</channel></rss>',
    ],
)
def test_what_is_not_a_feed_is_an_error(body):
    with pytest.raises(SourceError):
        parse_xml(body, FEED)
    with pytest.raises(SourceError):
        parse_greenhouse(body, FEED)


def test_plain_text_keeps_no_markup():
    assert plain("<p>a</p><p>b &amp; c</p>") == "a\n\nb & c"
    assert plain("a < b") == "a < b"
    assert plain(None) == ""


def test_telegram_messages():
    date = datetime.fromisoformat("2026-10-05T10:00:00+00:00")
    read = telegram.to_posting("jobs_test", 7, "#استخدام\n📌 برنامه‌نویس پایتون\nشرکت: نمونه", date)
    assert (read.url, read.title) == ("https://t.me/jobs_test/7", "برنامه‌نویس پایتون")
    assert telegram.to_posting("jobs_test", 8, "Python 3.15 is out", date) is None
    assert telegram.to_posting("jobs_test", 9, None, date) is None


async def rows(sessions):
    async with sessions() as s:
        return (await s.execute(select(RawPosting).order_by(RawPosting.external_id))).scalars().all()


async def due(sessions):
    async with sessions() as s:
        for source in (await s.execute(select(Source))).scalars():
            source.last_fetched_at = None
        await s.commit()
    return await collect_due(sessions)


async def test_a_feed_is_stored_once_and_changes_are_noticed(sessions, add_source, web):
    await add_source()
    web[FEED] = RSS
    assert await collect_due(sessions) == 1
    assert await collect_due(sessions) == 0  # not due again yet
    assert [(r.title, r.status) for r in await rows(sessions)] == [
        ("No date", "pending"),
        ("Python & Django", "pending"),
    ]
    async with sessions() as s:
        for raw in (await s.execute(select(RawPosting))).scalars():
            raw.status = "done"
        await s.commit()
    web[FEED] = RSS.replace("Hello", "Hello again")
    await due(sessions)
    assert [r.status for r in await rows(sessions)] == ["done", "pending"]


async def test_errors_are_shown_and_store_nothing(sessions, session, add_source, web):
    source = await add_source()
    for answer, words in ((500, "answered 500"), (b"<html/>", "RSS or Atom")):
        web[FEED] = answer
        await due(sessions)
        await session.refresh(source)
        assert words in source.last_error
    web[FEED] = RSS
    await due(sessions)
    await session.refresh(source)
    assert source.last_error is None


async def test_a_source_without_permission_is_never_asked(sessions, session, add_source, web):
    asked = []
    web[FEED] = lambda request: asked.append(request) or httpx.Response(200, content=RSS)
    source = await add_source(policy={"allowed_access_modes": []})
    await collect_due(sessions)
    await session.refresh(source)
    assert asked == [] and "not permitted" in source.last_error


async def test_robots_txt_is_obeyed(sessions, add_source, web):
    await add_source(access_mode="robots_crawl", policy={"robots_allowed": True})
    robots = "https://example.example.test/robots.txt"
    web[FEED] = RSS
    for answer in (b"User-agent: *\nDisallow: /feed", 500):
        web[robots] = answer
        await due(sessions)
        assert await rows(sessions) == []
    web[robots] = 404
    await due(sessions)
    assert len(await rows(sessions)) == 2


async def test_addresses_inside_the_network_are_refused(web):
    for url in ("https://inside.example.test/", "http://example.example.test/", "https://example.example.test:8443/"):
        with pytest.raises(SourceError):
            await http.get(url)
    web["https://example.example.test/hop"] = httpx.Response(302, headers={"location": "https://inside.example.test/"})
    with pytest.raises(SourceError, match="public"):
        await http.get("https://example.example.test/hop")
    web["https://example.example.test/big"] = b"x" * 100
    with pytest.raises(SourceError, match="large"):
        await http.get("https://example.example.test/big", max_bytes=50)


async def test_a_job_the_board_took_down_is_closed(sessions, session, add_source, add_job, web):
    source = await add_source(kind="greenhouse")
    web[FEED] = board(1, 2)
    await due(sessions)
    job = await add_job("Job 1")
    raw = (await session.execute(select(RawPosting).where(RawPosting.external_id == "1"))).scalar_one()
    stored = (await session.execute(select(CanonicalJob))).scalar_one()
    link = (await session.execute(select(JobSource))).scalar_one()
    link.raw_posting_id, link.source_id = raw.id, source.id
    await session.commit()
    web[FEED] = board(2)
    await due(sessions)
    await session.refresh(stored)
    assert stored.id == job.id and (stored.status, stored.closed_reason) == ("closed", "source_removed")
    assert [r.external_id for r in await rows(sessions)] == ["2"]
    assert (await session.execute(select(OutboxEvent.event_type))).scalars().all() == ["jaryan.job.closed"]
    web[FEED] = 503  # an outage takes nothing down
    await due(sessions)
    assert len(await rows(sessions)) == 1


async def test_a_channel_without_credentials_says_so(sessions, session, add_source, monkeypatch):
    fields = {"kind": "telegram", "access_mode": "mtproto_public", "channel_handle": "jobs_test"}
    source = await add_source("channel", **fields)
    await collect_due(sessions)
    await session.refresh(source)
    assert "TELEGRAM_API_ID" in source.last_error


async def test_a_channel_is_read(sessions, add_source, monkeypatch):
    class Client:
        async def connect(self): ...
        async def disconnect(self): ...
        async def is_user_authorized(self):
            return True

        async def iter_messages(self, handle, limit):
            assert handle == "jobs_test"
            date = datetime.fromisoformat("2026-10-05T10:00:00+00:00")
            yield SimpleNamespace(id=5, message="استخدام طراح\nتهران", date=date)
            yield SimpleNamespace(id=6, message="سلام", date=date)

    monkeypatch.setattr(telegram, "client", Client)
    await add_source("channel", kind="telegram", access_mode="mtproto_public", channel_handle="jobs_test")
    await collect_due(sessions)
    [raw] = await rows(sessions)
    assert raw.url == "https://t.me/jobs_test/5"


# snapshots --------------------------------------------------------------------------


class Bucket:
    """boto3's S3 client, as far as it is used."""

    def __init__(self):
        self.objects, self.lifecycle, self.down = {}, None, False

    def put_object(self, *, Bucket, Key, Body, ContentType, Metadata):  # noqa: N803
        if self.down:
            raise EndpointConnectionError(endpoint_url="http://s3.test")
        assert all(v.isascii() for v in Metadata.values())
        self.objects[Key] = Body

    def put_bucket_lifecycle_configuration(self, *, Bucket, LifecycleConfiguration):  # noqa: N803
        self.lifecycle = LifecycleConfiguration

    def list_objects_v2(self, *, Bucket, Prefix):  # noqa: N803
        return {"Contents": [{"Key": k} for k in self.objects if k.startswith(Prefix)]}

    def delete_objects(self, *, Bucket, Delete):  # noqa: N803
        for item in Delete["Objects"]:
            del self.objects[item["Key"]]
        return {}


@pytest.fixture
def storage(monkeypatch):
    config = StorageConfig(endpoint_url="http://s3.test", access_key_id="x", secret_access_key="x", bucket_name="b")  # noqa: S106
    made = S3StorageConnector(config, Bucket())
    monkeypatch.setattr(collector, "get_storage", lambda: made)
    return made


async def test_snapshots_are_kept_90_days_and_deleted_on_request(storage):
    kept = await storage.store_snapshot("one", "https://نمونه.test/1", {"title": "طراح"}, "abc")
    await storage.store_snapshot("one-more", "https://x.test", {}, "def")
    assert kept.metadata["retention-days"] == "90"
    assert json.loads(storage.client.objects[kept.key])["data"] == {"title": "طراح"}
    await storage.ensure_retention()
    assert storage.client.lifecycle["Rules"][0]["Expiration"] == {"Days": 90}
    assert await storage.delete_source("one") == 1
    assert len(storage.client.objects) == 1


async def test_a_posting_survives_a_broken_bucket(sessions, add_source, web, storage):
    await add_source()
    web[FEED] = RSS
    storage.client.down = True
    with pytest.raises(StorageError):
        await storage.store_snapshot("one", "https://x.test", {}, "abc")
    await collect_due(sessions)
    assert [r.snapshot_key for r in await rows(sessions)] == [None, None]
    storage.client.down = False
    web[FEED] = RSS.replace("Hello", "Hello again")
    await due(sessions)
    assert [bool(r.snapshot_key) for r in await rows(sessions)] == [False, True]
