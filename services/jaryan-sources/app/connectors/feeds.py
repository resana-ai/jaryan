"""RSS, Atom and Greenhouse job boards."""

import hashlib
import json
from collections.abc import Callable
from datetime import datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin, urlsplit
from xml.etree.ElementTree import Element, ParseError

from defusedxml.common import DefusedXmlException
from defusedxml.ElementTree import fromstring

from app.connectors import Batch, Posting, SourceError, plain, utc


def _date(text: str | None) -> datetime | None:
    if not text:
        return None
    for parse in (datetime.fromisoformat, parsedate_to_datetime):
        try:
            return utc(parse(text.strip()))
        except (ValueError, TypeError):
            continue
    return None


def _local(tag: object) -> str:
    return str(tag).rsplit("}", 1)[-1].lower()


def _text(node: Element, *names: str) -> str | None:
    """The first child with one of these names, in whatever namespace the feed put it."""
    for name in names:
        for child in node:
            if _local(child.tag) == name and (value := "".join(child.itertext()).strip()):
                return value
    return None


def _external_id(value: str) -> str:
    return value if len(value) <= 255 else hashlib.sha256(value.encode()).hexdigest()


def _link(base: str, value: str | None) -> str | None:
    if not value:
        return None
    url = urljoin(base, value.strip())
    return url if urlsplit(url).scheme in ("http", "https") and len(url) <= 1000 else None


def _posting(base: str, *, link: str | None, ident: str | None, title: str | None, **fields: object) -> Posting | None:
    url, name = _link(base, link), plain(title)
    if not url or not name:
        return None
    return Posting(external_id=_external_id(ident or url), url=url, title=" ".join(name.split())[:500], **fields)  # type: ignore[arg-type]


def parse_xml(body: bytes, base: str) -> Batch:
    try:
        root = fromstring(body)
    except (ParseError, DefusedXmlException, ValueError) as exc:
        raise SourceError(f"the feed is not valid XML: {type(exc).__name__}") from exc
    found: list[Posting | None] = []
    if _local(root.tag) == "feed":
        for entry in (n for n in root if _local(n.tag) == "entry"):
            links = [n for n in entry if _local(n.tag) == "link" and n.get("rel", "alternate") == "alternate"]
            author = next((n for n in entry if _local(n.tag) == "author"), None)
            found.append(
                _posting(
                    base,
                    link=links[0].get("href") if links else None,
                    ident=_text(entry, "id"),
                    title=_text(entry, "title"),
                    description=plain(_text(entry, "content", "summary")),
                    company=_text(entry, "company") or (_text(author, "name") if author is not None else None),
                    location=_text(entry, "location"),
                    published_at=_date(_text(entry, "published")),
                )
            )
    elif _local(root.tag) in ("rss", "rdf"):
        for item in (n for n in root.iter() if _local(n.tag) == "item"):
            guid = _text(item, "guid")
            found.append(
                _posting(
                    base,
                    link=_text(item, "link") or guid,
                    ident=guid,
                    title=_text(item, "title"),
                    description=plain(_text(item, "encoded", "description")),
                    company=_text(item, "company", "employer"),
                    location=_text(item, "location", "city"),
                    published_at=_date(_text(item, "pubdate", "date")),
                )
            )
    else:
        raise SourceError("the address does not hold an RSS or Atom feed")
    return Batch([p for p in found if p])


def parse_greenhouse(body: bytes, base: str) -> Batch:
    """The answer of ``boards-api.greenhouse.io/v1/boards/<board>/jobs?content=true``: every open job."""
    try:
        jobs = json.loads(body)["jobs"]
        if not isinstance(jobs, list):
            raise TypeError
    except (ValueError, KeyError, TypeError) as exc:
        raise SourceError("the address does not hold a Greenhouse job board") from exc
    found = [
        _posting(
            base,
            link=job.get("absolute_url"),
            ident=str(job["id"]) if job.get("id") is not None else None,
            title=job.get("title"),
            description=plain(plain(job.get("content"))),  # Greenhouse escapes its HTML once more
            company=job.get("company_name"),
            location=(job.get("location") or {}).get("name"),
            published_at=_date(job.get("first_published")),
        )
        for job in jobs
        if isinstance(job, dict)
    ]
    return Batch([p for p in found if p], complete=True)


PARSERS: dict[str, Callable[[bytes, str], Batch]] = {
    "rss": parse_xml,
    "atom": parse_xml,
    "greenhouse": parse_greenhouse,
}
