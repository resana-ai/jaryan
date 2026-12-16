"""One database for every service: sources, raw postings, claims, review queue, integrations and event bookkeeping

Revision ID: 0002_shared_pipeline
Revises: 0001_initial_schema
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_shared_pipeline"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)
NOW = sa.func.now()


def _id() -> sa.Column:
    return sa.Column("id", UUID, primary_key=True)


def _ts(name: str, *, nullable: bool = False) -> sa.Column:
    return sa.Column(name, sa.DateTime(), server_default=None if nullable else NOW, nullable=nullable)


def _fk(name: str, target: str, *, ondelete: str = "CASCADE", nullable: bool = False) -> sa.Column:
    return sa.Column(name, UUID, sa.ForeignKey(target, ondelete=ondelete), nullable=nullable)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    # people
    op.alter_column("user_settings", "instant_alerts_quota", server_default="3", nullable=True)
    op.alter_column("user_settings", "tracker_cards_limit", server_default="50", nullable=True)
    op.add_column("user_settings", _ts("limits_checked_at", nullable=True))
    op.create_table(
        "user_orgs",
        sa.Column("user_id", UUID, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("org_id", sa.String(255), primary_key=True),
    )
    op.create_index("ix_user_orgs_org_id", "user_orgs", ["org_id"])
    op.create_table(
        "user_integrations",
        _id(),
        _fk("user_id", "users.id"),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default="true", nullable=False),
        _ts("created_at"),
        _ts("updated_at"),
        sa.UniqueConstraint("user_id", "kind", name="uq_user_integration"),
    )
    op.create_index("ix_user_integrations_user_id", "user_integrations", ["user_id"])

    # sources
    op.create_table(
        "sources",
        _id(),
        sa.Column("slug", sa.String(100), nullable=False, unique=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("access_mode", sa.String(30), nullable=False),
        sa.Column("url", sa.String(1000), nullable=False),
        sa.Column("domain", sa.String(255)),
        sa.Column("channel_handle", sa.String(100)),
        sa.Column("status", sa.String(30), server_default="pending_review", nullable=False),
        sa.Column("claimed_by", sa.String(255)),
        _ts("claimed_at", nullable=True),
        _ts("last_fetched_at", nullable=True),
        sa.Column("last_error", sa.String(500)),
        _ts("created_at"),
        _ts("updated_at"),
    )
    op.create_index("ix_sources_status", "sources", ["status"])
    op.create_table(
        "source_policies",
        _id(),
        sa.Column("source_id", UUID, sa.ForeignKey("sources.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("allowed_access_modes", sa.JSON(), nullable=False),
        sa.Column("robots_allowed", sa.Boolean(), server_default="false", nullable=False),
        _ts("tos_reviewed_at", nullable=True),
        sa.Column("redistribution", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("display_full_text", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("requests_per_minute", sa.Integer(), server_default="10", nullable=False),
        _ts("created_at"),
        _ts("updated_at"),
    )
    op.create_table(
        "raw_postings",
        _id(),
        _fk("source_id", "sources.id"),
        sa.Column("external_id", sa.String(255), nullable=False),
        sa.Column("url", sa.String(1000), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("company", sa.String(255)),
        sa.Column("location", sa.String(255)),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        _ts("published_at", nullable=True),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("snapshot_key", sa.String(500)),
        sa.Column("status", sa.String(20), server_default="pending", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error", sa.String(500)),
        _ts("fetched_at"),
        _ts("last_seen_at"),
        _ts("processed_at", nullable=True),
        sa.UniqueConstraint("source_id", "external_id", name="uq_raw_posting"),
    )
    op.create_index("ix_raw_postings_source_id", "raw_postings", ["source_id"])
    op.create_index("ix_raw_postings_status", "raw_postings", ["status"])
    op.create_table(
        "source_claims",
        _id(),
        _fk("source_id", "sources.id"),
        sa.Column("core_user_id", sa.String(255), nullable=False),
        sa.Column("method", sa.String(20), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("status", sa.String(20), server_default="pending", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        _ts("verified_at", nullable=True),
        _ts("created_at"),
    )
    op.create_table(
        "source_opt_outs",
        _id(),
        _fk("source_id", "sources.id"),
        sa.Column("core_user_id", sa.String(255), nullable=False),
        sa.Column("reason", sa.Text()),
        sa.Column("jobs_closed", sa.Integer(), server_default="0", nullable=False),
        _ts("completed_at"),
    )
    for table in ("source_claims", "source_opt_outs"):
        op.create_index(f"ix_{table}_source_id", table, ["source_id"])
        op.create_index(f"ix_{table}_core_user_id", table, ["core_user_id"])
    op.create_index("ix_source_claims_status", "source_claims", ["status"])

    # jobs
    op.add_column("employers", sa.Column("name_key", sa.String(255)))
    op.create_unique_constraint("employers_name_key_key", "employers", ["name_key"])
    for column in ("salary_min", "salary_max"):
        op.alter_column("canonical_jobs", column, type_=sa.BigInteger())
    # a value that the posting did not state is not stated here either
    op.alter_column("canonical_jobs", "employment_type", server_default=None)
    op.alter_column("canonical_jobs", "salary_currency", server_default=None)
    op.add_column("canonical_jobs", sa.Column("remote_mode", sa.String(20)))
    op.add_column("canonical_jobs", sa.Column("search_text", sa.Text(), server_default="", nullable=False))
    op.add_column("canonical_jobs", sa.Column("signature", sa.JSON()))
    op.add_column("canonical_jobs", sa.Column("closed_reason", sa.String(30)))
    op.add_column("canonical_jobs", sa.Column("redistribution", sa.Boolean(), server_default="false", nullable=False))
    op.add_column(
        "canonical_jobs", sa.Column("display_full_text", sa.Boolean(), server_default="false", nullable=False)
    )
    op.alter_column("canonical_jobs", "quality_tier", server_default="2")
    op.add_column("canonical_jobs", sa.Column("version", sa.Integer(), server_default="1", nullable=False))
    op.add_column("canonical_jobs", _ts("alerts_checked_at", nullable=True))
    op.add_column(
        "canonical_jobs", sa.Column("search_indexed_version", sa.Integer(), server_default="0", nullable=False)
    )
    op.add_column("canonical_jobs", _ts("updated_at"))
    op.execute(
        "UPDATE canonical_jobs SET search_text = lower(translate(concat_ws(' ', title, company, location_city, "
        "skills::text, description), 'يك' || chr(8204), 'یک ')), remote_mode = CASE WHEN is_remote THEN 'remote' END, "
        "quality_tier = 2, alerts_checked_at = now()"
    )
    op.create_index("ix_canonical_jobs_alerts_checked_at", "canonical_jobs", ["alerts_checked_at"])
    op.create_index(
        "ix_canonical_jobs_search_text",
        "canonical_jobs",
        ["search_text"],
        postgresql_using="gin",
        postgresql_ops={"search_text": "gin_trgm_ops"},
    )
    op.add_column("job_sources", _fk("source_id", "sources.id", ondelete="SET NULL", nullable=True))
    op.add_column("job_sources", _fk("raw_posting_id", "raw_postings.id", ondelete="SET NULL", nullable=True))
    op.create_index("ix_job_sources_source_id", "job_sources", ["source_id"])
    op.create_index("ix_job_sources_raw_posting_id", "job_sources", ["raw_posting_id"])
    op.create_table(
        "review_items",
        _id(),
        _fk("job_id", "canonical_jobs.id"),
        sa.Column("origin", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), server_default="pending", nullable=False),
        sa.Column("assigned_to", sa.String(255)),
        _ts("assigned_at", nullable=True),
        sa.Column("decision", sa.String(20)),
        sa.Column("reason", sa.Text()),
        sa.Column("escalation_notes", sa.Text()),
        sa.Column("reviewed_by", sa.String(255)),
        _ts("reviewed_at", nullable=True),
        _ts("created_at"),
    )
    for column in ("job_id", "status", "assigned_to", "reviewed_at"):
        op.create_index(f"ix_review_items_{column}", "review_items", [column])
    op.create_index(
        "uq_review_item_open", "review_items", ["job_id"], unique=True, postgresql_where=sa.text("status <> 'resolved'")
    )
    op.create_table(
        "job_clicks",
        _id(),
        _fk("job_id", "canonical_jobs.id"),
        _fk("job_source_id", "job_sources.id", ondelete="SET NULL", nullable=True),
        _ts("created_at"),
    )
    op.create_index("ix_job_clicks_job_id", "job_clicks", ["job_id"])
    op.create_index("ix_job_clicks_created_at", "job_clicks", ["created_at"])
    op.add_column("saved_jobs", sa.Column("notes", sa.Text()))

    # alerts
    op.execute(
        "DELETE FROM alert_deliveries a USING alert_deliveries b WHERE a.alert_id = b.alert_id "
        "AND a.job_id = b.job_id AND a.channel = b.channel AND a.id > b.id"
    )
    op.create_unique_constraint("uq_alert_job_channel", "alert_deliveries", ["alert_id", "job_id", "channel"])
    op.alter_column("alert_deliveries", "status", server_default="pending")
    op.alter_column("alert_deliveries", "sent_at", server_default=None, nullable=True)
    op.add_column("alert_deliveries", sa.Column("attempts", sa.Integer(), server_default="0", nullable=False))
    op.add_column("alert_deliveries", sa.Column("error", sa.String(500)))
    op.add_column("alert_deliveries", _ts("created_at"))
    op.create_index("ix_alert_deliveries_status", "alert_deliveries", ["status"])

    # tracker
    op.add_column("tracker_items", sa.Column("stage_set_by_user", sa.Boolean(), server_default="false", nullable=False))
    op.add_column("tracker_items", sa.Column("core_application_id", sa.String(255)))
    op.add_column("tracker_items", sa.Column("grant_id", sa.String(255)))
    op.create_unique_constraint("uq_tracker_core_application", "tracker_items", ["user_id", "core_application_id"])
    op.create_index("ix_tracker_items_core_application_id", "tracker_items", ["core_application_id"])
    op.create_index("ix_tracker_items_grant_id", "tracker_items", ["grant_id"])
    op.add_column("reminders", sa.Column("reminder_type", sa.String(30), server_default="custom", nullable=False))
    op.add_column("reminders", sa.Column("attempts", sa.Integer(), server_default="0", nullable=False))
    op.add_column("reminders", sa.Column("last_error", sa.String(500)))
    op.add_column("reminders", _ts("failed_at", nullable=True))

    # events
    op.drop_column("outbox_events", "retry_count")
    op.add_column("outbox_events", sa.Column("attempts", sa.Integer(), server_default="0", nullable=False))
    op.add_column("outbox_events", sa.Column("last_error", sa.String(500)))
    # rows from before were never published and are not CloudEvents, so no consumer could read them
    op.execute("DELETE FROM outbox_events WHERE payload->>'specversion' IS NULL")
    op.create_table(
        "processed_events",
        sa.Column("event_id", sa.String(255), primary_key=True),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("pending_answer", sa.JSON()),
        _ts("processed_at"),
    )


def downgrade() -> None:
    op.drop_table("processed_events")
    op.drop_column("outbox_events", "last_error")
    op.drop_column("outbox_events", "attempts")
    op.add_column("outbox_events", sa.Column("retry_count", sa.String(50), server_default="0"))
    for column in ("failed_at", "last_error", "attempts", "reminder_type"):
        op.drop_column("reminders", column)
    op.drop_constraint("uq_tracker_core_application", "tracker_items")
    for column in ("grant_id", "core_application_id", "stage_set_by_user"):
        op.drop_column("tracker_items", column)
    op.drop_constraint("uq_alert_job_channel", "alert_deliveries")
    op.execute("UPDATE alert_deliveries SET sent_at = created_at WHERE sent_at IS NULL")
    op.alter_column("alert_deliveries", "sent_at", server_default=NOW, nullable=False)
    op.drop_index("ix_alert_deliveries_status", "alert_deliveries")
    op.alter_column("alert_deliveries", "status", server_default="sent")
    for column in ("created_at", "error", "attempts"):
        op.drop_column("alert_deliveries", column)
    op.drop_column("saved_jobs", "notes")
    op.drop_table("job_clicks")
    op.drop_table("review_items")
    op.drop_column("job_sources", "raw_posting_id")
    op.drop_column("job_sources", "source_id")
    for column in (
        "updated_at",
        "search_indexed_version",
        "alerts_checked_at",
        "version",
        "display_full_text",
        "redistribution",
        "closed_reason",
        "signature",
        "search_text",
        "remote_mode",
    ):
        op.drop_column("canonical_jobs", column)
    op.alter_column("canonical_jobs", "quality_tier", server_default="1")
    op.alter_column("canonical_jobs", "salary_currency", server_default="IRR")
    op.alter_column("canonical_jobs", "employment_type", server_default="full_time")
    for column in ("salary_min", "salary_max"):
        op.alter_column("canonical_jobs", column, type_=sa.Integer())
    op.drop_constraint("employers_name_key_key", "employers")
    op.drop_column("employers", "name_key")
    for table in ("source_opt_outs", "source_claims", "raw_postings", "source_policies", "sources"):
        op.drop_table(table)
    op.drop_table("user_integrations")
    op.drop_table("user_orgs")
    op.drop_column("user_settings", "limits_checked_at")
    op.execute("UPDATE user_settings SET instant_alerts_quota = coalesce(instant_alerts_quota, 1)")
    op.execute("UPDATE user_settings SET tracker_cards_limit = coalesce(tracker_cards_limit, 25)")
    op.alter_column("user_settings", "tracker_cards_limit", server_default="25", nullable=False)
    op.alter_column("user_settings", "instant_alerts_quota", server_default="1", nullable=False)
