"""Persian and English text in one comparable form, for search and for finding duplicates."""

import re
import unicodedata

_MAP = str.maketrans(
    {
        "ي": "ی",
        "ى": "ی",
        "ك": "ک",
        "ۀ": "ه",
        "ة": "ه",
        "\u200c": " ",
        "\u200f": "",
        "\u200e": "",
        "\u0640": "",
        **{chr(0x06F0 + i): str(i) for i in range(10)},
        **{chr(0x0660 + i): str(i) for i in range(10)},
    }
)


def normalize(text: str | None) -> str:
    if not text:
        return ""
    folded = unicodedata.normalize("NFKC", text).translate(_MAP).lower()
    return " ".join(folded.split())


_SAME = str.maketrans(
    {**dict(zip("أإآٱؤئ", "ااااوی", strict=True)), **{chr(m): None for m in (*range(0x064B, 0x0653), 0x0670)}}
)


def fold(text: str | None) -> str:
    """``normalize`` for search, where «آگهی» and «اگهی» are the same word and vowel signs do not count."""
    return normalize((text or "").translate(_SAME))


def tokens(text: str | None) -> list[str]:
    """The words of a query, without punctuation but with ``c++``, ``c#`` and ``node.js`` kept whole."""
    return [word.strip(".") for word in re.findall(r"[\w+#.]+", fold(text)) if word.strip(".")]


def like(term: str) -> str:
    """A ``LIKE`` pattern for ``term`` with its own wildcards escaped by a backslash."""
    return "%" + term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def search_text(*parts: str | None) -> str:
    """What ``tokens`` are looked up in. A word with a half-space also stands in it written together."""
    text = " ".join(p for p in parts if p)
    joined = {fold(word.replace("\u200c", "")) for word in re.findall(r"\w+(?:\u200c\w+)+", text)}
    return " ".join([fold(text), *sorted(joined)])
