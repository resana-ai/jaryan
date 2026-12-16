"""Connectors: one per kind of source. Each returns what the source says and invents nothing."""

import html
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from html.parser import HTMLParser


@dataclass(frozen=True)
class Posting:
    external_id: str
    url: str
    title: str
    description: str = ""
    company: str | None = None
    location: str | None = None
    published_at: datetime | None = None  # UTC without an offset


@dataclass(frozen=True)
class Batch:
    postings: list[Posting]
    complete: bool = False  # everything the source has open, so what is missing was taken down


class SourceError(Exception):
    """The source could not be read. The text is shown to staff."""


class _Text(HTMLParser):
    BREAKS = frozenset({"br", "p", "div", "li", "ul", "ol", "tr", "h1", "h2", "h3", "h4", "h5", "h6"})

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self.hidden += 1
        elif tag in self.BREAKS:
            self.parts.append("\n- " if tag == "li" else "\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self.hidden = max(0, self.hidden - 1)
        elif tag in self.BREAKS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.parts.append(data)


def plain(markup: str | None) -> str:
    """Readable text from HTML. What a source sends is never kept as markup."""
    if not markup:
        return ""
    parser = _Text()
    parser.feed(markup if "<" in markup else html.unescape(markup))
    parser.close()
    lines = (" ".join(line.split()) for line in "".join(parser.parts).splitlines())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def utc(value: datetime | None) -> datetime | None:
    """A date that lies in the future is a mistake of the source and is dropped."""
    if value is None:
        return None
    moment = value.astimezone(UTC).replace(tzinfo=None) if value.tzinfo else value
    return moment if moment <= datetime.now(UTC).replace(tzinfo=None) else None
