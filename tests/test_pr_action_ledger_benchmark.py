from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from experiments.pr_action_ledger.benchmark import evaluate_obligation, evaluate_review_freshness
from experiments.pr_action_ledger.benchmark_run import run


FIXTURE = Path(__file__).parents[1] / "experiments" / "pr_action_ledger" / "fixtures.json"


class PrActionLedgerBenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        cls.cases = {case["case_id"]: case for case in cls.fixture["cases"]}

    def test_deferred_commitment_is_not_promoted_to_completion(self):
        case = self.cases["ruff-10416-rule-name-followup"]
        result = evaluate_obligation(case, "rename-human-friendly-rule-names")
        self.assertEqual(result["status"], "deferred")
        self.assertEqual(result["commitment_event_ids"], ["ruff-comment-2126080134"])
        self.assertEqual(result["action_artifact_ids"], [])

    def test_fix_requires_verification_of_the_same_artifact(self):
        case = self.cases["cmux-5553-remote-split-fix"]
        result = evaluate_obligation(case, "remote-split-must-not-return-false-error")
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["action_artifact_ids"], ["c09e0eea624f0335bfd1382a79f64d758f405080"])

        altered = json.loads(json.dumps(case))
        for event in altered["events"]:
            if event["event_type"] in {"manual_verification", "ci_verification"}:
                event["evidence_for_artifact_id"] = "unrelated-artifact"
        result = evaluate_obligation(altered, "remote-split-must-not-return-false-error")
        self.assertEqual(result["status"], "committed_unverified")

    def test_ci_on_an_older_head_does_not_verify_current_revision(self):
        case = json.loads(json.dumps(self.cases["cmux-5553-remote-split-fix"]))
        for event in case["events"]:
            if event["event_type"] == "manual_verification":
                event["evidence_for_artifact_id"] = "unrelated-artifact"
            if event["event_type"] == "ci_verification":
                event["verified_head_sha"] = "older-head"
        result = evaluate_obligation(case, "remote-split-must-not-return-false-error")
        self.assertEqual(result["status"], "committed_unverified")

    def test_review_on_earlier_head_requires_revalidation_not_assumed_dismissed(self):
        case = self.cases["synthetic-approval-followed-by-new-head"]
        result = evaluate_review_freshness(case)
        self.assertEqual(result[0]["status"], "revision_mismatch_requires_revalidation")

    def test_event_proximity_does_not_create_a_relationship(self):
        case = json.loads(json.dumps(self.cases["ruff-10416-rule-name-followup"]))
        case["events"].insert(1, {
            "event_id": "unrelated-neighbouring-comment",
            "timestamp": "2024-05-23T02:40:00Z",
            "event_type": "fix_committed",
            "target_id": "different-obligation",
            "artifact_id": "decoy",
        })
        result = evaluate_obligation(case, "rename-human-friendly-rule-names")
        self.assertEqual(result["status"], "deferred")
        self.assertEqual(result["action_artifact_ids"], [])

    def test_runner_writes_expected_vs_observed_report_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "batch"
            report = run(output)
            self.assertTrue(report["passed"])
            self.assertEqual(report["case_count"], 3)
            saved = json.loads((output / "benchmark-report.json").read_text(encoding="utf-8"))
            self.assertEqual(saved, report)
            with self.assertRaises(FileExistsError):
                run(output)


if __name__ == "__main__":
    unittest.main()
