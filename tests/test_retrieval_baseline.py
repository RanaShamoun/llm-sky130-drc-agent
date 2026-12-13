import json
import shutil

import pytest

from scripts import evaluate_retrieval_baseline as baseline


def test_ties_are_selected_and_any_violation_fails(monkeypatch):
    rules = [
        {"rule_id": "m1.1", "limit_um": 0.14, "retrieval_score": 2},
        {"rule_id": "m1.2", "limit_um": 0.14, "retrieval_score": 2},
        {"rule_id": "m2.1", "limit_um": 0.14, "retrieval_score": 1},
    ]
    monkeypatch.setattr(
        baseline, "retrieve_rules", lambda query, limit: {"rules": rules}
    )
    report = {
        "categories": {"m1.1": "", "m1.2": ""},
        "violations": [{"rule_id": "m1.2", "markers": [{"measured_um": 0.135}]}],
    }
    result = baseline.predict("width and spacing", report)
    assert [entry["rule_id"] for entry in result["selections"]] == ["m1.1", "m1.2"]
    assert result["verdict"] == "FAIL"
    assert result["checks"][1]["measured_values_um"] == [0.135]


def test_no_retrieval_refuses_and_missing_category_is_error(monkeypatch):
    monkeypatch.setattr(baseline, "retrieve_rules", lambda query, limit: {"rules": []})
    assert (
        baseline.predict("unsupported", {"categories": {}, "violations": []})["verdict"]
        == "REFUSE"
    )
    rules = [{"rule_id": "m1.1", "limit_um": 0.14, "retrieval_score": 1}]
    monkeypatch.setattr(
        baseline, "retrieve_rules", lambda query, limit: {"rules": rules}
    )
    with pytest.raises(ValueError, match="missing from archived report"):
        baseline.predict("width", {"categories": {}, "violations": []})


def test_candidate_replay_checks_reports_and_records_report_digest(tmp_path, monkeypatch):
    source = baseline.ROOT
    for relative in (
        f"eval/public/{baseline.NAME}",
        f"eval/gold/{baseline.NAME}",
        "eval/gold/review",
        "data",
        "src/drc_explain",
    ):
        shutil.copytree(source / relative, tmp_path / relative)
    monkeypatch.setattr(baseline, "ROOT", tmp_path)
    monkeypatch.setattr(baseline, "verify_candidate", lambda root, lock: None)
    categories = {"m1.1": "width"}
    monkeypatch.setattr(
        baseline, "parse_report", lambda stream: {"categories": categories, "violations": []}
    )
    monkeypatch.setattr(
        baseline, "predict", lambda question, report: {"verdict": "PASS", "selections": [], "checks": []}
    )
    public = tmp_path / "eval/public" / baseline.NAME
    gold = tmp_path / "eval/gold" / baseline.NAME
    cases = json.loads((public / "cases.json").read_text())
    labels = {item["case_id"]: item for item in json.loads((gold / "labels.json").read_text())}
    reports = tmp_path / "reports"
    for case in cases:
        directory = reports / case["case_id"]
        directory.mkdir(parents=True)
        (directory / "report.lyrdb").write_bytes(b"fixture report")
        (directory / "result.json").write_text(json.dumps({
            "gds_sha256": case["gds_sha256"],
            "categories": categories,
            "violations": [],
            "provenance": labels[case["case_id"]]["provenance"],
        }))

    first = baseline.evaluate("candidate", reports)
    assert first["metrics"]["expected_count"] == 50
    (reports / "n001" / "report.lyrdb").write_bytes(b"another fixture report")
    second = baseline.evaluate("candidate", reports)
    assert first["input_sha256"]["oracle_reports"] != second["input_sha256"]["oracle_reports"]

    result_file = reports / "n001" / "result.json"
    result = json.loads(result_file.read_text())
    result["categories"] = {}
    result_file.write_text(json.dumps(result))
    with pytest.raises(ValueError, match="Archived report mismatch"):
        baseline.evaluate("candidate", reports)


def test_candidate_requires_reports_directory():
    with pytest.raises(ValueError, match="requires a reports directory"):
        baseline.evaluate("candidate")
    with pytest.raises(ValueError, match="only supported for the candidate"):
        baseline.evaluate("heldout", "unused")
