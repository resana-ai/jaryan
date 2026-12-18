"""Updates from Telegram and Bale. Both send the same shape."""

import hmac
import os
from dataclasses import dataclass
from enum import Enum
from typing import Any


class Platform(str, Enum):
    TELEGRAM = "telegram"
    BALE = "bale"


@dataclass(frozen=True)
class WebhookEvent:
    platform: Platform
    event_type: str
    chat_id: str
    user_id: str | None = None
    command: str | None = None
    text: str = ""
    whole: str = ""  # the message with its command


def secret_of(platform: Platform) -> str | None:
    return os.environ.get(f"{platform.value.upper()}_WEBHOOK_SECRET") or None


def is_genuine(platform: Platform, given: str | None) -> bool:
    secret = secret_of(platform)
    return bool(secret and given) and hmac.compare_digest(str(secret).encode(), str(given).encode())


class WebhookReceiver:
    async def receive_webhook(self, platform: Platform, body: Any) -> WebhookEvent | None:
        """The message in an update. ``None`` for other kinds of updates and for messages without text."""
        message = body.get("message") if isinstance(body, dict) else None
        if not isinstance(message, dict):
            return None
        chat, sender, whole = message.get("chat") or {}, message.get("from") or {}, message.get("text")
        if not isinstance(whole, str) or not whole.strip() or chat.get("id") is None:
            return None
        whole = whole.strip()[:1000]
        command, text = None, whole
        if whole.startswith("/"):
            head, _, text = whole.partition(" ")
            command = head.split("@")[0].lower()
        return WebhookEvent(
            platform=platform,
            event_type=f"{platform.value}.{command or 'message'}",
            chat_id=str(chat["id"]),
            user_id=str(sender["id"]) if sender.get("id") is not None else None,
            command=command,
            text=text.strip(),
            whole=whole,
        )
