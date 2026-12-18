"""Jaryan's bot. Telegram and Bale call the webhooks; the bot answers in the chat."""

import logging
import os

from fastapi import FastAPI, Header, HTTPException, Request
from jaryan_common.limits import Limits
from jaryan_common.production import check

from app import client
from app.handlers.commands import BotResponse, LocalizedMessages
from app.handlers.webhook import Platform, WebhookReceiver, is_genuine, secret_of
from app.nlu.parser import NLUParser

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)  # it logs addresses, and those hold the bot token
logger = logging.getLogger("jaryan.bot")
receiver, messages, parser = WebhookReceiver(), LocalizedMessages(), NLUParser()

# a messenger that is set up needs the secret that proves its calls
webhooks = [f"{p.value.upper()}_WEBHOOK_SECRET" for p in Platform if os.environ.get(f"{p.value.upper()}_BOT_TOKEN")]
check("JARYAN_API_URL", *webhooks, database=False, public=("PUBLIC_WEB_URL",))
app = FastAPI(title="Jaryan Bot", version="0.1.0")
app.add_middleware(Limits, max_body=1024 * 1024)


@app.get("/livez", tags=["Health"])
@app.get("/readyz", tags=["Health"])
@app.get("/healthz", include_in_schema=False)
async def alive() -> dict[str, object]:
    """The bot holds no state. ``platforms`` are the ones whose webhook is set up."""
    return {"status": "alive", "service": "jaryan-bot", "platforms": [p.value for p in Platform if secret_of(p)]}


async def answer(text: str) -> BotResponse | None:
    parsed = parser.parse(text)
    if parsed is None:
        return None
    locale = parsed.language.value
    if parsed.command != "search":
        return messages.get_response(parsed.command, locale, parsed.parameters)
    if not parsed.parameters:
        return messages.get_response("ask", locale)
    words = text.split(" ", 1)[-1] if text.startswith("/") else text
    try:
        found = await client.search(parsed.parameters)
    except client.Unavailable as exc:
        logger.error("%s", exc)
        return messages.get_response("unavailable", locale)
    return messages.results(words, found, locale, client.web_search(parsed.parameters))


async def _receive(platform: Platform, secret: str | None, request: Request) -> dict[str, str]:
    if secret_of(platform) is None:
        raise HTTPException(503, f"The {platform.value} webhook is not set up")
    if not is_genuine(platform, secret):
        raise HTTPException(401, "Wrong webhook secret")
    try:
        body = await request.json()
    except ValueError as exc:
        raise HTTPException(400, "Not JSON") from exc
    event = await receiver.receive_webhook(platform, body)
    reply = await answer(event.whole) if event else None
    if event is None or reply is None:
        return {"status": "ignored"}
    try:
        await client.send(platform, event.chat_id, reply.text)
    except client.Unavailable as exc:
        logger.error("%s", exc)
        raise HTTPException(502, "The reply could not be sent") from exc  # the platform sends the update again
    return {"status": "answered"}


@app.post("/webhook/telegram")
async def telegram(
    request: Request, x_telegram_bot_api_secret_token: str | None = Header(default=None)
) -> dict[str, str]:
    """Telegram repeats the secret given to ``setWebhook`` in a header."""
    return await _receive(Platform.TELEGRAM, x_telegram_bot_api_secret_token, request)


@app.post("/webhook/bale/{secret}")
async def bale(secret: str, request: Request) -> dict[str, str]:
    """Bale sends no secret header, so the secret is part of the address registered with it."""
    return await _receive(Platform.BALE, secret, request)


if __name__ == "__main__":
    import uvicorn

    # without an access log, which would hold Bale's secret address
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8002")), access_log=False)  # noqa: S104
