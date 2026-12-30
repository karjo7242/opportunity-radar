import io
import os
import unittest
import zipfile

os.environ.setdefault("RADAR_ADMIN_TOKEN", "test-secret")
import app.platform as platform


class PlatformTests(unittest.TestCase):
    def test_estimate_is_transparent_and_low_confidence(self):
        result = platform.estimate("Sample", "small brief")
        self.assertEqual(result["confidence"], "low")
        self.assertIn("unknowns", result)

    def test_work_draft_has_review_only_qa(self):
        result = platform.make_work({
            "title": "Sample task",
            "summary": "Build a small demo",
            "analysis": {},
        })
        self.assertEqual(result["qa"]["status"], "needs_review")
        self.assertIn("README.md", result["artifacts"])
        self.assertIn("acceptance-checklist.md", result["artifacts"])

    def test_ai_starter_files_are_imported_as_reviewable_artifacts(self):
        result = platform.make_work({
            "title": "Sample task",
            "summary": "Create a small prototype",
            "analysis": {"files": {"src/main.py": "print('draft')", "../notes.txt": "review"}},
        })
        self.assertIn("main.py", result["artifacts"])
        self.assertIn("notes.txt", result["artifacts"])
        self.assertEqual(result["artifacts"]["main.py"], "print('draft')")

    def test_artifact_zip_contains_expected_text_files(self):
        payload = platform.artifact_zip({
            "README.md": "# Draft",
            "checklist.md": "- [ ] Review",
        })
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            self.assertEqual(set(archive.namelist()), {"README.md", "checklist.md"})
            self.assertEqual(archive.read("README.md").decode(), "# Draft")

    def test_artifact_zip_uses_only_safe_file_names(self):
        payload = platform.artifact_zip({"../../outside.txt": "safe content"})
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            self.assertEqual(archive.namelist(), ["outside.txt"])

    def test_admin_token_is_required(self):
        platform.require_admin("Bearer test-secret")
        from fastapi import HTTPException
        with self.assertRaises(HTTPException) as caught:
            platform.require_admin("Bearer incorrect")
        self.assertEqual(caught.exception.status_code, 401)


if __name__ == "__main__":
    unittest.main()
