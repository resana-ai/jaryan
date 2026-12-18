"""Probes shared by the services. Alive: the process answers. Ready: the database does too."""

import asyncio
import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from jaryan_common.db import get_engine

logger = logging.getLogger(__name__)


def health_router(service: str) -> APIRouter:
    router = APIRouter(tags=["Health"])

    @router.get("/livez")
    async def live() -> dict[str, str]:
        return {"status": "alive", "service": service}

    @router.get("/readyz")
    @router.get("/healthz", include_in_schema=False)
    async def ready() -> JSONResponse:
        try:
            async with asyncio.timeout(3), get_engine().connect() as connection:
                await connection.execute(text("SELECT 1"))
        except Exception as exc:  # noqa: BLE001 - whatever is wrong, this instance cannot serve
            logger.warning("the database does not answer: %s", type(exc).__name__)
            return JSONResponse({"status": "unavailable", "database": "down"}, status_code=503)
        return JSONResponse({"status": "ready", "database": "up"})

    return router
