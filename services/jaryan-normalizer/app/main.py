"""The normalizer: turns waiting raw postings into canonical jobs. It has probes and no other routes."""

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from jaryan_common.background import every, running
from jaryan_common.db import dispose, session_factory
from jaryan_common.health import health_router
from jaryan_common.production import check

from app.pipeline.expire import expire
from app.pipeline.processor import drain


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    async with running(
        every(2, "normalising", lambda: drain(session_factory())),
        every(3600, "expiry", lambda: expire(session_factory())),
    ):
        yield
    await dispose()


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
check()
app = FastAPI(title="Jaryan Normalizer", version="0.1.0", lifespan=lifespan)
app.include_router(health_router("jaryan-normalizer"))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8004")))  # noqa: S104 - in a container
