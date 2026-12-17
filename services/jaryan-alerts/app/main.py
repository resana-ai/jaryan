"""The alerts worker: matches new jobs with alerts and delivers them. It has probes and no other routes."""

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from jaryan_common.background import every, running
from jaryan_common.core_client import get_core_client
from jaryan_common.db import dispose, session_factory
from jaryan_common.health import health_router
from jaryan_common.production import check

from app.delivery.notifier import deliver_all
from app.matcher import match_all


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    core = get_core_client()
    async with running(
        every(5, "matching", lambda: match_all(session_factory())),
        every(15, "delivery", lambda: deliver_all(session_factory(), core)),
    ):
        yield
    await core.aclose()
    await dispose()


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
check(core=True, public=("PUBLIC_WEB_URL",))
app = FastAPI(title="Jaryan Alerts", version="0.1.0", lifespan=lifespan)
app.include_router(health_router("jaryan-alerts"))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8003")))  # noqa: S104 - in a container
