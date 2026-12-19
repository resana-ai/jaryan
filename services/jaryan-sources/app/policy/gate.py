"""May this source be read, and in this way? The policy that staff recorded answers; without one it is no."""

from datetime import timedelta
from enum import Enum

from jaryan_common.clock import utcnow
from jaryan_common.models import Source
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

TOS_VALID_FOR = timedelta(days=180)

MESSAGES = {
    "deny": {"fa": "اجازهٔ خواندن این منبع را نداریم", "en": "Access to this source is not permitted"},
    "source_suspended": {"fa": "این منبع فعال نیست", "en": "This source is not active"},
    "tos_review_required": {
        "fa": "اول باید شرایط استفادهٔ این منبع بررسی شود",
        "en": "The terms of this source need a review",
    },
    "rate_limited": {
        "fa": "این منبع در این دقیقه به اندازهٔ مجاز خوانده شده است",
        "en": "Rate limit exceeded for this source",
    },
}


class AccessMode(str, Enum):
    OFFICIAL_API = "official_api"
    PARTNERSHIP_FEED = "partnership_feed"
    ROBOTS_CRAWL = "robots_crawl"
    MTPROTO_PUBLIC = "mtproto_public"


class PolicyDecision(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    RATE_LIMITED = "rate_limited"
    TOS_REVIEW_REQUIRED = "tos_review_required"
    SOURCE_SUSPENDED = "source_suspended"


def permits(source: Source, access_mode: str) -> PolicyDecision:
    """The policy alone, whatever the state of the source. Staff cannot activate a source without it."""
    policy = source.policy
    if policy is None or access_mode not in policy.allowed_access_modes or access_mode != source.access_mode:
        return PolicyDecision.DENY
    if access_mode == AccessMode.ROBOTS_CRAWL and not policy.robots_allowed:
        return PolicyDecision.DENY
    if policy.tos_reviewed_at is None or policy.tos_reviewed_at < utcnow() - TOS_VALID_FOR:
        return PolicyDecision.TOS_REVIEW_REQUIRED
    return PolicyDecision.ALLOW


def decide(source: Source, access_mode: str) -> PolicyDecision:
    if source.status != "active":
        return PolicyDecision.SOURCE_SUSPENDED
    decision = permits(source, access_mode)
    if decision is PolicyDecision.ALLOW and source.last_fetched_at is not None and source.policy is not None:
        pause = timedelta(seconds=60 / max(source.policy.requests_per_minute, 1))
        if source.last_fetched_at > utcnow() - pause:
            return PolicyDecision.RATE_LIMITED
    return decision


def explain(decision: PolicyDecision, locale: str = "fa") -> str | None:
    return MESSAGES[decision.value].get(locale) if decision is not PolicyDecision.ALLOW else None


class SourcePolicyEvaluator:
    def __init__(self, db_session: AsyncSession) -> None:
        self.db_session = db_session

    async def evaluate_policy(
        self, source_slug: str, access_mode: AccessMode, locale: str = "fa"
    ) -> tuple[PolicyDecision, str | None]:
        source = (
            await self.db_session.execute(
                select(Source).where(Source.slug == source_slug).options(selectinload(Source.policy))
            )
        ).scalar_one_or_none()
        decision = decide(source, access_mode.value) if source else PolicyDecision.DENY
        return decision, explain(decision, locale)
