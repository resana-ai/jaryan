"""One posting that a person brings along, as text or as a link, read into fields for them to check.

What the text says is data: it is matched against rules and shown, never followed. Nothing is stored here.
"""

import json
import re
from typing import Any
from urllib.parse import urljoin, urlsplit

from jaryan_common.errors import Problem
from jaryan_common.extractor import AIJobExtractor
from jaryan_common.models import Source
from jaryan_common.scam_detection import warnings
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.connectors import SourceError, http, plain

MAX_PAGE = 2 * 1024 * 1024
MAX_HOPS = 4
_LD = re.compile(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", re.IGNORECASE | re.DOTALL)
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_LABEL = re.compile(r"^(?:عنوان(?: شغلی)?|موقعیت شغلی|job title|title|position)\s*[:：]\s*", re.IGNORECASE)
extractor = AIJobExtractor()


async def _left_jaryan(db: AsyncSession, host: str) -> bool:
    """The owner of this site took it out of Jaryan, so its pages are not read for anybody."""
    names = [host, host.removeprefix("www.")]
    query = select(Source.id).where(Source.domain.in_(names), Source.status == "opted_out").limit(1)
    return await db.scalar(query) is not None


async def fetch(db: AsyncSession, url: str) -> tuple[str, str]:
    """``(address, markup)``. Each hop must be public, allowed by the site's robots.txt and not opted out."""
    for _ in range(MAX_HOPS):
        try:
            if await _left_jaryan(db, urlsplit(url).hostname or "") or not await http.robots_allow(url):
                raise Problem(422, "page-forbidden")
            answer = await http.get(url, redirects=0, max_bytes=MAX_PAGE)
        except (SourceError, ValueError) as exc:
            raise Problem(422, "page-not-read", str(exc)) from exc
        if answer.is_redirect and answer.headers.get("location"):
            url = urljoin(url, answer.headers["location"])
            continue
        kind = answer.headers.get("content-type", "text/html").split(";")[0].strip().lower()
        if answer.status_code != 200 or kind not in ("text/html", "application/xhtml+xml"):
            raise Problem(422, "page-not-read", f"The page answered {answer.status_code}")
        return url, answer.text
    raise Problem(422, "page-not-read", "Too many redirects")


def _postings(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, list):
        return [found for item in value for found in _postings(item)]
    if not isinstance(value, dict):
        return []
    kinds = value.get("@type")
    if "JobPosting" in (kinds if isinstance(kinds, list) else [kinds]):
        return [value]
    return _postings(value.get("@graph"))


def _text(value: Any) -> str | None:
    if isinstance(value, dict):
        value = value.get("name")
    return plain(value).strip()[:500] or None if isinstance(value, str) else None


def structured(markup: str) -> dict[str, str | None] | None:
    """The posting that the site itself describes for machines (schema.org JobPosting), when there is exactly one."""
    found: list[dict[str, Any]] = []
    for block in _LD.findall(markup):
        try:
            found += _postings(json.loads(block, strict=False))
        except (ValueError, RecursionError):
            continue
    if len(found) != 1:
        return None
    posting = found[0]
    place = posting.get("jobLocation")
    place = place[0] if isinstance(place, list) and place else place
    address = place.get("address") if isinstance(place, dict) else None
    city = address.get("addressLocality") if isinstance(address, dict) else address
    body = posting.get("description")
    return {
        "title": _text(posting.get("title")),
        "company": _text(posting.get("hiringOrganization")),
        "location": _text(city),
        "text": plain(body) if isinstance(body, str) else "",
    }


def from_page(markup: str) -> dict[str, str | None]:
    if found := structured(markup):
        return found
    title = _TITLE.search(markup)
    # the text around a posting (menus, other postings) would be read as if it belonged to it, so only the title is
    return {"title": _text(title.group(1)) if title else None, "company": None, "location": None, "text": ""}


def from_text(text: str) -> dict[str, str | None]:
    lines = [line.strip(" \t#*•-") for line in text.splitlines()]
    title = next((line for line in lines if len(line) > 2), "")
    return {"title": _LABEL.sub("", title)[:200], "company": None, "location": None, "text": text}


def fields(given: dict[str, str | None]) -> dict[str, Any]:
    text = given["text"] or ""
    draft = extractor.extract(
        title=given["title"] or "", description=text, company=given["company"], location=given["location"]
    ).draft
    if draft is None:
        raise Problem(422, "page-not-read", "No job title was found")
    return {
        "title": draft.title,
        "company": draft.company,
        "city": draft.city,
        "remote_mode": draft.remote_mode,
        "employment_type": draft.employment_type,
        "seniority_level": draft.seniority,
        "salary_min": draft.salary_min,
        "salary_max": draft.salary_max,
        "skills": draft.skills,
        "warnings": warnings(f"{draft.title}\n{text}"),
        "only_title": not text,
    }
