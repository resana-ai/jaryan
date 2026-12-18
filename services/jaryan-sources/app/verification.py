"""Does the claimant control the source? Each check looks at the source itself."""

import hashlib
import hmac
import os
import secrets
from enum import Enum

import dns.asyncresolver
import dns.exception
import httpx
from jaryan_common.errors import Problem
from jaryan_common.models import Source

from app.connectors import SourceError, http

BOT_APIS = {
    "telegram": ("TELEGRAM_BOT_TOKEN", "https://api.telegram.org"),
    "bale": ("BALE_BOT_TOKEN", "https://tapi.bale.ai"),
}
WELL_KNOWN = "/.well-known/jaryan-verification.txt"
# Mailboxes that only the people who run a domain can read; certificate authorities rely on the same ones.
MAILBOXES = ("admin", "administrator", "webmaster", "hostmaster", "postmaster")
_transport: httpx.AsyncBaseTransport | None = None  # replaced in tests


class ClaimMethod(str, Enum):
    CHANNEL_CODE = "channel_code"
    DNS_TXT = "dns_txt"
    WELL_KNOWN = "well_known"
    EMAIL_DOMAIN = "email_domain"


def new_code() -> str:
    return secrets.token_hex(12).upper()


def sealed(code: str) -> str:
    """The mailed code is a secret, so only its hash is stored."""
    return hashlib.sha256(code.strip().upper().encode()).hexdigest()


def suits(method: ClaimMethod, source: Source) -> bool:
    if method is ClaimMethod.CHANNEL_CODE:
        return source.kind in BOT_APIS and bool(source.channel_handle)
    return bool(source.domain)


def steps(method: ClaimMethod, source: Source, code: str) -> dict[str, str]:
    """What the claimant has to do. The mailed code is never part of it."""
    if method is ClaimMethod.CHANNEL_CODE:
        return {"channel": f"@{source.channel_handle}", "bio_tag": f"JARYAN-VERIFY-{code}"}
    if method is ClaimMethod.DNS_TXT:
        return {"dns_name": str(source.domain), "dns_record": f"jaryan-site-verification={code}"}
    if method is ClaimMethod.WELL_KNOWN:
        return {"url": f"https://{source.domain}{WELL_KNOWN}", "file_content": code}
    return {"domain": str(source.domain)}


async def _channel_description(kind: str, handle: str) -> str:
    variable, base = BOT_APIS[kind]
    token = os.environ.get(variable)
    if not token:
        raise Problem(503, "verification-unavailable", f"{variable} is not set")
    try:
        async with httpx.AsyncClient(transport=_transport, timeout=10) as client:
            answer = await client.post(f"{base}/bot{token}/getChat", json={"chat_id": f"@{handle}"})
            body = answer.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise Problem(503, "verification-unavailable", f"{kind} did not answer") from exc
    if not body.get("ok"):
        if answer.status_code in (400, 403, 404) and body.get("error_code") != 401:
            return ""  # the channel is private or does not exist, so there is no tag to see
        raise Problem(503, "verification-unavailable", f"{kind} refused the request")
    chat = body["result"]
    return f"{chat.get('description') or ''}\n{chat.get('bio') or ''}"


async def _txt_records(domain: str) -> list[str]:
    try:
        answer = await dns.asyncresolver.resolve(domain, "TXT", lifetime=10)
    except (dns.asyncresolver.NXDOMAIN, dns.asyncresolver.NoAnswer):
        return []
    except dns.exception.DNSException as exc:
        raise Problem(503, "verification-unavailable", "the name server did not answer") from exc
    return [b"".join(record.strings).decode("utf-8", "replace") for record in answer]


async def proves(method: ClaimMethod, source: Source, stored: str, given: str | None) -> bool:
    if method is ClaimMethod.CHANNEL_CODE:
        words = (await _channel_description(source.kind, str(source.channel_handle))).split()
        return f"JARYAN-VERIFY-{stored}" in words
    if method is ClaimMethod.DNS_TXT:
        return f"jaryan-site-verification={stored}" in [r.strip() for r in await _txt_records(str(source.domain))]
    if method is ClaimMethod.WELL_KNOWN:
        try:
            # a redirect could lead to a file that someone else controls
            answer = await http.get(f"https://{source.domain}{WELL_KNOWN}", redirects=0, max_bytes=4096)
        except SourceError:
            return False
        return answer.status_code == 200 and answer.content.decode("utf-8", "replace").strip() == stored
    return bool(given) and hmac.compare_digest(sealed(str(given)), stored)
