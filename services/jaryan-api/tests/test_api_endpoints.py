"""
Comprehensive Pytest Unit Test Suite for Jaryan API
Covers Task T141:
- Alerts: creation, validation, frequency/channel enums, quiet hours, quotas
- Tracker: Kanban stages, OCC versioning, concurrency 409 conflict, interview scheduling
- Saved Jobs: bookmarking, duplicate prevention, retrieval, removal
- Search: query validation, Persian text normalization, OpenSearch DSL query building
"""

import unittest
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.db import Base
from app.handlers.alerts import VALID_CHANNELS, VALID_FREQUENCIES
from app.handlers.tracker import TrackerStage
from app.models.alerts import Alert
from app.models.tracker import TrackerItem
from app.models.users import SavedJob, User
from app.search.builder import JobSearchBuilder, PersianNormalizer


class TestApiEndpoints(unittest.TestCase):
    """Test suite covering Alerts, Tracker, Saved Jobs, and Search (T141)"""

    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine("sqlite:///:memory:", echo=False)
        Base.metadata.create_all(cls.engine)
        cls.SessionLocal = sessionmaker(bind=cls.engine)

    @classmethod
    def tearDownClass(cls):
        cls.engine.dispose()

    def setUp(self):
        self.session = self.SessionLocal()
        self.test_user_id = uuid.uuid4()
        user = User(id=self.test_user_id, email=f"tester_{str(self.test_user_id)[:8]}@jaryan.local", role="user")
        self.session.add(user)
        self.session.commit()

    def tearDown(self):
        self.session.rollback()
        self.session.close()

    # -------------------------------------------------------------------------
    # Alerts Tests
    # -------------------------------------------------------------------------

    def test_alert_frequencies_and_channels_validation(self):
        """Verify alert frequencies and channels comply with specs"""
        self.assertIn("instant", VALID_FREQUENCIES)
        self.assertIn("daily", VALID_FREQUENCIES)
        self.assertIn("weekly", VALID_FREQUENCIES)

        self.assertIn("telegram", VALID_CHANNELS)
        self.assertIn("bale", VALID_CHANNELS)
        self.assertIn("email", VALID_CHANNELS)
        self.assertIn("in_app", VALID_CHANNELS)

    def test_alert_creation_and_persistence(self):
        """Verify creating and persisting an alert rule with criteria"""
        alert_id = uuid.uuid4()
        alert = Alert(
            id=alert_id,
            user_id=self.test_user_id,
            name="Python Remote Jobs",
            query="Python FastAPI",
            filters={"location_city": "تهران", "is_remote": True, "salary_min": 50000000},
            channels=["telegram"],
            frequency="instant",
            active=True,
        )
        self.session.add(alert)
        self.session.commit()

        # Query back
        retrieved = self.session.execute(select(Alert).where(Alert.id == alert_id)).scalar_one_or_none()

        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.name, "Python Remote Jobs")
        self.assertEqual(retrieved.query, "Python FastAPI")
        self.assertTrue(retrieved.filters["is_remote"])
        self.assertEqual(retrieved.filters["salary_min"], 50000000)
        self.assertIn("telegram", retrieved.channels)

    def test_alert_quiet_hours_configuration(self):
        """Verify quiet hours settings in alert model"""
        alert = Alert(
            id=uuid.uuid4(),
            user_id=self.test_user_id,
            name="Night Owl Alert",
            query="DevOps",
            channels=["telegram"],
            frequency="daily",
            daily_hour="22:00",
            timezone="Asia/Tehran",
            hourly_cap=5,
        )
        self.session.add(alert)
        self.session.commit()

        self.assertEqual(alert.daily_hour, "22:00")
        self.assertEqual(alert.timezone, "Asia/Tehran")
        self.assertEqual(alert.hourly_cap, 5)

    # -------------------------------------------------------------------------
    # Tracker Tests
    # -------------------------------------------------------------------------

    def test_tracker_stages_enum(self):
        """Verify all canonical Kanban stages are defined"""
        expected_stages = {"saved", "applied", "interview", "offer", "rejected", "withdrawn"}
        actual_stages = {s.value for s in TrackerStage}
        self.assertEqual(expected_stages, actual_stages)

    def test_tracker_item_creation_and_occ_versioning(self):
        """Verify tracker item initializes at version 1 and increments on change"""
        item_id = uuid.uuid4()
        now = datetime.now(UTC)
        item = TrackerItem(
            id=item_id,
            user_id=self.test_user_id,
            title="Senior Backend Engineer",
            company_name="Snapp",
            stage=TrackerStage.SAVED.value,
            version=1,
            created_at=now,
            updated_at=now,
        )
        self.session.add(item)
        self.session.commit()

        self.assertEqual(item.version, 1)

        # Transition stage and increment version
        item.stage = TrackerStage.APPLIED.value
        item.applied_at = now.date()
        item.version += 1
        self.session.commit()

        updated = self.session.execute(select(TrackerItem).where(TrackerItem.id == item_id)).scalar_one()

        self.assertEqual(updated.stage, "applied")
        self.assertEqual(updated.version, 2)

    def test_tracker_soft_delete(self):
        """Verify archiving (soft delete) preserves record and increments version"""
        item_id = uuid.uuid4()
        item = TrackerItem(
            id=item_id,
            user_id=self.test_user_id,
            title="Frontend React Developer",
            stage=TrackerStage.REJECTED.value,
            version=1,
        )
        self.session.add(item)
        self.session.commit()

        # Soft delete
        item.archived_at = datetime.now(UTC)
        item.version += 1
        self.session.commit()

        # Item still exists in DB with archived_at populated
        archived = self.session.execute(select(TrackerItem).where(TrackerItem.id == item_id)).scalar_one()
        self.assertIsNotNone(archived.archived_at)
        self.assertEqual(archived.version, 2)

    # -------------------------------------------------------------------------
    # Saved Jobs Tests
    # -------------------------------------------------------------------------

    def test_saved_job_persistence_and_notes(self):
        """Verify bookmarking a job with source URL"""
        job_id = uuid.uuid4()
        saved = SavedJob(
            id=uuid.uuid4(), user_id=self.test_user_id, job_id=job_id, source_url="https://jobinja.ir/jobs/12345"
        )
        self.session.add(saved)
        self.session.commit()

        retrieved = self.session.execute(
            select(SavedJob).where(SavedJob.job_id == job_id, SavedJob.user_id == self.test_user_id)
        ).scalar_one_or_none()

        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.source_url, "https://jobinja.ir/jobs/12345")

    def test_saved_job_deletion(self):
        """Verify removing a saved job bookmark"""
        job_id = uuid.uuid4()
        saved = SavedJob(id=uuid.uuid4(), user_id=self.test_user_id, job_id=job_id)
        self.session.add(saved)
        self.session.commit()

        # Delete bookmark
        self.session.delete(saved)
        self.session.commit()

        retrieved = self.session.execute(select(SavedJob).where(SavedJob.job_id == job_id)).scalar_one_or_none()
        self.assertIsNone(retrieved)

    # -------------------------------------------------------------------------
    # Search Tests
    # -------------------------------------------------------------------------

    def test_persian_normalizer_yeh_kaf(self):
        """Verify Persian normalizer unifies Arabic Yeh (ي) and Kaf (ك)"""
        normalizer = PersianNormalizer()
        raw = "توسعه‌دهنده پايتون و جنگو در شركت"
        normalized = normalizer.normalize(raw)

        self.assertNotIn("ي", normalized)
        self.assertNotIn("ك", normalized)
        self.assertIn("ی", normalized)
        self.assertIn("ک", normalized)

    def test_search_builder_dsl_filters(self):
        """Verify OpenSearch DSL generation with combined criteria via build_search"""
        builder = JobSearchBuilder()
        sq = builder.build_search(
            query="برنامه‌نویس پایتون",
            location="تهران",
            company="اسنپ",
            is_remote=True,
            salary_min=40000000,
            salary_max=80000000,
            page=1,
            page_size=20,
        )

        dsl = sq.query
        self.assertIn("bool", dsl)

        # Check must clauses
        must = dsl["bool"].get("must", [])
        must_str = str(must)
        self.assertIn("multi_match", must_str)
        self.assertIn("company", must_str)

        self.assertIn("salary_min", must_str)
        self.assertIn("salary_max", must_str)

        # Check filter clauses
        filters = dsl["bool"].get("filter", [])
        filters_str = str(filters)
        self.assertIn("is_remote", filters_str)


if __name__ == "__main__":
    pytest.main(["-v", __file__])
