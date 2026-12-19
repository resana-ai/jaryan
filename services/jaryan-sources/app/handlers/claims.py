"""Claiming a source: a person proves that they run a channel or site, and may then manage or withdraw it."""

import uuid
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter
from jaryan_common.clock import utcnow
from jaryan_common.core_client import CoreError, get_core_client
from jaryan_common.errors import Problem
from jaryan_common.models import Source, SourceClaim
from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.handlers.deps import Db, Locale, Owner, find_source
from app.verification import MAILBOXES, ClaimMethod, new_code, proves, sealed, steps, suits

router = APIRouter(prefix="/sources", tags=["Claims"])
VALID_FOR = timedelta(hours=72)
MAX_ATTEMPTS = 20
CLAIMS_PER_DAY = 10


class ClaimRequest(BaseModel):
    claim_method: ClaimMethod
    mailbox: Literal["admin", "administrator", "webmaster", "hostmaster", "postmaster"] | None = Field(
        default=None, description=f"For email_domain: who gets the code. One of {', '.join(MAILBOXES)}."
    )


class VerifyRequest(BaseModel):
    code: str | None = Field(default=None, max_length=64, description="For email_domain: the code from the email.")


class ClaimResponse(BaseModel):
    claim_id: uuid.UUID
    source_id: uuid.UUID
    status: Literal["pending", "verified", "expired"]
    claim_method: ClaimMethod
    steps: dict[str, str]
    requested_at: AwareDatetime
    expires_at: AwareDatetime
    verified_at: AwareDatetime | None = None


def _view(claim: SourceClaim, source: Source) -> ClaimResponse:
    method = ClaimMethod(claim.method)
    expired = claim.status == "pending" and claim.expires_at < utcnow()
    return ClaimResponse.model_validate(
        {
            "claim_id": claim.id,
            "source_id": source.id,
            "status": "expired" if expired else claim.status,
            "claim_method": method,
            "steps": steps(method, source, claim.code) if claim.status == "pending" and not expired else {},
            "requested_at": f"{claim.created_at.isoformat()}Z",
            "expires_at": f"{claim.expires_at.isoformat()}Z",
            "verified_at": f"{claim.verified_at.isoformat()}Z" if claim.verified_at else None,
        }
    )


async def _latest(db: AsyncSession, source: Source, person: str, *, lock: bool = False) -> SourceClaim:
    query = (
        select(SourceClaim)
        .where(SourceClaim.source_id == source.id, SourceClaim.core_user_id == person)
        .order_by(SourceClaim.created_at.desc())
        .limit(1)
    )
    claim = (await db.execute(query.with_for_update() if lock else query)).scalar_one_or_none()
    if claim is None:
        raise Problem(404, "claim-not-found")
    return claim


@router.post("/{source_id}/claim", status_code=201)
async def claim_source(source_id: str, body: ClaimRequest, db: Db, me: Owner, locale: Locale) -> ClaimResponse:
    """Start a claim. The answer says what to publish; `POST …/claim/verify` then looks for it."""
    source = await find_source(db, source_id, lock=True)
    if source.status == "opted_out":
        raise Problem(409, "source-opted-out")
    if source.claimed_by is not None:
        raise Problem(409, "already-claimed")
    if not suits(body.claim_method, source):
        raise Problem(422, "claim-method-unsuitable")
    recent = await db.scalar(
        select(func.count()).where(
            SourceClaim.core_user_id == me.sub, SourceClaim.created_at > utcnow() - timedelta(days=1)
        )
    )
    if (recent or 0) >= CLAIMS_PER_DAY:
        raise Problem(429, "rate-limited", headers={"Retry-After": "86400"})
    await db.execute(
        update(SourceClaim)
        .where(SourceClaim.source_id == source.id, SourceClaim.core_user_id == me.sub, SourceClaim.status == "pending")
        .values(status="expired")
    )
    code, by_mail = new_code(), body.claim_method is ClaimMethod.EMAIL_DOMAIN
    now = utcnow()
    claim = SourceClaim(
        id=uuid.uuid4(),
        source_id=source.id,
        core_user_id=me.sub,
        method=body.claim_method.value,
        code=sealed(code) if by_mail else code,
        status="pending",
        created_at=now,
        expires_at=now + VALID_FOR,
    )
    db.add(claim)
    await db.flush()
    if by_mail:
        if body.mailbox is None:
            raise Problem(422, "invalid-request", "Choose the mailbox that gets the code")
        subject = f"کد تأیید مالکیت {source.name}" if locale == "fa" else f"Verification code for {source.name}"
        text = (
            f"کد تأیید مالکیت منبع «{source.name}» در جریان: {code}\nاگر شما این را نخواسته‌اید، کاری لازم نیست."
            if locale == "fa"
            else f"Your code to claim “{source.name}” on Jaryan: {code}\nIf you did not ask for it, do nothing."
        )
        try:
            await get_core_client().send_email(
                to=f"{body.mailbox}@{source.domain}", subject=subject, body=text, key=f"claim-{claim.id}", locale=locale
            )
        except CoreError as exc:
            raise Problem(503, "core-unavailable", "The code could not be sent") from exc
    await db.commit()
    return _view(claim, source)


@router.get("/{source_id}/claim/status")
async def claim_status(source_id: str, db: Db, me: Owner) -> ClaimResponse:
    """The caller's own latest claim on this source."""
    source = await find_source(db, source_id)
    return _view(await _latest(db, source, me.sub), source)


@router.post("/{source_id}/claim/verify")
async def verify_claim(source_id: str, body: VerifyRequest, db: Db, me: Owner) -> ClaimResponse:
    """Look at the channel, name server or site for the code. The caller's word alone never verifies a claim."""
    source = await find_source(db, source_id)
    claim = await _latest(db, source, me.sub, lock=True)
    if claim.status == "verified" and source.claimed_by == me.sub:
        return _view(claim, source)
    if source.claimed_by is not None:
        raise Problem(409, "already-claimed")
    if claim.status != "pending" or claim.expires_at < utcnow():
        raise Problem(410, "claim-expired")
    if claim.attempts >= MAX_ATTEMPTS:
        raise Problem(429, "rate-limited", "Start a new claim")
    claim.attempts += 1
    proven = await proves(ClaimMethod(claim.method), source, claim.code, body.code)
    if not proven:
        await db.commit()  # the attempt counts
        raise Problem(422, "claim-verification-failed")
    source = await find_source(db, source_id, lock=True)
    if source.status == "opted_out":
        raise Problem(409, "source-opted-out")
    if source.claimed_by is not None:
        raise Problem(409, "already-claimed")
    claim.status, claim.verified_at = "verified", utcnow()
    source.claimed_by, source.claimed_at = me.sub, claim.verified_at
    await db.commit()
    return _view(claim, source)
