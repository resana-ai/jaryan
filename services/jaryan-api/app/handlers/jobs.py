"""Job search and details. Reading public postings needs no sign-in."""

from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, status
from jaryan_common.core_auth import Principal, require_service
from jaryan_common.errors import Problem
from jaryan_common.matching import JobFilters, RemoteMode, Window
from jaryan_common.models import JobReport
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select

from app.core.deps import Db, JobsReader, parse_id
from app.schemas.jobs import JobDetails, JobSearchResponse
from app.services import jobs as service
from app.services import people, review, sentence

router = APIRouter(prefix="/jobs", tags=["Jobs"])
Many = Annotated[list[str] | None, Query(max_length=20)]


class JobSearchRequest(BaseModel):
    query: str | None = Field(default=None, max_length=500)
    filters: JobFilters = Field(default_factory=JobFilters)
    sort: service.Sort = "relevance"
    page: int = Field(default=1, ge=1, le=500)
    page_size: int = Field(default=20, ge=1, le=100)


@router.get("", response_model=JobSearchResponse)
@router.get("/search", response_model=JobSearchResponse, include_in_schema=False)
async def list_jobs(
    db: Db,
    q: Annotated[str | None, Query(max_length=500)] = None,
    query: Annotated[str | None, Query(max_length=500, description="The same as q")] = None,
    location_city: Many = None,
    remote_mode: Annotated[list[RemoteMode] | None, Query()] = None,
    is_remote: bool | None = None,
    seniority_level: Many = None,
    employment_type: Many = None,
    skills: Many = None,
    salary_min: Annotated[int | None, Query(ge=0)] = None,
    salary_max: Annotated[int | None, Query(ge=0)] = None,
    posted_within: Window | None = None,
    posted_after: datetime | None = None,
    company: str | None = None,
    employer_id: str | None = None,
    sort: service.Sort = "relevance",
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> JobSearchResponse:
    given: dict[str, Any] = {
        "location_city": location_city,
        "remote_mode": remote_mode,
        "is_remote": is_remote,
        "seniority_level": seniority_level,
        "employment_type": employment_type,
        "skills": skills,
        "salary_min": salary_min,
        "salary_max": salary_max,
        "posted_within": posted_within,
        "posted_after": posted_after,
        "company": company,
        "employer_id": employer_id,
    }
    try:
        filters = JobFilters(**given)
    except ValidationError as exc:
        raise Problem(422, "invalid-filter", str(exc.errors()[0]["msg"])) from exc
    return await service.search(db, query=q or query, filters=filters, sort=sort, page=page, page_size=page_size)


@router.post("/search", response_model=JobSearchResponse)
async def search_jobs(body: JobSearchRequest, db: Db) -> JobSearchResponse:
    """The same search, for filters too long for an address."""
    return await service.search(
        db, query=body.query, filters=body.filters, sort=body.sort, page=body.page, page_size=body.page_size
    )


class Sentence(BaseModel):
    text: str = Field(min_length=2, max_length=300)


class SentenceRead(BaseModel):
    query: str | None
    filters: JobFilters
    skipped: list[str]  # parts that no filter fits, in the person's words


@router.post("/read-sentence", response_model=SentenceRead)
async def read_sentence(body: Sentence) -> SentenceRead:
    """A sentence as search words and filters, by rules and without a language model. Nothing is searched or stored."""
    return SentenceRead.model_validate(sentence.read(body.text))


class BatchIn(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=100)


@router.post("/batch-get", response_model=dict[str, JobDetails | None])
async def batch_get(
    body: BatchIn, db: Db, _: Annotated[Principal, Depends(require_service("jaryan.jobs:read"))]
) -> dict[str, JobDetails | None]:
    """For Core and sibling products, after a ``jaryan.job.*`` event."""
    return await service.batch(db, body.ids)


@router.get("/{job_id}", response_model=JobDetails)
async def get_job(job_id: str, db: Db) -> JobDetails:
    return await service.read_details(db, parse_id(job_id, "job-not-found"))


class ReportIn(BaseModel):
    reason: Literal["scam", "discriminatory", "wrong_info", "duplicate", "closed", "wrong_merge"]
    description: str | None = Field(default=None, max_length=2000)
    anonymous: bool = False


class ReportOut(BaseModel):
    id: str
    status: str


@router.post(
    "/{job_id}/reports",
    response_model=ReportOut,
    status_code=status.HTTP_201_CREATED,
    responses={
        409: {
            "description": (
                "The same person already has a pending report on this job for this reason, with a different "
                "privacy selection (report-already-anonymous or report-not-anonymous) or description "
                "(report-text-changed). The original report and review are unchanged."
            ),
            "content": {
                "application/problem+json": {
                    "schema": {
                        "type": "object",
                        "required": ["type", "title", "status"],
                        "properties": {
                            "type": {"type": "string"},
                            "title": {"type": "string"},
                            "status": {"type": "integer", "enum": [409]},
                        },
                    }
                }
            },
        },
    },
)
async def report_job(job_id: str, body: ReportIn, db: Db, principal: JobsReader) -> ReportOut:
    """Add one pending report per person, job and reason to the staff review queue.

    Repeating the same privacy choice and text returns the existing ID. Marking a report
    anonymous retains an internal account reference for duplicate checks.
    """
    job = await service.get_visible(db, parse_id(job_id, "job-not-found"))
    user = await people.local_user(db, principal, lock=True)
    report = (
        await db.execute(
            select(JobReport).where(
                JobReport.job_id == job.id,
                JobReport.user_id == user.id,
                JobReport.reason == body.reason,
                JobReport.status == "pending",
            )
        )
    ).scalar_one_or_none()
    if report is not None:
        # A prior request only confirms the same statement and privacy choice.
        if report.is_anonymous != body.anonymous:
            raise Problem(409, "report-already-anonymous" if report.is_anonymous else "report-not-anonymous")
        if report.description != body.description:
            raise Problem(409, "report-text-changed")
    else:
        report = JobReport(
            job_id=job.id,
            user_id=user.id,
            reason=body.reason,
            description=body.description,
            is_anonymous=body.anonymous,
            status="pending",
        )
        db.add(report)
        await db.flush()
        await review.open_item(db, job.id, origin="report")
    return ReportOut(id=str(report.id), status=report.status)
