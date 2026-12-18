"""The sources service: the public list, claims, opt-outs, staff routes, and the collector beside them."""

import json
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from jaryan_common import errors
from jaryan_common.background import every, running
from jaryan_common.core_client import get_core_client
from jaryan_common.db import dispose, session_factory
from jaryan_common.health import health_router
from jaryan_common.limits import Limits
from jaryan_common.production import check

from app.collector import collect_due
from app.handlers import catalog, claims, ops, optout, read
from app.storage.s3 import StorageError, get_storage

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    if storage := get_storage():
        try:
            await storage.ensure_retention()
        except StorageError as exc:
            logger.error("the 90-day rule of the snapshot bucket was not set: %s", exc)
    async with running(every(60, "collecting", lambda: collect_due(session_factory()))):
        yield
    await get_core_client().aclose()
    await dispose()


def create_app() -> FastAPI:
    app = FastAPI(title="Jaryan Sources", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=json.loads(os.environ.get("ALLOWED_ORIGINS", '["http://localhost:3310"]')),
        allow_methods=["GET", "POST", "PUT", "PATCH"],
        allow_headers=["Authorization", "Content-Type", "Accept-Language"],
    )
    app.add_middleware(Limits, max_body=1024 * 1024)
    errors.install(app)
    app.include_router(health_router("jaryan-sources"))
    for handler in (ops, claims, optout, read, catalog):
        app.include_router(handler.router, prefix="/v1")
    return app


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
check("ALLOWED_ORIGINS", core=True, public=("CORE_ISSUER", "PUBLIC_WEB_URL"))
app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8001")), access_log=False)  # noqa: S104 - in a container
