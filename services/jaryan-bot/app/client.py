"""The two calls the bot makes: Jaryan's own search, and a message back to the chat."""

import os
from typing import Any
from urllib.parse import urlencode

import httpx

from app.handlers.commands import web_url
from app.handlers.webhook import Platform
from app.nlu.parser import CITY_BY_ENGLISH

BOT_APIS = {Platform.TELEGRAM: "https://api.telegram.org", Platform.BALE: "https://tapi.bale.ai"}
RESULTS = 5
transport: httpx.AsyncBaseTransport | None = None  # replaced in tests


class Unavailable(Exception):
    """The other side did not answer, or refused. The text names no secret."""


def filters(parameters: dict[str, Any]) -> dict[str, Any]:
    """The bot's reading of a message as the API's own filters. Salaries there are rials a month."""
    asked: dict[str, Any] = {}
    if query := parameters.get("query"):
        asked["q"] = query
    if city := parameters.get("location_city"):
        asked["location_city"] = CITY_BY_ENGLISH.get(city.lower(), city)
    if parameters.get("is_remote"):
        asked["is_remote"] = "true"
    if salary := parameters.get("salary_min"):
        asked["salary_min"] = salary if parameters.get("salary_unit") == "rial" else salary * 10
    if skills := parameters.get("skills"):
        asked["skills"] = skills
    return asked


def web_search(parameters: dict[str, Any]) -> str:
    return f"{web_url()}/jobs?{urlencode(filters(parameters), doseq=True)}"


async def search(parameters: dict[str, Any]) -> dict[str, Any]:
    base = os.environ.get("JARYAN_API_URL", "http://localhost:9310").rstrip("/")
    try:
        async with httpx.AsyncClient(transport=transport, timeout=8) as client:
            answer = await client.get(f"{base}/v1/jobs", params={**filters(parameters), "page_size": RESULTS})
            answer.raise_for_status()
            return dict(answer.json())
    except (httpx.HTTPError, ValueError) as exc:
        raise Unavailable(f"the Jaryan API failed: {type(exc).__name__}") from exc


async def send(platform: Platform, chat_id: str, text: str) -> None:
    token = os.environ.get(f"{platform.value.upper()}_BOT_TOKEN")
    if not token:
        raise Unavailable(f"{platform.value.upper()}_BOT_TOKEN is not set")
    body = {"chat_id": chat_id, "text": text[:4096], "disable_web_page_preview": True}
    try:
        async with httpx.AsyncClient(transport=transport, timeout=8) as client:
            answer = await client.post(f"{BOT_APIS[platform]}/bot{token}/sendMessage", json=body)
    except httpx.HTTPError as exc:
        raise Unavailable(f"{platform.value} did not answer: {type(exc).__name__}") from None
    if answer.status_code == 403:
        return  # the person blocked the bot, and sending again changes nothing
    if answer.status_code != 200:
        raise Unavailable(f"{platform.value} answered {answer.status_code}")
