"""The Jaryan API. The schema comes from Alembic; background work runs in ``python -m app.worker``."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from jaryan_common import errors
from jaryan_common.core_client import get_core_client
from jaryan_common.db import dispose
from jaryan_common.health import health_router
from jaryan_common.limits import Limits
from jaryan_common.production import check
from starlette.routing import Route
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import settings
from app.handlers import router as v1
from app.mcp import build_mcp, metadata_router


class McpAddress:
    """Serves the MCP server at one address. A mount answers 404 behind a path prefix (``ROOT_PATH``)."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        await self._app({**scope, "root_path": "", "path": "/"}, receive, send)


def create_app() -> FastAPI:
    mcp_server, mcp_app = build_mcp()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        async with mcp_server.session_manager.run():
            yield
        if settings.OPENSEARCH_URL:
            from app.search.client import get_opensearch_client

            await get_opensearch_client().close()
        await get_core_client().aclose()
        await dispose()

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Openings from many sources, alerts and an application tracker.",
        root_path=settings.ROOT_PATH,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_ORIGINS,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "Accept-Language", "If-Match", "X-Resana-Org"],
        expose_headers=["ETag"],
    )
    app.add_middleware(Limits, max_body=11 * 1024 * 1024)  # a card's file is 10 MB at most
    errors.install(app)
    app.include_router(v1, prefix="/v1")
    app.include_router(health_router("jaryan-api"))
    app.include_router(metadata_router)
    for path in ("/mcp", "/mcp/"):
        app.router.routes.append(Route(path, endpoint=McpAddress(mcp_app)))
    return app


check("ALLOWED_ORIGINS", core=True, public=("CORE_ISSUER", "PUBLIC_API_URL", "PUBLIC_WEB_URL"))
app = create_app()


if __name__ == "__main__":
    import uvicorn

    # without an access log: its addresses hold search words and the secret of a calendar feed
    uvicorn.run(app, host=settings.HOST, port=settings.PORT, access_log=False)
