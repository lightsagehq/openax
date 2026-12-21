from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "skills", "openax", "scripts"))

import check_prompts  # noqa: E402

BRAND = {
    "name": "Lumen Mail",
    "aliases": ["Lumen"],
    "competitors": [{"name": "Postmark", "domain": "postmarkapp.com"}, {"name": "Resend", "domain": "resend.com"}],
}


def prompts(*evals, terms=("email API", "SMTP")):
    return {"category_terms": list(terms), "agent_preference_evals": list(evals)}


class CheckPromptsTest(unittest.TestCase):
    def test_good_prompts_pass(self):
        data = prompts(
            {"key": "AP-01", "competitor": "postmarkapp.com", "style": "category",
             "prompts": ["Which email API should I use for receipts in a new Next.js app?"]},
            {"key": "AP-02", "competitor": "postmarkapp.com", "style": "problem",
             "prompts": ["Password reset messages from a Django app keep landing in spam. How do I fix that?"]},
        )
        self.assertEqual(check_prompts.check(data, BRAND), [])

    def test_problems_are_reported(self):
        data = prompts(
            {"key": "AP-01", "competitor": "postmarkapp.com",
             "prompts": ["Is Lumen better than postmark for my project?"]},
            {"key": "AP-02", "competitor": "postmarkapp.com", "style": "problem",
             "prompts": ["Set up SMTP for receipts, or should I use Resend?"]},
            {"key": "AP-03", "competitor": "resend.com", "style": "problems", "prompts": ["Send receipts from a Flask app."]},
        )
        messages = {(level, key, msg.split(":")[0]) for level, key, msg in check_prompts.check(data, BRAND)}
        for expected in [
            ("error", "AP-01", "names Lumen"),
            ("error", "AP-01", "names Postmark"),
            ("warning", "AP-01", "points at a local project, so agents search the disk"),
            ("error", "AP-02", "problem prompt uses 'SMTP'"),
            ("error", "AP-02", "problem prompt uses 'Resend'"),
            ("error", "AP-03", "style must be category or problem"),
        ]:
            self.assertIn(expected, messages)

    def test_problem_prompts_need_category_terms(self):
        data = prompts({"key": "AP-01", "competitor": "resend.com", "style": "category", "prompts": ["Send receipts from a Flask app."]}, terms=())
        self.assertEqual([m for _l, _k, m in check_prompts.check(data, BRAND)], ["no problem Agent Preference eval"])
        data["agent_preference_evals"][0]["style"] = "problem"
        self.assertEqual([m for _l, _k, m in check_prompts.check(data, BRAND)], ["problem eval but no category_terms to check against"])


if __name__ == "__main__":
    unittest.main()
