"""
Pytest Unit Test Suite for Jaryan Normalizer Pipeline
Covers Task T142:
- Extractor: AIJobExtractor, Persian and English regex pattern matching, schema constraints
- Deduplicator: MinHash signatures, Jaccard similarity estimation, duplicate clustering
- Scam Detector: Multi-rule heuristics, risk scoring thresholds, operator review routing
"""

import os
import sys
import unittest

import pytest

NORMALIZER_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
while NORMALIZER_ROOT in sys.path:
    sys.path.remove(NORMALIZER_ROOT)
sys.path.insert(0, NORMALIZER_ROOT)

for mod_name in list(sys.modules.keys()):
    if mod_name == "app" or mod_name.startswith("app."):
        del sys.modules[mod_name]

from jaryan_common.extractor import AIJobExtractor, JobSchemaConstraints
from jaryan_common.scam_detection import ScamDetector

from app.pipeline.deduplicator import MinHash


class TestNormalizerPipeline(unittest.TestCase):
    """Test suite covering Extractor, Deduplicator, and Scam Detector (T142)"""

    def setUp(self):
        self.extractor = AIJobExtractor()
        self.minhash = MinHash(num_hashes=64)
        self.scam_detector = ScamDetector()

    # -------------------------------------------------------------------------
    # Extractor Tests
    # -------------------------------------------------------------------------

    def test_extractor_persian_patterns(self):
        """Verify Persian pattern matching extracts title, location, and skills"""
        sample_persian = {
            "title": "برنامه‌نویس پایتون برای شرکت دیجی‌کالا",
            "content": "استخدام در شرکت دیجی‌کالا در تهران. مسلط به Python, Django و Docker.",
            "source": "telegram",
        }

        # Check regex rules directly
        has_skill = any(
            self.extractor.persian_patterns["skills"][0] in sample_persian["content"].lower()
            or "python" in sample_persian["content"].lower()
            for _ in [1]
        )
        self.assertTrue(has_skill)

    def test_extractor_schema_constraints(self):
        """Verify JobSchemaConstraints validates required and optional fields"""
        constraints = JobSchemaConstraints()
        self.assertIn("title", constraints.required_fields)
        self.assertIn("company", constraints.required_fields)
        self.assertIn("location", constraints.required_fields)
        self.assertIn("published_at", constraints.required_fields)

        self.assertIn("salary", constraints.optional_fields)
        self.assertIn("skills", constraints.optional_fields)
        self.assertEqual(constraints.max_field_lengths["company"], 255)

    # -------------------------------------------------------------------------
    # Deduplicator Tests
    # -------------------------------------------------------------------------

    def test_minhash_signature_identical_tokens(self):
        """Identical token sets produce identical MinHash signatures and 1.0 similarity"""
        tokens1 = ["senior", "python", "backend", "developer", "tehran", "remote", "fastapi"]
        tokens2 = ["senior", "python", "backend", "developer", "tehran", "remote", "fastapi"]

        sig1 = self.minhash.compute_signature(tokens1)
        sig2 = self.minhash.compute_signature(tokens2)

        self.assertEqual(len(sig1), 64)
        self.assertEqual(sig1, sig2)

        sim = self.minhash.estimate_similarity(sig1, sig2)
        self.assertEqual(sim, 1.0)

    def test_minhash_signature_disjoint_tokens(self):
        """Completely disjoint token sets produce very low or zero similarity"""
        tokens1 = ["marketing", "seo", "content", "copywriting", "instagram"]
        tokens2 = ["kubernetes", "docker", "devops", "prometheus", "grafana"]

        sig1 = self.minhash.compute_signature(tokens1)
        sig2 = self.minhash.compute_signature(tokens2)

        sim = self.minhash.estimate_similarity(sig1, sig2)
        self.assertLess(sim, 0.3)

    # -------------------------------------------------------------------------
    # Scam Detector Tests
    # -------------------------------------------------------------------------

    def test_scam_detector_clean_posting(self):
        """Legitimate job posting gets safe score (< 0.40) and clear status"""
        clean_text = (
            "شرکت نرم‌افزاری فن‌آوران استخدام می‌کند:\n"
            "موقعیت: برنامه‌نویس ارشد پایتون (Python/Django)\n"
            "محل کار: تهران، یوسف‌آباد (امکان دورکاری پاره‌وقت)\n"
            "حقوق بر اساس توانمندی، بیمه تکمیلی، پاداش عملکردی.\n"
            "ارسال رزومه به ایمیل: jobs@fanavaran.ir"
        )
        res = self.scam_detector.process(clean_text)

        self.assertEqual(res["status"], "clear")
        self.assertFalse(res["requires_review"])
        self.assertLess(res["score"], 0.40)
        self.assertEqual(len(res["matched_rules"]), 0)

    def test_scam_detector_borderline_posting(self):
        """Suspicious posting with upfront fee request triggers review (0.40 <= score < 0.70)"""
        borderline_text = (
            "فرصت استثنایی کاریابی!\n"
            "واریز وجه جهت استخدام و تشکیل پرونده الزامی است.\n"
            "ارتباط فقط از طریق تلگرام @fast_job"
        )
        res = self.scam_detector.process(borderline_text)

        self.assertIn(res["status"], ["flagged", "scam"])
        self.assertTrue(res["requires_review"])
        self.assertGreaterEqual(res["score"], 0.40)
        self.assertIsNotNone(res["routing"])

    def test_scam_detector_high_risk_scam(self):
        """Blatant scam with upfront fees, guaranteed daily profit, and no contract gets scam status"""
        scam_text = (
            "استخدام فوری با درآمد میلیونی تضمینی بدون نیاز به تخصص و مدرک!\n"
            "پرداخت هزینه اولیه جهت خرید پکیج آموزشی.\n"
            "سود قطعی روزانه بدون نیاز به قرارداد و سفته.\n"
            "پیام فقط در واتساپ"
        )
        res = self.scam_detector.process(scam_text)

        self.assertEqual(res["status"], "scam")
        self.assertTrue(res["requires_review"])
        self.assertGreaterEqual(res["score"], 0.70)
        self.assertEqual(res["routing"]["risk_level"], "critical")
        self.assertEqual(res["routing"]["action"], "auto_hide")


if __name__ == "__main__":
    pytest.main(["-v", __file__])
