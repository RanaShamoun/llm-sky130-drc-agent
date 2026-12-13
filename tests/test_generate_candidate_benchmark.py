import json

import pytest

from scripts import generate_candidate_benchmark as candidate


class FixtureChecker:
    def __init__(self, rows, error=None, mismatch=None):
        self.rows = {row["case_id"]: row for row in rows}
        self.error = error
        self.mismatch = mismatch

    def run_full(self, path, evidence_dir):
        case_id = path.stem
        if case_id == self.error:
            raise candidate.CheckerError("checker unavailable")
        row = self.rows[case_id]
        violations = [
            {"rule_id": rule, "markers": []}
            for rule, status in row["expected_by_construction"].items()
            if (status == "FAIL") != (case_id == self.mismatch)
        ]
        return {
            "gds_sha256": candidate.sha256(path),
            "categories": row["relevant_rule_ids"],
            "violations": violations,
            "provenance": {"klayout_version": "fixture"},
        }


def test_candidate_generation_and_labeling_are_separate_and_reproducible(tmp_path):
    assert candidate.generate(tmp_path) == 50
    public = tmp_path / "public" / candidate.NAME
    gold = tmp_path / "gold" / candidate.NAME
    cases = json.loads((public / "cases.json").read_text())
    rows = json.loads((gold / "designs.json").read_text())
    assert len({case["gds_sha256"] for case in cases}) == 50
    assert all("expected_by_construction" not in case for case in cases)
    assert not (gold / "labels.json").exists()
    summary = candidate.label(tmp_path, tmp_path / "evidence", FixtureChecker(rows))
    assert summary["completed"] == 50
    assert not summary["failures"]
    assert len(json.loads((gold / "labels.json").read_text())) == 50
    with pytest.raises(FileExistsError):
        candidate.generate(tmp_path)
    with pytest.raises(FileExistsError):
        candidate.label(tmp_path, tmp_path / "more-evidence", FixtureChecker(rows))


@pytest.mark.parametrize("failure", ["error", "mismatch"])
def test_candidate_labeling_preserves_failures_without_publishing_labels(tmp_path, failure):
    candidate.generate(tmp_path)
    gold = tmp_path / "gold" / candidate.NAME
    rows = json.loads((gold / "designs.json").read_text())
    evidence = tmp_path / "evidence"
    with pytest.raises(RuntimeError, match="labeling failed"):
        candidate.label(tmp_path, evidence, FixtureChecker(rows, **{failure: "n001"}))
    summary = json.loads((evidence / "summary.json").read_text())
    assert summary["failures"][0]["case_id"] == "n001"
    assert not (gold / "labels.json").exists()


def test_candidate_labeling_rejects_modified_public_question(tmp_path):
    candidate.generate(tmp_path)
    public = tmp_path / "public" / candidate.NAME
    gold = tmp_path / "gold" / candidate.NAME
    rows = json.loads((gold / "designs.json").read_text())
    path = public / "cases.json"
    cases = json.loads(path.read_text())
    cases[0]["question"] = "Check a different rule."
    path.write_text(json.dumps(cases))
    with pytest.raises(ValueError, match="Candidate public input mismatch"):
        candidate.label(tmp_path, tmp_path / "evidence", FixtureChecker(rows))
    assert not (gold / "labels.json").exists()
