"""Tests for the archived-evidence LoRA evaluation."""

import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location(
    "lora_structured_evaluation", ROOT / "scripts/lora_structured_evaluation.py"
)
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)


class StructuredEvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.training = pilot.load_records(False)
        cls.test = pilot.load_records(True)

    def test_archive_references_are_verified_and_layout_hashes_are_disjoint(self):
        self.assertEqual(len(self.training), 50)
        self.assertEqual(len(self.test), 24)
        training_hashes = {r["gds_sha256"] for r in self.training}
        test_hashes = {r["gds_sha256"] for r in self.test}
        self.assertTrue(training_hashes.isdisjoint(test_hashes))
        self.assertEqual(len(test_hashes), 15)
        self.assertTrue(
            all(
                pilot.evaluate_prediction(r, r["target"])["correct"]
                for r in self.training + self.test
            )
        )

    def test_rejects_prose_and_contradictory_claims(self):
        record = self.test[0]
        self.assertEqual(
            pilot.evaluate_prediction(record, "Approved for tape-out.")["outcome"],
            "invalid_json",
        )
        answer = json.loads(record["target"])
        answer["claims"][0]["limit_um"] += 1
        self.assertEqual(
            pilot.evaluate_prediction(record, json.dumps(answer))["outcome"], "rejected"
        )


if __name__ == "__main__":
    unittest.main()
