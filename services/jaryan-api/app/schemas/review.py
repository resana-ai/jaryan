from pydantic import BaseModel

from app.schemas.types import Utc


class ReportDetails(BaseModel):
    """Who reported is never shown, to staff either."""

    id: str
    reason: str
    description: str | None
    created_at: Utc


class ReviewQueueItem(BaseModel):
    review_id: str
    job_id: str
    job_title: str
    job_company: str | None
    job_location: str | None
    job_description: str | None
    job_status: str
    job_published_at: Utc
    job_scam_score: float
    job_quality_tier: str
    job_source_count: int
    job_source_urls: list[str]
    origin: str  # report | scam_score
    reports_count: int
    unique_reporters: int
    first_report_at: Utc | None
    latest_report_at: Utc | None
    report_reasons: list[str]
    reports: list[ReportDetails]
    priority_score: float
    urgency_level: str  # low | medium | high | critical
    current_status: str  # pending | in_review | need_info | escalated
    assigned_to: str | None  # Core user id
    assigned_at: Utc | None
    notes: str | None
    escalation_notes: str | None
    created_at: Utc


class ReviewStats(BaseModel):
    total_pending: int
    assigned_to_me: int
    critical_urgency: int
    high_urgency: int
    medium_urgency: int
    low_urgency: int
    avg_resolution_time_hours: float | None  # null until something was resolved in the last 30 days
    daily_reviews_completed: int
    weekly_reviews_completed: int
