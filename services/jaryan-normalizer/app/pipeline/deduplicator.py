"""Finding the job a posting repeats: the same employer, a similar title and nearly the same text."""

import hashlib
import math
from collections.abc import Iterable
from datetime import timedelta

from jaryan_common.clock import utcnow
from jaryan_common.closing import locked_job
from jaryan_common.models import CanonicalJob, Employer
from jaryan_common.text import normalize, tokens
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

NUM_HASHES = 64
SAME_EMPLOYER = 0.75  # estimated Jaccard similarity of the text
UNKNOWN_EMPLOYER = 0.9
TITLE = 0.6
LOOK_BACK = timedelta(days=90)
_PRIME = (1 << 61) - 1


def _stable(text: str) -> int:
    """Python's own ``hash`` differs between processes, so a stored signature would be worthless with it."""
    return int.from_bytes(hashlib.blake2b(text.encode(), digest_size=7).digest())


class MinHash:
    """Signatures whose share of equal places estimates the Jaccard similarity of two token sets."""

    def __init__(self, num_hashes: int = NUM_HASHES) -> None:
        self.num_hashes = num_hashes
        self._ab = [(_stable(f"a{i}") % (_PRIME - 1) + 1, _stable(f"b{i}") % _PRIME) for i in range(num_hashes)]

    def compute_signature(self, tokens: Iterable[str]) -> list[int]:
        hashed = {_stable(token) for token in tokens}
        if not hashed:
            return []
        return [min((a * h + b) % _PRIME for h in hashed) for a, b in self._ab]

    def estimate_similarity(self, sig1: list[int], sig2: list[int]) -> float:
        if len(sig1) != len(sig2):
            raise ValueError("Signatures must have same length")
        if not sig1:
            return 0.0
        return sum(1 for a, b in zip(sig1, sig2, strict=True) if a == b) / len(sig1)


MINHASH = MinHash()


def signature(text: str | None) -> list[int]:
    words = tokens(text)
    if len(words) < 3:
        return MINHASH.compute_signature(words)
    return MINHASH.compute_signature(" ".join(words[i : i + 3]) for i in range(len(words) - 2))


def title_similarity(a: str, b: str) -> float:
    one, two = set(tokens(a)), set(tokens(b))
    return len(one & two) / len(one | two) if one | two else 0.0


def _same_city(a: str | None, b: str | None) -> bool:
    return not a or not b or normalize(a) == normalize(b)


async def find_duplicate(
    session: AsyncSession, *, title: str, employer: Employer | None, city: str | None, sig: list[int]
) -> CanonicalJob | None:
    """The best match, locked. Without a known employer only the same title with nearly the same text counts."""
    # two workers with two copies of one opening must not both find nothing
    key = employer.name_key if employer else normalize(title)
    await session.execute(select(func.pg_advisory_xact_lock(func.hashtext(f"jaryan-dedup:{key}"))))
    query = select(CanonicalJob).where(CanonicalJob.first_seen_at >= utcnow() - LOOK_BACK)
    if employer is not None:
        query, threshold = query.where(CanonicalJob.employer_id == employer.id), SAME_EMPLOYER
    else:
        query, threshold = (
            query.where(CanonicalJob.employer_id.is_(None), CanonicalJob.title == title),
            UNKNOWN_EMPLOYER,
        )
    rows = await session.execute(query.order_by(CanonicalJob.first_seen_at.desc()).limit(500))
    best, best_score = None, -math.inf
    for job in rows.scalars():
        if not _same_city(job.location_city, city) or title_similarity(job.title, title) < TITLE:
            continue
        stored = job.signature or []
        if len(stored) != len(sig) or not sig:
            continue
        score = MINHASH.estimate_similarity(stored, sig)
        if score >= threshold and score > best_score:
            best, best_score = job, score
    return await locked_job(session, best.id) if best is not None else None
