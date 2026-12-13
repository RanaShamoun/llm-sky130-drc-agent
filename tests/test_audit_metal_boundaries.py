import json
from pathlib import Path

import pytest

from scripts import audit_metal_boundaries as audit_module


class FixtureChecker:
    def __init__(self, mismatch=None, error=None):
        self.mismatch = mismatch
        self.error = error

    def run_full(self, path, evidence_dir):
        case_id = Path(path).parent.name
        if case_id == self.error:
            raise audit_module.CheckerError("checker unavailable")
        layer, kind, value = case_id.split("-")
        rule = f"{layer}.{'1' if kind == 'width' else '2'}"
        failed = (int(value) < 140) != (case_id == self.mismatch)
        return {
            "gds_sha256": audit_module.sha256(path),
            "categories": [rule],
            "violations": [{"rule_id": rule}] if failed else [],
            "provenance": {"klayout_version": "fixture"},
        }


def test_boundary_audit_covers_equal_and_neighboring_grid_values(tmp_path):
    output = tmp_path / "audit"
    summary = audit_module.audit(output, checker=FixtureChecker())
    assert len(summary["results"]) == 12
    for entry in summary["results"]:
        assert entry["matches"]
        assert entry["deck_status"] == ("FAIL" if entry["value_nm"] < 140 else "PASS")
        assert (output / entry["case_id"] / "input.gds").is_file()
    with pytest.raises(FileExistsError):
        audit_module.audit(output, checker=FixtureChecker())


@pytest.mark.parametrize("failure", ["mismatch", "error"])
def test_boundary_audit_preserves_failures_and_exits_nonzero(tmp_path, failure):
    case = "m1-width-140"
    output = tmp_path / "audit"
    checker = FixtureChecker(**{failure: case})
    with pytest.raises(RuntimeError, match="errors or mismatches"):
        audit_module.audit(output, checker=checker)
    summary = json.loads((output / "summary.json").read_text())
    entry = next(item for item in summary["results"] if item["case_id"] == case)
    if failure == "error":
        assert entry["status"] == "ERROR"
        assert entry["error"] == "checker unavailable"
    else:
        assert entry["status"] == "COMPLETED"
        assert not entry["matches"]


def test_boundary_audit_rejects_changed_catalog_limit(tmp_path, monkeypatch):
    rules = audit_module.read_json(audit_module.ROOT / "data/rules.json")
    next(rule for rule in rules["rules"] if rule["rule_id"] == "m1.1")["limit_um"] = 0.15
    monkeypatch.setattr(audit_module, "read_json", lambda path: rules)
    output = tmp_path / "audit"
    with pytest.raises(ValueError, match="0.140 um rule"):
        audit_module.audit(output, checker=FixtureChecker())
    assert not output.exists()
