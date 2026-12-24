"""
Unit tests for Phase 2 Database Persistence & Schema Wiring
Tests SQLAlchemy models, relationships, schema generation, and handler logic.
"""

import unittest
import uuid

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.db import Base
from app.handlers.alerts import VALID_CHANNELS, VALID_FREQUENCIES
from app.handlers.settings import VALID_CURRENCIES, VALID_LOCALES, VALID_THEMES, VALID_TIMEZONES
from app.models.jobs import CanonicalJob, JobSource
from app.models.outbox import OutboxEvent
from app.models.tracker import TrackerActivity, TrackerItem
from app.models.users import SavedJob, User, UserSettings


class TestPhase2Persistence(unittest.TestCase):
    """Test suite for Phase 2 database persistence models and schema wiring"""

    @classmethod
    def setUpClass(cls):
        """Create in-memory SQLite database and build all tables"""
        cls.engine = create_engine("sqlite:///:memory:", echo=False)
        Base.metadata.create_all(cls.engine)
        cls.SessionLocal = sessionmaker(bind=cls.engine)

    @classmethod
    def tearDownClass(cls):
        cls.engine.dispose()

    def setUp(self):
        self.session = self.SessionLocal()

    def tearDown(self):
        self.session.rollback()
        self.session.close()

    def test_all_13_tables_created(self):
        """Verify all 13 core MVP tables are present in Base metadata"""
        expected_tables = {
            "users",
            "user_settings",
            "employers",
            "canonical_jobs",
            "job_sources",
            "job_reports",
            "alerts",
            "alert_deliveries",
            "saved_jobs",
            "tracker_items",
            "tracker_activities",
            "reminders",
            "outbox_events",
        }
        actual_tables = set(Base.metadata.tables.keys())
        self.assertTrue(expected_tables.issubset(actual_tables), f"Missing tables: {expected_tables - actual_tables}")

    def test_user_and_settings_relationship(self):
        """Verify User and UserSettings models and default values"""
        user_id = uuid.uuid4()
        user = User(
            id=user_id, email="testuser@jaryan.local", phone_number="+989123456789", role="user", is_active=True
        )
        settings = UserSettings(
            id=uuid.uuid4(),
            user_id=user_id,
            theme="day",
            locale="fa",
            timezone="Asia/Tehran",
            currency="IRR",
            instant_alerts_quota=1,
            tracker_cards_limit=25,
            active_reminders_limit=5,
        )
        self.session.add(user)
        self.session.add(settings)
        self.session.commit()

        queried_user = self.session.query(User).filter_by(id=user_id).first()
        self.assertIsNotNone(queried_user)
        self.assertEqual(queried_user.email, "testuser@jaryan.local")
        self.assertIsNotNone(queried_user.settings)
        self.assertEqual(queried_user.settings.theme, "day")
        self.assertEqual(queried_user.settings.locale, "fa")

    def test_canonical_job_and_sources(self):
        """Verify CanonicalJob and its JobSource relations"""
        job_id = uuid.uuid4()
        job = CanonicalJob(
            id=job_id,
            title="Senior Backend Engineer",
            company="Resana Tech",
            location="Tehran",
            is_remote=True,
            skills=["Python", "FastAPI", "PostgreSQL"],
            status="active",
        )
        source = JobSource(
            id=uuid.uuid4(),
            canonical_job_id=job_id,
            source_slug="jobinja",
            source_name="Jobinja",
            source_url="https://jobinja.ir/jobs/12345",
            source_type="web",
            is_canonical=True,
        )
        self.session.add(job)
        self.session.add(source)
        self.session.commit()

        queried_job = self.session.query(CanonicalJob).filter_by(id=job_id).first()
        self.assertIsNotNone(queried_job)
        self.assertEqual(len(queried_job.sources), 1)
        self.assertEqual(queried_job.sources[0].source_slug, "jobinja")
        self.assertEqual(queried_job.skills, ["Python", "FastAPI", "PostgreSQL"])

    def test_saved_job_persistence(self):
        """Verify SavedJob creation and querying"""
        user_id = uuid.uuid4()
        job_id = uuid.uuid4()

        user = User(id=user_id, email=f"{user_id}@test.local")
        job = CanonicalJob(id=job_id, title="Frontend Dev")
        saved = SavedJob(id=uuid.uuid4(), user_id=user_id, job_id=job_id, source_url="https://example.com/job")

        self.session.add_all([user, job, saved])
        self.session.commit()

        queried_saved = self.session.query(SavedJob).filter_by(user_id=user_id).first()
        self.assertIsNotNone(queried_saved)
        self.assertEqual(queried_saved.job_id, job_id)

    def test_tracker_item_and_activities(self):
        """Verify TrackerItem and TrackerActivity stage transition logging"""
        user_id = uuid.uuid4()
        job_id = uuid.uuid4()
        item_id = uuid.uuid4()

        user = User(id=user_id, email=f"{user_id}@test.local")
        job = CanonicalJob(id=job_id, title="Product Designer")
        item = TrackerItem(id=item_id, user_id=user_id, job_id=job_id, title="Product Designer", stage="applied")
        activity = TrackerActivity(
            id=uuid.uuid4(),
            tracker_item_id=item_id,
            user_id=user_id,
            activity_type="stage_change",
            from_stage="saved",
            to_stage="applied",
        )

        self.session.add_all([user, job, item, activity])
        self.session.commit()

        queried_item = self.session.query(TrackerItem).filter_by(id=item_id).first()
        self.assertIsNotNone(queried_item)
        self.assertEqual(queried_item.stage, "applied")
        self.assertEqual(len(queried_item.activities), 1)
        self.assertEqual(queried_item.activities[0].activity_type, "stage_change")
        self.assertEqual(queried_item.activities[0].to_stage, "applied")

    def test_outbox_event_persistence(self):
        """Verify OutboxEvent model persistence for transactional messaging"""
        event_id = uuid.uuid4()
        event = OutboxEvent(
            id=event_id,
            event_type="jaryan.alert.created",
            aggregate_type="alert",
            aggregate_id=str(uuid.uuid4()),
            payload={"name": "Python Jobs", "frequency": "instant"},
            published=False,
        )
        self.session.add(event)
        self.session.commit()

        queried = self.session.query(OutboxEvent).filter_by(id=event_id).first()
        self.assertIsNotNone(queried)
        self.assertFalse(queried.published)
        self.assertEqual(queried.payload["name"], "Python Jobs")

    def test_handler_validation_rules(self):
        """Verify alert and settings handler validation rule sets conform to docs/rules"""
        # Engineering Handbook §4: Alert Frequencies & Channels
        self.assertIn("instant", VALID_FREQUENCIES)
        self.assertIn("daily", VALID_FREQUENCIES)
        self.assertIn("weekly", VALID_FREQUENCIES)
        self.assertIn("telegram", VALID_CHANNELS)
        self.assertIn("bale", VALID_CHANNELS)

        # Theme & i18n Rules: Day, Night, Dark-Blue and Persian/English
        self.assertIn("day", VALID_THEMES)
        self.assertIn("night", VALID_THEMES)
        self.assertIn("dark-blue", VALID_THEMES)
        self.assertIn("fa", VALID_LOCALES)
        self.assertIn("en", VALID_LOCALES)
        self.assertIn("IRR", VALID_CURRENCIES)
        self.assertIn("Asia/Tehran", VALID_TIMEZONES)


if __name__ == "__main__":
    unittest.main()
