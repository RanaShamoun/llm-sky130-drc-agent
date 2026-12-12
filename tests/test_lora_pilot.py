"""Checks for the archived-example LoRA feasibility pilot."""

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/lora_explanation_pilot.py"
spec = importlib.util.spec_from_file_location("lora_explanation_pilot", SCRIPT)
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)


class PilotDataTests(unittest.TestCase):
    def test_examples_are_verified_and_test_is_not_training(self):
        examples, digest = pilot.load_examples()
        self.assertEqual(len(digest), 64)
        self.assertTrue(set(pilot.TRAIN).isdisjoint(pilot.TEST))
        self.assertEqual(set(examples), set(pilot.TRAIN + pilot.TEST))
        self.assertIn("0.135", examples["spacing_failure"]["prompt"])
        self.assertNotIn("0.135", examples["spacing_pass"]["prompt"])
        self.assertIn("no passing distance", examples["spacing_pass"]["target"])

    def test_rejects_archive_with_wrong_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "changed.zip"
            archive.write_bytes(b"modified archive")
            with patch.object(pilot, "ARCHIVE", archive):
                with self.assertRaisesRegex(ValueError, "do not match"):
                    pilot.load_examples()

    def test_only_target_tokens_contribute_to_training_loss(self):
        class Tokenizer:
            eos_token_id = 0

            def encode(self, text, add_special_tokens):
                return list(text.encode())

        ids, labels = pilot.tokenize_example(Tokenizer(), {"prompt": "ab", "target": "cd"})
        self.assertEqual(ids, [97, 98, 99, 100, 0])
        self.assertEqual(labels, [-100, -100, 99, 100, 0])


if __name__ == "__main__":
    unittest.main()
