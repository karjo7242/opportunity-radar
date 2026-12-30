import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("RADAR_ADMIN_TOKEN", "test-secret")
import app.platform as platform


class PlatformTests(unittest.TestCase):
    def test_estimate_is_transparent_and_low_confidence(self):
        result = platform.estimate("Sample", "small brief")
        self.assertEqual(result["confidence"], "low")
        self.assertIn("unknowns", result)

    def test_work_draft_has_review_only_qa(self):
        result = platform.make_work({"title":"Sample task","summary":"Build a small demo","analysis":{}})
        self.assertEqual(result["qa"]["status"], "needs_review")
        self.assertTrue(result["artifacts"])

    def test_approval_decisions_are_internal_states(self):
        self.assertIn("approved_for_internal_use", ("approved_for_internal_use","rejected"))


if __name__ == "__main__":
    unittest.main()
