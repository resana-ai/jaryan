"""
Unit Tests for Phase 3 (Search Engine & Clickout) and Phase 4 (Bot, Normalizer & Pipeline)
"""

import asyncio
import unittest
import uuid
from unittest.mock import Mock

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.db import Base
from app.models.jobs import CanonicalJob
from app.search.builder import JobQueryValidator, JobSearchBuilder
from app.search.init_index import JOBS_INDEX_NAME, PERSIAN_INDEX_SETTINGS


class TestPhase3SearchAndClickout(unittest.TestCase):
    """Test suite for Phase 3 Search Engine & Click-out Tracking"""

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

    def tearDown(self):
        self.session.rollback()
        self.session.close()

    def test_opensearch_persian_mappings(self):
        """Verify OpenSearch Persian mapping has required fields and analyzers"""
        self.assertEqual(JOBS_INDEX_NAME, "jaryan-jobs")
        settings = PERSIAN_INDEX_SETTINGS["settings"]["analysis"]
        self.assertIn("persian_analyzer", settings["analyzer"])
        self.assertIn("persian_char_filter", settings["char_filter"])

        properties = PERSIAN_INDEX_SETTINGS["mappings"]["properties"]
        self.assertIn("title", properties)
        self.assertIn("company", properties)
        self.assertIn("location_city", properties)
        self.assertIn("is_remote", properties)
        self.assertIn("salary_min", properties)
        self.assertIn("salary_max", properties)
        self.assertIn("skills", properties)
        self.assertIn("scam_score", properties)

    def test_search_builder_persian_normalization(self):
        """Verify JobSearchBuilder normalizes Persian Kaf/Yeh in search DSL"""
        builder = JobSearchBuilder()
        query = builder.build_search(
            query="برنامه نویس يک شرکت",  # contains Arabic Yeh and Kaf
            location="تهران",
            is_remote=True,
            page=1,
            page_size=20,
        )
        self.assertIsNotNone(query.query)
        must_clauses = query.query["bool"]["must"]
        # Multi-match clause should be normalized
        multi_match = must_clauses[0]["multi_match"]
        self.assertIn("یک", multi_match["query"])  # 'يک' normalized to 'یک'
        self.assertNotIn("ي", multi_match["query"])

    def test_job_query_validator(self):
        """Verify parameter bounds enforcement (page size and query limits)"""
        validator = JobQueryValidator()
        valid, _ = validator.validate_search_params(page=1, page_size=20, query="python")
        self.assertTrue(valid)

        invalid_size, err = validator.validate_search_params(page=1, page_size=200)
        self.assertFalse(invalid_size)
        self.assertIn("100", err)

        invalid_query, q_err = validator.validate_search_params(page=1, page_size=20, query="a" * 501)
        self.assertFalse(invalid_query)
        self.assertIn("500", q_err)


import importlib.util
from pathlib import Path


def _load_module(name: str, rel_path: str):
    root = Path(__file__).resolve().parent.parent.parent.parent
    path = root / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestPhase4PipelinesAndEntrypoints(unittest.TestCase):
    """Test suite for Phase 4 Normalizer, Bot, and S3 Storage"""

    def test_scam_detection_heuristics_and_routing(self):
        """Verify ScamDetector identifies high-risk keywords and generates operator routing"""
        scam_mod = _load_module("norm_scam", "libs/jaryan-common/jaryan_common/scam_detection.py")
        ScamDetector = scam_mod.ScamDetector

        detector = ScamDetector()

        # Safe job posting
        safe_res = detector.process("استخدام مهندس نرم‌افزار پایتون در شرکت فناوری با بیمه و مزایا")
        self.assertEqual(safe_res["status"], "clear")
        self.assertFalse(safe_res["requires_review"])
        self.assertIsNone(safe_res["routing"])

        # High risk / Scam job posting
        scam_text = "کار پاره وقت با درآمد میلیونی تضمینی، بدون نیاز به تخصص و پرداخت هزینه اولیه"
        scam_res = detector.process(scam_text)
        self.assertGreaterEqual(scam_res["score"], 0.70)
        self.assertEqual(scam_res["status"], "scam")
        self.assertTrue(scam_res["requires_review"])
        self.assertIsNotNone(scam_res["routing"])
        self.assertEqual(scam_res["routing"]["queue"], "operator_review")
        self.assertEqual(scam_res["routing"]["priority"], "high")

    def test_outbox_cloudevents_compliance(self):
        """A job event is a CloudEvent that carries ids and facts, never the posting's text"""
        from jaryan_common.outbox import job_indexed

        added = []
        job = CanonicalJob(
            id=uuid.uuid4(),
            title="Senior Go Developer",
            description="Golang distributed systems engineer",
            location_city="تهران",
            status="active",
            version=1,
            quality_tier=2,
            redistribution=False,
        )
        job_indexed(Mock(add=added.append), job, source="jaryan-normalizer")
        [row] = added
        self.assertEqual(row.event_type, "jaryan.job.indexed")
        payload = row.payload
        required_fields = ["specversion", "id", "source", "type", "subject", "time", "datacontenttype", "data"]
        for field in required_fields:
            self.assertIn(field, payload, f"Missing required CloudEvents field: {field}")
        self.assertEqual(payload["specversion"], "1.0")
        self.assertEqual(payload["data"]["job_id"], str(job.id))
        self.assertNotIn("Golang", str(payload))
        self.assertNotIn("Senior", str(payload))

    def test_s3_storage_90_day_lifecycle_metadata(self):
        """Verify raw postings snapshot storage includes 90-day retention metadata"""
        s3_mod = _load_module("sources_s3", "services/jaryan-sources/app/storage/s3.py")
        S3StorageConnector = s3_mod.S3StorageConnector
        StorageConfig = s3_mod.StorageConfig

        config = StorageConfig(
            endpoint_url="http://localhost:9000",
            access_key_id="minio",
            secret_access_key="miniopass",
            bucket_name="raw-postings",
        )
        bucket = Mock()
        connector = S3StorageConnector(config, bucket)
        stored = asyncio.run(
            connector.store_snapshot(
                source_slug="jobinja",
                source_url="https://jobinja.ir/jobs/1",
                raw_payload={"title": "DevOps Engineer"},
                content_hash="abc123hash",
            )
        )

        self.assertIsNotNone(stored)
        self.assertEqual(stored.metadata["retention-days"], "90")
        self.assertEqual(stored.metadata["lifecycle-policy"], "90-day-snapshot-retention")
        self.assertIn("expires-at", stored.metadata)
        self.assertEqual(bucket.put_object.call_args.kwargs["Metadata"], stored.metadata)

    def test_bot_command_and_nlu(self):
        """Verify bot NLU parses Persian and English search queries"""
        parser_mod = _load_module("bot_parser", "services/jaryan-bot/app/nlu/parser.py")
        NLUParser = parser_mod.NLUParser

        parser = NLUParser()
        parsed_fa = parser.parse("/search برنامه نویس پایتون")
        self.assertEqual(parsed_fa.command, "search")

        parsed_en = parser.parse("/search python developer")
        self.assertEqual(parsed_en.command, "search")


if __name__ == "__main__":
    unittest.main()
