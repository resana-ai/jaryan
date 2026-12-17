"""What a job looks like outside. Money is in the currency the posting states, and what it does not state is null."""

from pydantic import BaseModel

from app.schemas.types import Utc


class JobSourceCard(BaseModel):
    id: str
    source_slug: str
    source_name: str
    source_url: str
    is_canonical: bool
    location: str | None = None
    salary_min_irr: int | None = None
    salary_max_irr: int | None = None
    processed_at: Utc | None = None
    last_seen_at: Utc | None = None


class JobCard(BaseModel):
    id: str
    title: str
    company: str | None
    employer_id: str | None
    location_city: str | None
    is_remote: bool
    remote_mode: str | None
    employment_type: str | None
    seniority_level: str | None
    salary_min: int | None
    salary_max: int | None
    salary_currency: str | None
    skills: list[str]
    published_at: Utc
    first_seen_at: Utc
    source_count: int
    flags: list[str]
    url: str
    sources: list[JobSourceCard]


class EmployerCard(BaseModel):
    id: str
    name_fa: str
    name_en: str | None
    website_domain: str | None


class JobWarning(BaseModel):
    rule: str
    quote: str  # the words of the posting


class JobDetails(JobCard):
    status: str
    closed_at: Utc | None
    closed_reason: str | None
    location: str | None
    description: str | None
    description_mode: str  # full | summary
    quality_tier: str
    employer: EmployerCard | None
    out_url: str
    warnings: list[JobWarning]


class FacetItem(BaseModel):
    value: str
    count: int


class JobFacets(BaseModel):
    cities: list[FacetItem] = []
    seniority_levels: list[FacetItem] = []
    remote_count: int = 0


class JobSearchResponse(BaseModel):
    jobs: list[JobCard]
    total: int
    page: int
    page_size: int
    facets: JobFacets
