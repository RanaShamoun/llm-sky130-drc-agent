import hashlib
import json

import pytest

from scripts.audit_heldout_runs import audit_run, equivalent


def test_equivalent_tolerates_only_small_numeric_rounding():
    assert equivalent(
        {"cost": 0.1 + 0.2, "cases": [1, 2]}, {"cost": 0.3, "cases": [1, 2]}
    )
    assert not equivalent({"cost": 0.31}, {"cost": 0.3})
    assert not equivalent({"cases": [1]}, {"cases": [1, 2]})
    assert not equivalent({"case": 1}, {"other": 1})
    assert not equivalent(True, 1)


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
