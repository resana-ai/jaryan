"""The bot against stand-ins for the Jaryan API and the chat platforms."""

import json

import httpx
import pytest

from app import client
from app.handlers.commands import MESSAGES, LocalizedMessages
from app.main import app
from app.nlu.parser import NLUParser

JOB = {
    "id": "11111111-1111-4111-8111-111111111111",
    "title": "Python Developer",
    "company": "Example Co",
    "location_city": "تهران",
    "is_remote": True,
    "salary_min": 250_000_000,
    "salary_max": 300_000_000,
}


class World:
    def __init__(self):
        self.asked, self.sent, self.jobs, self.total = [], [], [JOB], 1
        self.api_status = self.chat_status = 200

    def answer(self, request):
        if request.url.path == "/v1/jobs":
            self.asked.append(request.url.params)
            return httpx.Response(self.api_status, json={"jobs": self.jobs, "total": self.total})
        assert request.url.path.endswith("/sendMessage")
        self.sent.append((request.url.host, json.loads(request.content)))
        return httpx.Response(self.chat_status, json={"ok": True})


@pytest.fixture
def world(monkeypatch):
    made = World()
    monkeypatch.setattr(client, "transport", httpx.MockTransport(made.answer))
    for platform in ("TELEGRAM", "BALE"):
        monkeypatch.setenv(f"{platform}_WEBHOOK_SECRET", f"{platform}-secret")
        monkeypatch.setenv(f"{platform}_BOT_TOKEN", "test")
    monkeypatch.setenv("PUBLIC_WEB_URL", "https://jaryan.test")
    return made


@pytest.fixture
async def say(world):
    async def send(text, *, path="/webhook/telegram", secret="TELEGRAM-secret", body=None):  # noqa: S107
        headers = {"X-Telegram-Bot-Api-Secret-Token": secret} if secret else {}
        body = body if body is not None else {"message": {"chat": {"id": 7}, "from": {"id": 7}, "text": text}}
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://bot.test") as http:
            return await http.post(path, json=body, headers=headers)

    return send


async def test_a_search_is_answered_with_real_results(world, say):
    world.total = 9
    assert (await say("/search پایتون در تهران دورکاری حداقل ۲۰ میلیون تومان")).json() == {"status": "answered"}
    [asked] = world.asked
    assert dict(asked) == {
        "location_city": "تهران",
        "is_remote": "true",
        "salary_min": "200000000",
        "skills": "python",
        "page_size": "5",
    }
    [(host, message)] = world.sent
    assert host == "api.telegram.org" and message["chat_id"] == "7"
    assert "Python Developer" in message["text"] and "25 تا 30 میلیون تومان" in message["text"]
    assert f"https://jaryan.test/jobs/{JOB['id']}" in message["text"]
    assert "https://jaryan.test/jobs?" in message["text"]


async def test_no_result_and_an_outage_are_said(world, say):
    world.jobs = []
    await say("designer")
    world.api_status = 503
    await say("designer")
    assert "found nothing" in world.sent[0][1]["text"]
    outage = world.sent[1][1]["text"]
    assert "cannot search" in outage and "Try again" in outage


@pytest.mark.parametrize("text", ["/alert python", "/saved", "/tracker", "/settings"])
async def test_account_commands_promise_nothing(world, say, text):
    await say(text)
    assert world.asked == []
    assert "cannot" in world.sent[0][1]["text"] or "ممکن نیست" in world.sent[0][1]["text"]


async def test_only_the_platform_can_call(world, say, monkeypatch):
    assert (await say("python", secret=None)).status_code == 401
    assert (await say("python", secret="wrong")).status_code == 401  # noqa: S106
    assert (await say("python", path="/webhook/bale/wrong")).status_code == 401
    assert (await say("python", path="/webhook/whatsapp")).status_code == 404
    monkeypatch.delenv("TELEGRAM_WEBHOOK_SECRET")
    assert (await say("python", secret="")).status_code == 503
    assert world.asked == world.sent == []


async def test_bale(world, say):
    assert (await say("راهنما", path="/webhook/bale/BALE-secret")).status_code == 200
    assert world.sent[0][0] == "tapi.bale.ai" and "راهنما" in world.sent[0][1]["text"]


async def test_a_reply_that_was_not_sent_is_an_error(world, say, monkeypatch):
    world.chat_status = 500
    assert (await say("/help")).status_code == 502
    world.chat_status = 403
    assert (await say("/help")).status_code == 200  # blocked by the person
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN")
    assert (await say("/help")).status_code == 502


@pytest.mark.parametrize("body", [{}, [], {"edited_message": {}}, {"message": {"chat": {"id": 1}}}, {"message": 5}])
async def test_other_updates_are_ignored(world, say, body):
    assert (await say("", body=body)).json() == {"status": "ignored"}


async def test_no_sign_in_by_chat_remains():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://bot.test") as http:
        for path in ("/command", "/auth/otp/generate", "/auth/otp/verify"):
            assert (await http.post(path, json={})).status_code == 404


def test_both_languages_say_the_same_things():
    assert MESSAGES["fa"].keys() == MESSAGES["en"].keys()
    said = LocalizedMessages()
    for command in ("start", "help", "ask", "search", "alert", "saved", "tracker", "settings", "nonsense"):
        assert said.get_response(command, "fa").text != said.get_response(command, "en").text


def test_words():
    parse = NLUParser().parse
    assert parse("") is None
    assert parse("/nonsense").command == "help"
    assert parse("/search@JaryanBot designer").parameters == {"query": "designer"}
    assert parse("سلام").command == "start"
    read = parse("طراح محصول در اصفهان")
    assert (read.command, read.parameters) == ("search", {"location_city": "اصفهان", "query": "طراح محصول"})
    assert parse("search java").parameters["skills"] == ["java"]
    assert parse("search javascript").parameters["skills"] == ["javascript"]
    assert parse("search designer min 2.5 million toman").parameters["salary_min"] == 2_500_000
