"""Every Jaryan table. The schema is created by the Alembic history in ``services/jaryan-api/alembic``."""

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from jaryan_common.clock import utcnow
from jaryan_common.db import Base

FREE_INSTANT_ALERTS = 3  # plan jaryan-free in deploy/resana/product.yaml
FREE_TRACKER_ITEMS = 50
SCAM_HIDDEN = 0.7  # at or above this a job is never shown
SCAM_FLAGGED = 0.4  # at or above this a person looks at it


def _id() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def _fk(target: str, *, ondelete: str = "CASCADE", nullable: bool = False, unique: bool = False) -> Mapped[Any]:
    return mapped_column(
        UUID(as_uuid=True), ForeignKey(target, ondelete=ondelete), nullable=nullable, index=not unique, unique=unique
    )


def _created() -> Mapped[datetime]:
    return mapped_column(DateTime, default=utcnow, nullable=False)


def _updated() -> Mapped[datetime]:
    return mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class User(Base):
    """The local row behind a Core user id. Names, emails and phones stay in Core."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = _id()
    email: Mapped[str | None] = mapped_column(String(255), unique=True, index=True)
    phone_number: Mapped[str | None] = mapped_column(String(50), unique=True, index=True)
    core_user_id: Mapped[str | None] = mapped_column(String(255), unique=True, index=True)
    role: Mapped[str] = mapped_column(String(50), default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()

    settings: Mapped["UserSettings | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    alerts: Mapped[list["Alert"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    saved_jobs: Mapped[list["SavedJob"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    tracker_items: Mapped[list["TrackerItem"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    reminders: Mapped[list["Reminder"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class UserSettings(Base):
    __tablename__ = "user_settings"

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _fk("users.id", unique=True)
    theme: Mapped[str] = mapped_column(String(20), default="day")
    locale: Mapped[str] = mapped_column(String(10), default="fa")
    timezone: Mapped[str] = mapped_column(String(50), default="Asia/Tehran")
    currency: Mapped[str] = mapped_column(String(20), default="IRR")
    calendar_type: Mapped[str] = mapped_column(String(20), default="jalali")
    # the last limits Core gave for this person; ``None`` means without a limit
    instant_alerts_quota: Mapped[int | None] = mapped_column(Integer, default=FREE_INSTANT_ALERTS)
    tracker_cards_limit: Mapped[int | None] = mapped_column(Integer, default=FREE_TRACKER_ITEMS)
    limits_checked_at: Mapped[datetime | None] = mapped_column(DateTime)
    active_reminders_limit: Mapped[int] = mapped_column(Integer, default=5)
    quiet_hours_start: Mapped[str | None] = mapped_column(String(10), default="23:00")
    quiet_hours_end: Mapped[str | None] = mapped_column(String(10), default="07:30")
    comms_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    preferences: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()

    user: Mapped[User] = relationship(back_populates="settings")


class UserOrg(Base):
    """Which organisations' plans a person's limits come from, so a plan change reaches the right people."""

    __tablename__ = "user_orgs"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    org_id: Mapped[str] = mapped_column(String(255), primary_key=True, index=True)


class UserIntegration(Base):
    """A person's own switch for one source of tracker updates. Off until they turn it on."""

    __tablename__ = "user_integrations"
    __table_args__ = (UniqueConstraint("user_id", "kind", name="uq_user_integration"),)

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    kind: Mapped[str] = mapped_column(String(40))  # core_applications | jooya_applications
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class Employer(Base):
    __tablename__ = "employers"

    id: Mapped[uuid.UUID] = _id()
    name_fa: Mapped[str] = mapped_column(String(255), index=True)
    name_en: Mapped[str | None] = mapped_column(String(255))
    name_key: Mapped[str | None] = mapped_column(String(255), unique=True)  # normalised, for matching
    website_domain: Mapped[str | None] = mapped_column(String(255), index=True)
    aliases: Mapped[list[str] | None] = mapped_column(JSON, default=list)
    channel_handles: Mapped[list[str] | None] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()

    jobs: Mapped[list["CanonicalJob"]] = relationship(back_populates="employer_rel")


class CanonicalJob(Base):
    """One opening, merged from every source that carries it."""

    __tablename__ = "canonical_jobs"
    __table_args__ = (
        Index(
            "ix_canonical_jobs_search_text",
            "search_text",
            postgresql_using="gin",
            postgresql_ops={"search_text": "gin_trgm_ops"},
        ),
    )

    id: Mapped[uuid.UUID] = _id()
    employer_id: Mapped[uuid.UUID | None] = _fk("employers.id", ondelete="SET NULL", nullable=True)
    title: Mapped[str] = mapped_column(String(255), index=True)
    title_original: Mapped[str | None] = mapped_column(String(500))
    company: Mapped[str | None] = mapped_column(String(255), index=True)
    description: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String(255))
    location_city: Mapped[str | None] = mapped_column(String(100), index=True)
    is_remote: Mapped[bool] = mapped_column(Boolean, default=False)
    remote_mode: Mapped[str | None] = mapped_column(String(20))  # remote | hybrid | onsite, None when not stated
    employment_type: Mapped[str | None] = mapped_column(String(50))
    seniority_level: Mapped[str | None] = mapped_column(String(50))
    salary_min: Mapped[int | None] = mapped_column(BigInteger)
    salary_max: Mapped[int | None] = mapped_column(BigInteger)
    salary_currency: Mapped[str | None] = mapped_column(String(10))
    skills: Mapped[list[str] | None] = mapped_column(JSON, default=list)
    search_text: Mapped[str] = mapped_column(Text, default="")
    signature: Mapped[list[int] | None] = mapped_column(JSON)  # MinHash of the text, for near duplicates
    published_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime)
    closed_reason: Mapped[str | None] = mapped_column(String(30))
    scam_score: Mapped[float] = mapped_column(Float, default=0.0)
    quality_tier: Mapped[int] = mapped_column(Integer, default=2)  # 3 verified source, 2 standard, 1 flagged
    source_count: Mapped[int] = mapped_column(Integer, default=1)
    redistribution: Mapped[bool] = mapped_column(Boolean, default=False)
    display_full_text: Mapped[bool] = mapped_column(Boolean, default=False)  # else only a short excerpt is shown
    status: Mapped[str] = mapped_column(String(50), default="active", index=True)  # active | hidden | closed
    version: Mapped[int] = mapped_column(Integer, default=1)
    alerts_checked_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    search_indexed_version: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = _updated()

    employer_rel: Mapped[Employer | None] = relationship(back_populates="jobs")
    reports: Mapped[list["JobReport"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    sources: Mapped[list["JobSource"]] = relationship(back_populates="canonical_job", cascade="all, delete-orphan")
    saved_entries: Mapped[list["SavedJob"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    tracker_items: Mapped[list["TrackerItem"]] = relationship(back_populates="job")


class JobSource(Base):
    """Where a canonical job was seen."""

    __tablename__ = "job_sources"

    id: Mapped[uuid.UUID] = _id()
    canonical_job_id: Mapped[uuid.UUID] = _fk("canonical_jobs.id")
    source_id: Mapped[uuid.UUID | None] = _fk("sources.id", ondelete="SET NULL", nullable=True)
    raw_posting_id: Mapped[uuid.UUID | None] = _fk("raw_postings.id", ondelete="SET NULL", nullable=True)
    source_slug: Mapped[str] = mapped_column(String(100), index=True)
    source_name: Mapped[str] = mapped_column(String(255))
    source_url: Mapped[str] = mapped_column(String(1000))
    source_type: Mapped[str] = mapped_column(String(50), default="web")
    is_canonical: Mapped[bool] = mapped_column(Boolean, default=False)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    raw_snapshot_key: Mapped[str | None] = mapped_column(String(500))

    canonical_job: Mapped[CanonicalJob] = relationship(back_populates="sources")


class JobReport(Base):
    """A person's report against a job."""

    __tablename__ = "job_reports"

    id: Mapped[uuid.UUID] = _id()
    job_id: Mapped[uuid.UUID] = _fk("canonical_jobs.id")
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reason: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    is_anonymous: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(50), default="pending", index=True)  # pending | approved | rejected
    proof_of_work: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = _created()

    job: Mapped[CanonicalJob] = relationship(back_populates="reports")


class ReviewItem(Base):
    """One pass of a job through the staff review queue. A job has at most one open pass."""

    __tablename__ = "review_items"
    __table_args__ = (
        Index(
            "uq_review_item_open",
            "job_id",
            unique=True,
            postgresql_where=text("status <> 'resolved'"),
            sqlite_where=text("status <> 'resolved'"),
        ),
    )

    id: Mapped[uuid.UUID] = _id()
    job_id: Mapped[uuid.UUID] = _fk("canonical_jobs.id")
    origin: Mapped[str] = mapped_column(String(20))  # report | scam_score
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    # pending | in_review | need_info | escalated | resolved
    assigned_to: Mapped[str | None] = mapped_column(String(255), index=True)  # Core user id of the staff member
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime)
    decision: Mapped[str | None] = mapped_column(String(20))
    reason: Mapped[str | None] = mapped_column(Text)
    escalation_notes: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[str | None] = mapped_column(String(255))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    created_at: Mapped[datetime] = _created()

    job: Mapped[CanonicalJob] = relationship()


class JobClick(Base):
    """A click through to a source. The visitor is not recorded."""

    __tablename__ = "job_clicks"

    id: Mapped[uuid.UUID] = _id()
    job_id: Mapped[uuid.UUID] = _fk("canonical_jobs.id")
    job_source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("job_sources.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class SavedJob(Base):
    __tablename__ = "saved_jobs"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_user_job_saved"),)

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    job_id: Mapped[uuid.UUID] = _fk("canonical_jobs.id")
    saved_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    source_url: Mapped[str | None] = mapped_column(String(1000))
    notes: Mapped[str | None] = mapped_column(Text)

    user: Mapped[User] = relationship(back_populates="saved_jobs")
    job: Mapped[CanonicalJob] = relationship(back_populates="saved_entries")


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    name: Mapped[str] = mapped_column(String(255))
    query: Mapped[str | None] = mapped_column(Text)
    filters: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    frequency: Mapped[str] = mapped_column(String(20), default="instant")  # instant | daily | weekly
    channels: Mapped[list[str]] = mapped_column(JSON, default=lambda: ["in_app"])
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    timezone: Mapped[str] = mapped_column(String(50), default="Asia/Tehran")
    daily_hour: Mapped[str | None] = mapped_column(String(10))
    weekly_day: Mapped[str | None] = mapped_column(String(10))
    hourly_cap: Mapped[int] = mapped_column(Integer, default=10)
    estimated_weekly_matches: Mapped[int | None] = mapped_column(Integer)
    last_matched_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_delivered_at: Mapped[datetime | None] = mapped_column(DateTime)
    matches_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()

    user: Mapped[User] = relationship(back_populates="alerts")
    deliveries: Mapped[list["AlertDelivery"]] = relationship(back_populates="alert", cascade="all, delete-orphan")


class AlertDelivery(Base):
    """One matched job for one alert on one channel: written as ``pending``, then really sent or failed."""

    __tablename__ = "alert_deliveries"
    __table_args__ = (UniqueConstraint("alert_id", "job_id", "channel", name="uq_alert_job_channel"),)

    id: Mapped[uuid.UUID] = _id()
    alert_id: Mapped[uuid.UUID] = _fk("alerts.id")
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    job_id: Mapped[uuid.UUID] = _fk("canonical_jobs.id")
    channel: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)  # pending | sent | failed
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = _created()
    sent_at: Mapped[datetime | None] = mapped_column(DateTime)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime)
    clicked_at: Mapped[datetime | None] = mapped_column(DateTime)

    alert: Mapped[Alert] = relationship(back_populates="deliveries")


class TrackerItem(Base):
    __tablename__ = "tracker_items"
    __table_args__ = (UniqueConstraint("user_id", "core_application_id", name="uq_tracker_core_application"),)

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    job_id: Mapped[uuid.UUID | None] = _fk("canonical_jobs.id", ondelete="SET NULL", nullable=True)
    external_url: Mapped[str | None] = mapped_column(String(1000))
    title: Mapped[str] = mapped_column(String(500))
    company_name: Mapped[str | None] = mapped_column(String(255))
    stage: Mapped[str] = mapped_column(String(50), default="saved", index=True)
    # a lane of the person's own board; None: the first of its stage
    lane: Mapped[str | None] = mapped_column(String(20))
    extra: Mapped[dict[str, str] | None] = mapped_column(JSON)  # the person's own fields
    stage_set_by_user: Mapped[bool] = mapped_column(Boolean, default=False)  # then events no longer move it
    applied_at: Mapped[date | None] = mapped_column(Date)
    interview_at: Mapped[datetime | None] = mapped_column(DateTime)
    next_action_at: Mapped[datetime | None] = mapped_column(DateTime)
    notes: Mapped[str | None] = mapped_column(Text)
    tags: Mapped[list[str] | None] = mapped_column(JSON, default=list)
    contact_name: Mapped[str | None] = mapped_column(String(255))
    contact_email: Mapped[str | None] = mapped_column(String(255))
    contact_phone: Mapped[str | None] = mapped_column(String(50))
    resume_version: Mapped[str | None] = mapped_column(String(100))
    origin: Mapped[str] = mapped_column(String(50), default="jaryan")
    core_application_id: Mapped[str | None] = mapped_column(String(255), index=True)
    grant_id: Mapped[str | None] = mapped_column(String(255), index=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()

    user: Mapped[User] = relationship(back_populates="tracker_items")
    job: Mapped[CanonicalJob | None] = relationship(back_populates="tracker_items")
    reminders: Mapped[list["Reminder"]] = relationship(back_populates="tracker_item", cascade="all, delete-orphan")
    activities: Mapped[list["TrackerActivity"]] = relationship(
        back_populates="tracker_item", cascade="all, delete-orphan"
    )


class Pipeline(Base):
    """The board of one person as they arranged it. Without a row it is the board everybody starts with."""

    __tablename__ = "pipelines"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    lanes: Mapped[list[dict[str, Any]]] = mapped_column(JSON)  # key, name, tone, stage; in the order of the board
    fields: Mapped[list[dict[str, Any]]] = mapped_column(JSON)  # key, name, kind, options
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = _updated()


class CardFile(Base):
    """A file of a card. The bytes and their virus scan are Core's; here is only which file belongs to which card."""

    __tablename__ = "card_files"

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    tracker_item_id: Mapped[uuid.UUID] = _fk("tracker_items.id")
    core_file_id: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    content_type: Mapped[str] = mapped_column(String(100))
    size: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = _created()


class SavedSearch(Base):
    """A search a person comes back to. Unlike an alert it sends nothing."""

    __tablename__ = "saved_searches"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_saved_search_name"),)

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    name: Mapped[str] = mapped_column(String(80))
    query: Mapped[str | None] = mapped_column(String(200))
    filters: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = _created()


class DismissedJob(Base):
    """ "Not for me", from the page or the chat. The posting stays public; it no longer comes as news to this person."""

    __tablename__ = "dismissed_jobs"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_dismissed_job"),)

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    job_id: Mapped[uuid.UUID] = _fk("canonical_jobs.id")
    reason: Mapped[str | None] = mapped_column(String(20))  # place | pay | level | company | other
    created_at: Mapped[datetime] = _created()


class FollowUp(Base):
    """A card whose next step is due, or that nobody answered. A row means that it was said, so it is said once."""

    __tablename__ = "follow_ups"
    __table_args__ = (UniqueConstraint("tracker_item_id", "reason", "due_at", name="uq_follow_up"),)

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    tracker_item_id: Mapped[uuid.UUID] = _fk("tracker_items.id")
    reason: Mapped[str] = mapped_column(String(20))  # planned | no_answer
    due_at: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = _created()


class RateCount(Base):
    """Requests of one caller in the current minute. The key is a keyed hash, never a name or an address."""

    __tablename__ = "rate_counts"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    until: Mapped[datetime] = mapped_column(DateTime, index=True)
    count: Mapped[int] = mapped_column(Integer)


class HiddenAdvice(Base):
    """Advice the person called not useful. The key names the record and the date behind it, so new facts ask again."""

    __tablename__ = "hidden_advice"
    __table_args__ = (UniqueConstraint("user_id", "key", name="uq_hidden_advice"),)

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    key: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = _created()


class CalendarFeed(Base):
    """A secret address for a calendar app. Only its hash is kept: a lost address is replaced, not shown again."""

    __tablename__ = "calendar_feeds"

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _fk("users.id", unique=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    locale: Mapped[str] = mapped_column(String(5), default="fa")
    created_at: Mapped[datetime] = _created()


class OfferHandover(Base):
    """An offer on its way to Separ: made by the person's click, readable by that person alone, for 15 minutes."""

    __tablename__ = "offer_handovers"

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    tracker_item_id: Mapped[uuid.UUID] = _fk("tracker_items.id")
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = _created()


class TrackerActivity(Base):
    __tablename__ = "tracker_activities"

    id: Mapped[uuid.UUID] = _id()
    tracker_item_id: Mapped[uuid.UUID] = _fk("tracker_items.id")
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    activity_type: Mapped[str] = mapped_column(String(50))
    from_stage: Mapped[str | None] = mapped_column(String(50))
    to_stage: Mapped[str | None] = mapped_column(String(50))
    field_changed: Mapped[str | None] = mapped_column(String(100))
    old_value: Mapped[str | None] = mapped_column(Text)
    new_value: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created()

    tracker_item: Mapped[TrackerItem] = relationship(back_populates="activities")


class OutsideFact(Base):
    """What another product announced about a person who asked for it: an id, a state and times, nothing else."""

    __tablename__ = "outside_facts"
    __table_args__ = (UniqueConstraint("user_id", "product", "ref_id", name="uq_outside_fact"),)

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    tracker_item_id: Mapped[uuid.UUID | None] = _fk("tracker_items.id", ondelete="SET NULL", nullable=True)
    product: Mapped[str] = mapped_column(String(20))  # core | vaght | sohbat | jooya | vitrin
    ref_id: Mapped[str] = mapped_column(String(80))  # an application, a booking, a session or a résumé version
    state: Mapped[str] = mapped_column(String(20))  # the values are in handlers/outside.py
    starts_at: Mapped[datetime | None] = mapped_column(DateTime)  # known once the person put it on a card
    minutes: Mapped[int | None] = mapped_column(Integer)
    happened_at: Mapped[datetime] = mapped_column(DateTime)
    received_at: Mapped[datetime] = _created()


class Reminder(Base):
    __tablename__ = "reminders"

    id: Mapped[uuid.UUID] = _id()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    tracker_item_id: Mapped[uuid.UUID | None] = _fk("tracker_items.id", nullable=True)
    reminder_type: Mapped[str] = mapped_column(String(30), default="custom")  # custom | interview_24h | interview_2h
    title: Mapped[str] = mapped_column(String(255))
    message: Mapped[str | None] = mapped_column(Text)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    timezone: Mapped[str] = mapped_column(String(50), default="Asia/Tehran")
    channel: Mapped[str] = mapped_column(String(20), default="in_app")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(String(500))
    failed_at: Mapped[datetime | None] = mapped_column(DateTime)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = _created()

    user: Mapped[User] = relationship(back_populates="reminders")
    tracker_item: Mapped[TrackerItem | None] = relationship(back_populates="reminders")


class Source(Base):
    """A site, feed or channel that Jaryan may read, and who runs it once claimed."""

    __tablename__ = "sources"

    id: Mapped[uuid.UUID] = _id()
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    name: Mapped[str] = mapped_column(String(255))
    kind: Mapped[str] = mapped_column(String(30))  # rss | atom | greenhouse | telegram | bale
    access_mode: Mapped[str] = mapped_column(String(30))
    url: Mapped[str] = mapped_column(String(1000))  # the feed, or the channel's t.me address
    domain: Mapped[str | None] = mapped_column(String(255))  # what a DNS or well-known claim is checked against
    channel_handle: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(30), default="pending_review", index=True)
    # pending_review | active | paused | opted_out
    claimed_by: Mapped[str | None] = mapped_column(String(255))  # Core user id
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_fetched_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_error: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()

    policy: Mapped["SourcePolicy | None"] = relationship(
        back_populates="source", uselist=False, cascade="all, delete-orphan"
    )


class SourcePolicy(Base):
    """What a person at Resana decided this source allows. Without a row nothing is fetched."""

    __tablename__ = "source_policies"

    id: Mapped[uuid.UUID] = _id()
    source_id: Mapped[uuid.UUID] = _fk("sources.id", unique=True)
    allowed_access_modes: Mapped[list[str]] = mapped_column(JSON, default=list)
    robots_allowed: Mapped[bool] = mapped_column(Boolean, default=False)
    tos_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    redistribution: Mapped[bool] = mapped_column(Boolean, default=False)
    display_full_text: Mapped[bool] = mapped_column(Boolean, default=False)
    requests_per_minute: Mapped[int] = mapped_column(Integer, default=10)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()

    source: Mapped[Source] = relationship(back_populates="policy")


class RawPosting(Base):
    """A posting as a source gave it, waiting for the normalizer."""

    __tablename__ = "raw_postings"
    __table_args__ = (UniqueConstraint("source_id", "external_id", name="uq_raw_posting"),)

    id: Mapped[uuid.UUID] = _id()
    source_id: Mapped[uuid.UUID] = _fk("sources.id")
    external_id: Mapped[str] = mapped_column(String(255))
    url: Mapped[str] = mapped_column(String(1000))
    title: Mapped[str] = mapped_column(String(500))
    company: Mapped[str | None] = mapped_column(String(255))
    location: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    content_hash: Mapped[str] = mapped_column(String(64))
    snapshot_key: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)  # pending | done | failed
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(String(500))
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime)


class SourceClaim(Base):
    __tablename__ = "source_claims"

    id: Mapped[uuid.UUID] = _id()
    source_id: Mapped[uuid.UUID] = _fk("sources.id")
    core_user_id: Mapped[str] = mapped_column(String(255), index=True)
    method: Mapped[str] = mapped_column(String(20))
    code: Mapped[str] = mapped_column(String(64))  # the claimant publishes it, so it is not a secret
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)  # pending | verified | expired
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = _created()


class SourceOptOut(Base):
    __tablename__ = "source_opt_outs"

    id: Mapped[uuid.UUID] = _id()
    source_id: Mapped[uuid.UUID] = _fk("sources.id")
    core_user_id: Mapped[str] = mapped_column(String(255), index=True)
    reason: Mapped[str | None] = mapped_column(Text)
    jobs_closed: Mapped[int] = mapped_column(Integer, default=0)
    completed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class OutboxEvent(Base):
    """A CloudEvent waiting to be published. ``payload`` is the whole event."""

    __tablename__ = "outbox_events"

    id: Mapped[uuid.UUID] = _id()
    event_type: Mapped[str] = mapped_column(String(100), index=True)
    aggregate_type: Mapped[str] = mapped_column(String(50))
    aggregate_id: Mapped[str] = mapped_column(String(255))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    published: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    set_aside_at: Mapped[datetime | None] = mapped_column(DateTime)  # it can never be sent; last_error says why


class ToolCall(Base):
    """An assistant's change under the ``Idempotency-Key`` it came with. ``key`` is a hash of the tool, that key and
    the input. Without an ``answer`` it still runs. Rows live for a day."""

    __tablename__ = "tool_calls"

    core_user_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    answer: Mapped[dict[str, Any] | None] = mapped_column(JSON(none_as_null=True))
    started_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class ProcessedEvent(Base):
    """An event already handled. ``pending_answer`` is a DSR result that Core has not taken yet, or a whole data
    request (``{"event": …}``) that could not be done yet. ``last_error`` stays on an event that was passed over."""

    __tablename__ = "processed_events"

    event_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(100))
    pending_answer: Mapped[dict[str, Any] | None] = mapped_column(JSON(none_as_null=True))
    last_error: Mapped[str | None] = mapped_column(String(500))
    processed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
