import unittest

import hunter_engine


class OpportunityRadarTests(unittest.TestCase):
    def test_categories_are_detected(self):
        cases = {
            "Need a photo retouching specialist": "photo_editing",
            "Hiring a social media banner designer": "banner_design",
            "Build an Android mobile app": "mobile_apps",
            "Remote virtual assistant for email management": "virtual_assistant",
            "Create an AI agent for workflow automation": "ai_agents",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(hunter_engine.category_for(text), expected)

    def test_crypto_and_upfront_fee_terms_are_flagged(self):
        for text in ("USDT payment", "connect your wallet", "pay to apply"):
            with self.subTest(text=text):
                self.assertIsNotNone(hunter_engine.SCAM.search(text))

    def test_sensitive_account_requests_are_flagged(self):
        self.assertIsNotNone(hunter_engine.RISK.search("send your password"))

    def test_unknown_category_is_rejected_by_fallback(self):
        result = hunter_engine.evaluate({"title": "Unrelated listing", "text": "", "url": "https://example.org"})
        self.assertEqual(result["score"], 0)


if __name__ == "__main__":
    unittest.main()
