"""Public Telegram channels over the official client protocol (MTProto).

It needs an application registered at my.telegram.org and a session string that an operator created once.
Without them a channel cannot be read, and that is what staff see: nothing is made up instead.

Off by default. Telegram's terms forbid collecting public channels in bulk (telegram.org/tos/content-licensing).
"""

import os
import re
from typing import Any

from app.connectors import Batch, Posting, SourceError, utc

LIMIT = 100
_HIRING = re.compile(
    r"استخدام|نیازمند|جذب (?:نیرو|همکار)|دعوت به همکاری|فرصت شغلی|موقعیت شغلی|آگهی شغلی|کارآموز"
    r"|\b(?:hiring|vacancy|job opening|open position|we are looking for|internship)\b",
    re.IGNORECASE,
)
_NOISE = re.compile(r"^[\W_]*(?:#\S+[\s#]*)*$")


def client() -> Any:
    """A Telethon client, or ``SourceError`` when this installation has no Telegram account."""
    api_id, api_hash, session = (os.environ.get(f"TELEGRAM_{n}") for n in ("API_ID", "API_HASH", "SESSION"))
    if not api_id or not api_hash or not session:
        raise SourceError("reading Telegram needs TELEGRAM_API_ID, TELEGRAM_API_HASH and TELEGRAM_SESSION")
    from telethon import TelegramClient  # noqa: PLC0415 - only installations that read channels load it
    from telethon.sessions import StringSession  # noqa: PLC0415

    return TelegramClient(StringSession(session), int(api_id), api_hash)


def to_posting(handle: str, message_id: int, text: str | None, date: Any) -> Posting | None:
    """A message that offers a job. Its first line with words is the title."""
    if not text or not _HIRING.search(text):
        return None
    title = next((line.strip() for line in text.splitlines() if not _NOISE.match(line.strip())), None)
    if not title:
        return None
    return Posting(
        external_id=str(message_id),
        url=f"https://t.me/{handle}/{message_id}",
        title=title.strip("*_#•▪️🔹📌🔴 ")[:255] or title[:255],
        description=text,
        published_at=utc(date),
    )


async def read_channel(handle: str) -> Batch:
    found = []
    connection = client()
    try:
        await connection.connect()
        if not await connection.is_user_authorized():
            raise SourceError("the Telegram session is no longer signed in")
        async for message in connection.iter_messages(handle, limit=LIMIT):
            found.append(to_posting(handle, message.id, message.message, message.date))
    except SourceError:
        raise
    except Exception as exc:
        raise SourceError(f"Telegram refused: {type(exc).__name__}") from exc
    finally:
        await connection.disconnect()
    return Batch([p for p in found if p])
