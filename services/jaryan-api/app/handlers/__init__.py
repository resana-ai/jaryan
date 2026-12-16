from fastapi import APIRouter

from app.handlers import (
    advice,
    alerts,
    clickout,
    feeds,
    files,
    jobs,
    me,
    offers,
    outside,
    pipeline,
    reminders,
    report,
    review,
    saved,
    searches,
    settings,
    tracker,
    wider,
)

router = APIRouter()
for module in (
    jobs,
    wider,
    clickout,
    alerts,
    searches,
    outside,
    offers,
    files,
    feeds,
    advice,
    report,
    pipeline,
    tracker,
    saved,
    settings,
    reminders,
    me,
    review,
):
    router.include_router(module.router)
