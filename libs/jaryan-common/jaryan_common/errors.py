"""RFC 9457 problems. Raise ``Problem`` with one of the slugs below; every error leaves the API in this form."""

from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

BASE = "https://jaryan.resana.ai/problems"

TITLES: dict[str, dict[str, str]] = {
    "report-already-anonymous": {
        "fa": "گزارش قبلی با انتخاب «ناشناس» در انتظار بررسی است",
        "en": "Your pending report is already marked anonymous",
    },
    "report-not-anonymous": {
        "fa": "گزارش قبلی بدون انتخاب «ناشناس» در انتظار بررسی است",
        "en": "Your pending report was not marked anonymous",
    },
    "report-text-changed": {
        "fa": "متن گزارش قبلی با متن فعلی فرق دارد",
        "en": "Your pending report has different text",
    },
    "job-not-found": {"fa": "آگهی پیدا نشد", "en": "Job posting not found"},
    "alert-not-found": {"fa": "هشدار پیدا نشد", "en": "Alert not found"},
    "saved-not-found": {"fa": "آگهی ذخیره‌شده پیدا نشد", "en": "Saved job not found"},
    "tracker-not-found": {"fa": "کارت پیدا نشد", "en": "Tracker item not found"},
    "reminder-not-found": {"fa": "یادآور پیدا نشد", "en": "Reminder not found"},
    "source-not-found": {"fa": "منبع پیدا نشد", "en": "Source not found"},
    "claim-not-found": {"fa": "درخواستی برای اثبات مالکیت پیدا نشد", "en": "No claim found"},
    "already-claimed": {"fa": "این منبع قبلاً به نام صاحبش ثبت شده است", "en": "This source is already claimed"},
    "claim-expired": {"fa": "مهلت این درخواست تمام شده است", "en": "This claim has expired"},
    "claim-method-unsuitable": {
        "fa": "برای این منبع نمی‌شود از این راه استفاده کرد",
        "en": "This method does not fit this source",
    },
    "claim-verification-failed": {"fa": "کد تأیید پیدا نشد", "en": "The verification code was not found"},
    "verification-unavailable": {
        "fa": "الان نمی‌شود مالکیت را از این راه بررسی کرد",
        "en": "This kind of verification is unavailable now",
    },
    "source-exists": {"fa": "این منبع قبلاً ثبت شده است", "en": "This source already exists"},
    "source-opted-out": {"fa": "این منبع از جریان خارج شده است", "en": "This source has opted out"},
    "policy-gate-failed": {
        "fa": "هنوز اجازهٔ خواندن این منبع ثبت نشده است",
        "en": "The policy of this source does not allow reading it",
    },
    "already-saved": {"fa": "این آگهی قبلاً ذخیره شده است", "en": "This job is already saved"},
    "invalid-pipeline": {"fa": "این چیدمان درست نیست", "en": "This board was not accepted"},
    "file-refused": {"fa": "این فایل را نمی‌شود اضافه کرد", "en": "This file was not accepted"},
    "file-infected": {
        "fa": "در این فایل بدافزار پیدا شد و نگه داشته نشد",
        "en": "Malware was found; the file was not kept",
    },
    "file-limit-reached": {"fa": "هر کارت تا ده فایل نگه می‌دارد", "en": "A card keeps up to ten files"},
    "file-not-found": {"fa": "فایل پیدا نشد", "en": "File not found"},
    "files-off": {"fa": "نگهداری فایل هنوز برای جریان فعال نیست", "en": "Files are not switched on for Jaryan yet"},
    "search-exists": {"fa": "جست‌وجویی با این نام دارید", "en": "You have a search with this name"},
    "search-limit-reached": {"fa": "تا بیست جست‌وجو می‌توانید نگه دارید", "en": "You can keep up to twenty searches"},
    "search-not-found": {"fa": "جست‌وجو پیدا نشد", "en": "Search not found"},
    "feed-not-found": {"fa": "این آدرس تقویم کار نمی‌کند", "en": "This calendar address does not work"},
    "csv-not-read": {"fa": "این فایل CSV خوانده نشد", "en": "This CSV file was not read"},
    "handover-not-found": {"fa": "این لینک دیگر کار نمی‌کند", "en": "This link no longer works"},
    "page-not-read": {"fa": "این صفحه خوانده نشد", "en": "This page was not read"},
    "page-forbidden": {
        "fa": "این سایت اجازهٔ خواندن این صفحه را نمی‌دهد",
        "en": "This site does not allow reading this page",
    },
    "invalid-field": {"fa": "مقدار یکی از فیلدها درست نیست", "en": "A field has a value that does not fit"},
    "already-tracked": {"fa": "این آگهی قبلاً به پیگیری درخواست‌ها اضافه شده است", "en": "This job is already tracked"},
    "alert-quota-exceeded": {"fa": "تعداد هشدارهای فوری به سقف طرح شما رسیده است", "en": "Instant alert limit reached"},
    "tracker-limit-reached": {"fa": "تعداد کارت‌ها به سقف طرح شما رسیده است", "en": "Tracker limit reached"},
    "reminder-limit-reached": {"fa": "یادآورهای فعال شما به سقف رسیده است", "en": "Active reminder limit reached"},
    "channel-not-linked": {"fa": "این راه ارسال هنوز وصل نشده است", "en": "This channel is not linked"},
    "version-conflict": {
        "fa": "این کارت همین حالا در جای دیگری تغییر کرده است",
        "en": "This item was changed somewhere else in the meantime",
    },
    "invalid-time": {"fa": "این زمان درست نیست", "en": "Invalid time"},
    "invalid-filter": {"fa": "این فیلتر درست نیست", "en": "Invalid filter"},
    "invalid-request": {"fa": "این درخواست درست نیست", "en": "Invalid request"},
    "nothing-to-review": {"fa": "این آگهی در نوبت بررسی نیست", "en": "This job has no open review"},
    "assigned-to-another": {"fa": "این مورد به همکار دیگری سپرده شده است", "en": "Assigned to another person"},
    "rate-limited": {"fa": "درخواست‌های زیادی فرستاده‌اید", "en": "Too many requests"},
    "core-unavailable": {"fa": "حساب رسانا الان جواب نمی‌دهد", "en": "Resana accounts are not answering right now"},
    "unauthenticated": {"fa": "اول وارد شوید", "en": "Sign in first"},
    "forbidden": {"fa": "اجازهٔ این کار را ندارید", "en": "You may not do this"},
    "not-found": {"fa": "پیدا نشد", "en": "Not found"},
    "server-error": {"fa": "مشکلی در جریان پیش آمد", "en": "Something went wrong in Jaryan"},
}
_BY_STATUS = {401: "unauthenticated", 403: "forbidden", 404: "not-found", 429: "rate-limited", 503: "core-unavailable"}


class Problem(Exception):
    def __init__(
        self,
        status: int,
        slug: str,
        detail: str | None = None,
        *,
        headers: Mapping[str, str] | None = None,
        **extra: Any,
    ) -> None:
        super().__init__(detail or TITLES.get(slug, {}).get("en", slug))
        self.status, self.slug, self.detail, self.headers, self.extra = status, slug, detail, dict(headers or {}), extra


def get_locale(request: Request) -> str:
    accepted = request.headers.get("accept-language", "").lower()
    return "en" if "en" in accepted and "fa" not in accepted else "fa"


def problem_response(request: Request, problem: Problem) -> JSONResponse:
    titles = TITLES.get(problem.slug, {})
    title = titles.get(get_locale(request)) or problem.slug
    return JSONResponse(
        status_code=problem.status,
        content=jsonable_encoder(
            {
                "type": f"{BASE}/{problem.slug}",
                "title": title,
                "status": problem.status,
                "detail": problem.detail or title,
                "instance": request.url.path,
                **problem.extra,
            }
        ),
        headers=problem.headers,
        media_type="application/problem+json",
    )


def install(app: FastAPI) -> None:
    @app.exception_handler(Problem)
    async def on_problem(request: Request, exc: Problem) -> JSONResponse:
        return problem_response(request, exc)

    @app.exception_handler(HTTPException)
    async def on_http(request: Request, exc: HTTPException) -> JSONResponse:
        slug = _BY_STATUS.get(exc.status_code, "invalid-request")
        return problem_response(request, Problem(exc.status_code, slug, str(exc.detail), headers=exc.headers))

    @app.exception_handler(RequestValidationError)
    async def on_invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
        return problem_response(request, Problem(422, "invalid-request", errors=errors))
