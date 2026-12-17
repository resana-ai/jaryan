"""Leaving Jaryan for the page a job came from. The click is counted, the visitor is not recorded."""

import uuid

from fastapi import APIRouter, Request, status
from fastapi.responses import RedirectResponse
from jaryan_common.errors import Problem
from jaryan_common.models import JobClick, JobSource
from jaryan_common.pace import allow
from pydantic import BaseModel

from app.core.deps import Db, parse_id
from app.services import jobs as service

router = APIRouter(tags=["Clickout"])

CLICK_RATE_LIMIT = 30  # clicks
CLICK_WINDOW_SECONDS = 60


class ClickTrackRequest(BaseModel):
    source_id: str | None = None


class ClickTrackResponse(BaseModel):
    redirect_url: str
    job_id: str
    source_id: str


async def _click(db: Db, request: Request, job_id: str, source_id: str | None) -> tuple[uuid.UUID, JobSource]:
    # uvicorn resolves the forwarded address for proxies it trusts; a header the visitor sent is not believed
    address = request.client.host if request.client else "unknown"
    await allow(db, "click", address, most=CLICK_RATE_LIMIT, seconds=CLICK_WINDOW_SECONDS)
    job = await service.get_visible(db, parse_id(job_id, "job-not-found"))
    source = service.best_source(job, source_id)
    if source is None:
        raise Problem(404, "source-not-found")
    db.add(JobClick(job_id=job.id, job_source_id=source.id))
    return job.id, source


@router.post("/jobs/{job_id}/click", response_model=ClickTrackResponse)
@router.post("/jobs/{job_id}/clickout", response_model=ClickTrackResponse, include_in_schema=False)
async def track_click(
    job_id: str, request: Request, db: Db, body: ClickTrackRequest | None = None
) -> ClickTrackResponse:
    ident, source = await _click(db, request, job_id, body.source_id if body else None)
    return ClickTrackResponse(redirect_url=source.source_url, job_id=str(ident), source_id=str(source.id))


@router.get("/jobs/{job_id}/out")
@router.get("/clickout/{job_id}", include_in_schema=False)
async def redirect_out(job_id: str, request: Request, db: Db, source_id: str | None = None) -> RedirectResponse:
    _, source = await _click(db, request, job_id, source_id)
    return RedirectResponse(source.source_url, status_code=status.HTTP_307_TEMPORARY_REDIRECT)
