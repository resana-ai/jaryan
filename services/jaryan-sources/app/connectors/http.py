"""Requests to other people's sites: public addresses only, a size limit, and a name they can write to."""

import asyncio
import ipaddress
import os
import socket
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from app.connectors import SourceError

AGENT = "JaryanBot"
MAX_BYTES = 10 * 1024 * 1024
_transport: httpx.AsyncBaseTransport | None = None  # replaced in tests


def user_agent() -> str:
    page = os.environ.get("PUBLIC_WEB_URL", "https://jaryan.resana.ai").rstrip("/")
    return f"{AGENT}/1.0 (+{page}/for-channels)"


async def addresses(host: str) -> list[str]:
    loop = asyncio.get_running_loop()
    return [str(info[4][0]) for info in await loop.getaddrinfo(host, 443, type=socket.SOCK_STREAM)]


async def _check_public(url: str) -> str:
    """One of the host's addresses, when all of them are public."""
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.port not in (None, 443):
        raise SourceError("only https addresses on the usual port are read")
    try:
        found = await addresses(parts.hostname)
    except OSError as exc:
        raise SourceError(f"{parts.hostname} was not found") from exc
    if not found or not all(ipaddress.ip_address(a.split("%")[0]).is_global for a in found):
        raise SourceError(f"{parts.hostname} is not a public address")
    return found[0]


class Pinned(httpx.AsyncBaseTransport):
    """Connects to the address that was checked. Asking for the name a second time could give another answer, and a
    site could then lead Jaryan to an address inside its own network. The certificate is still the name's."""

    def __init__(self, inner: httpx.AsyncBaseTransport) -> None:
        self._inner = inner

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        name = request.url.host
        address = await _check_public(str(request.url))
        request.extensions = {**request.extensions, "sni_hostname": name}
        request.url = request.url.copy_with(host=address)  # the Host header was already set from the name
        return await self._inner.handle_async_request(request)

    async def aclose(self) -> None:
        await self._inner.aclose()


async def get(url: str, *, redirects: int = 3, max_bytes: int = MAX_BYTES) -> httpx.Response:
    """The response with its body read. Every hop is checked. Status codes are left to the caller."""
    async with httpx.AsyncClient(
        transport=_transport or Pinned(httpx.AsyncHTTPTransport()),
        timeout=20,
        headers={"User-Agent": user_agent()},
        trust_env=False,
    ) as client:
        for _ in range(redirects + 1):
            await _check_public(url)
            try:
                async with client.stream("GET", url) as response:
                    if response.is_redirect and redirects:
                        url = urljoin(url, response.headers["location"])
                        continue
                    body = bytearray()
                    async for chunk in response.aiter_bytes():
                        body += chunk
                        if len(body) > max_bytes:
                            raise SourceError("the answer is too large")
                    kept = {k: response.headers[k] for k in ("content-type", "location") if k in response.headers}
                    return httpx.Response(response.status_code, content=bytes(body), headers=kept)
            except httpx.HTTPError as exc:
                raise SourceError(f"{urlsplit(url).hostname} did not answer: {type(exc).__name__}") from exc
    raise SourceError("too many redirects")


async def robots_allow(url: str) -> bool:
    """The site's robots.txt as it is now. No file means yes, and a broken server means no."""
    answer = await get(urljoin(url, "/robots.txt"), max_bytes=512 * 1024)
    if 400 <= answer.status_code < 500:
        return True
    if answer.status_code != 200:
        return False
    rules = RobotFileParser()
    rules.parse(answer.content.decode("utf-8", "replace").splitlines())
    return rules.can_fetch(AGENT, url)
