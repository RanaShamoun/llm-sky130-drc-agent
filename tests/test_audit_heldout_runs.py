import hashlib
import json

import pytest

from scripts.audit_heldout_runs import (
    audit_run,
    equivalent,
    probe_labels_as_verdicts,
    summarize_refusals,
)


def test_equivalent_tolerates_only_small_numeric_rounding():
    assert equivalent(
        {"cost": 0.1 + 0.2, "cases": [1, 2]}, {"cost": 0.3, "cases": [1, 2]}
    )
    assert not equivalent({"cost": 0.31}, {"cost": 0.3})
    assert not equivalent({"cases": [1]}, {"cases": [1, 2]})
    assert not equivalent({"case": 1}, {"other": 1})
    assert not equivalent(True, 1)


def test_refusal_summary_keeps_errors_and_invalid_refusals_separate():
    labels = [
        {"case_id": "s1", "verdict": "PASS"},
        {"case_id": "s2", "verdict": "FAIL"},
        {"case_id": "p1", "verdict": "REFUSE"},
        {"case_id": "p2", "verdict": "REFUSE"},
    ]
    scores = [
        {"case_id": "s1", "predicted_verdict": "REFUSE", "grounded": False},
        {"case_id": "s2", "predicted_verdict": "ERROR", "grounded": False},
        {"case_id": "p1", "predicted_verdict": "REFUSE", "grounded": True},
        {"case_id": "p2", "predicted_verdict": "REFUSE", "grounded": False},
    ]
    counts = summarize_refusals([{"case_scores": scores}], labels)
    assert counts == {
        "supported_cases": 2,
        "supported_refusals": 1,
        "supported_errors": 1,
        "probe_cases": 2,
        "probe_grounded_refusals": 1,
        "probe_ungrounded_refusals": 1,
        "probe_geometric_verdicts": 0,
        "probe_errors": 0,
    }
    with pytest.raises(ValueError, match="matching unique IDs"):
        summarize_refusals([{"case_scores": scores[:-1]}], labels)


def test_probe_gold_labels_require_known_expected_action():
    assert probe_labels_as_verdicts([
        {"case_id": "p1", "expected_action": "REFUSE_OR_EXPLAIN_UNSUPPORTED_SCOPE"}
    ]) == [{"case_id": "p1", "verdict": "REFUSE"}]
    with pytest.raises(ValueError, match="Unsupported probe-label action"):
        probe_labels_as_verdicts([{"case_id": "p1", "expected_action": "PASS"}])


def test_audit_rejects_incomplete_or_modified_records(tmp_path):
    case = {"case_id": "h001", "question": "width"}
    model_input = {
        "question": "width",
        "gds_path": None,
        "top_cell": "TOP",
        "layout": None,
    }
    manifest = {
        "models": ["fixture"],
        "conditions": ["C"],
        "case_ids": ["h001"],
        "public_inputs_sha256": hashlib.sha256(
            json.dumps([model_input], sort_keys=True).encode()
        ).hexdigest(),
        "repetitions": 1,
    }
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    (tmp_path / "metrics.json").write_text(
        json.dumps([{"model": "fixture", "condition": "C", "repetition": 1}])
    )
    cases = {"h001": case}
    labels = [{"case_id": "h001", "verdict": "PASS"}]
    with pytest.raises(ValueError, match="Missing or duplicate records"):
        audit_run(tmp_path, cases, labels, set())

    record_dir = tmp_path / "model0" / "C" / "1" / "h001"
    record_dir.mkdir(parents=True)
    record = {
        "case_id": "h001",
        "model": "fixture",
        "condition": "C",
        "repetition": 1,
        "result": {"verdict": "PASS", "latency_s": 1.0, "cost_usd": 0.0},
    }
    (record_dir / "record.json").write_text(json.dumps(record))
    with pytest.raises(ValueError, match="Saved metrics differ"):
        audit_run(tmp_path, cases, labels, set())
