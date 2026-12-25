"""Stands in for Core's job search where the running Core does not have it yet; every other call goes on to Core.

CORE_URL=http://localhost:8080 PORT=9319 python e2e/core_search.py, then CORE_API_URL=http://localhost:9319 for jaryan-api.
The answer has the shape of Core's docs/contract.md, "Job search". The postings are made up.
"""

import os
from datetime import UTC, datetime, timedelta

import httpx
import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

core = httpx.AsyncClient(base_url=os.environ.get("CORE_URL", "http://localhost:8080"), timeout=20)
SITES = {
    "ponisha": {"fa": "پروژه‌یار", "en": "Project board"},
    "remotive": {"fa": "دورکار جهانی", "en": "Remote board"},
    "resana": {"fa": "رسانا", "en": "Resana"},
}
DROP = {"host", "content-length", "transfer-encoding", "content-encoding", "connection"}


def job(number, source, title, company, place, hours, text, tags, *, remote=None, kind=None, pay=None):
    url = f"https://{source}.example/{number}"
    return {
        "title": title,
        "company": company,
        "place": place,
        "remote": remote,
        "type": kind,
        "posted_at": (datetime.now(UTC) - timedelta(hours=hours)).isoformat() if hours else None,
        "expires_at": None,
        "pay": pay,
        "pay_text": None,
        "tags": tags,
        "text": text,
        "url": url,
        "sources": [{"source": source, "id": str(number), "url": url, "posted_at": None}],
        "why": [],
    }


def toman(low, high, period="month"):
    return {"min": low * 1_000_000, "max": high * 1_000_000, "currency": "IRT", "period": period}


def postings():
    usd = {"min": 45, "max": 60, "currency": "USD", "period": "hour"}
    return [
        job(1, "ponisha", "ساخت فروشگاه اینترنتی با React و Next.js", None, None, 3,
            "یک فروشگاه با حدود دویست کالا، پنل مدیریت و درگاه پرداخت. طرح آماده است.",
            ["React", "Next.js"], kind="contract", pay=toman(40, 60, None)),
        job(2, "ponisha", "طراحی نشان و کارت ویزیت برای یک کافه", None, None, 9,
            "سه طرح اولیه و یک نوبت اصلاح. رنگ‌ها را خودمان انتخاب کرده‌ایم.",
            ["Illustrator"], kind="contract", pay=toman(4, 7, None)),
        job(3, "ponisha", "ربات گزارش فروش با پایتون", None, None, 30,
            "هر شب فروش چند شعبه را از فایل‌ها می‌خواند و خلاصه می‌فرستد.",
            ["Python"], kind="contract", pay=toman(15, 25, None)),
        job(4, "remotive", "Senior React Developer", "Northlake Studio", "Europe", 20,
            "Own the front end of a scheduling product. TypeScript, React and careful accessibility work.",
            ["React", "TypeScript"], remote=True, kind="full_time", pay=usd),
        job(5, "remotive", "Product Designer", "Fernway", "Worldwide", 50,
            "Research, flows and a small design system, together with two engineers.",
            ["Figma"], remote=True, kind="full_time"),
        job(6, "resana", "توسعه‌دهندهٔ پایتون", "نمونه‌پرداز", "تهران", 6,
            "سرویس‌های داخلی با Django و PostgreSQL. دو روز در هفته دورکاری.",
            ["Python", "Django"], kind="full_time", pay=toman(55, 75)),
    ]  # fmt: skip


async def search(request: Request) -> Response:
    ask = request.query_params
    words = ask.get("q", "").lower().split()
    found = []
    for item in postings():
        text = f"{item['title']} {' '.join(item['tags'])} {item['text']}".lower()
        fits = (
            all(w in text for w in words)
            and ask.get("place", "") in (item["place"] or "")
            and ask.get("company", "").lower() in (item["company"] or "").lower()
            and ask.get("type") in (None, item["type"])
            and (ask.get("remote") != "true" or item["remote"])
        )
        if fits:
            found.append(item)
    states = [
        {"id": k, "name": name, "state": "ok", "count": 2, "fetched_at": datetime.now(UTC).isoformat(), "took_ms": 90}
        for k, name in SITES.items()
    ]
    return JSONResponse({"total": len(found), "items": found[: int(ask.get("limit", 50))], "sources": states})


async def onward(request: Request) -> Response:
    answer = await core.request(
        request.method,
        request.url.path,
        params=request.query_params,
        content=await request.body(),
        headers=[(k, v) for k, v in request.headers.items() if k not in DROP],
    )
    return Response(
        answer.content, answer.status_code, {k: v for k, v in answer.headers.items() if k.lower() not in DROP}
    )


METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"]
app = Starlette(routes=[Route("/platform/v1/job-search", search), Route("/{path:path}", onward, methods=METHODS)])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "9319")), log_level="warning")
