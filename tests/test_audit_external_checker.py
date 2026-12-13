import json
from pathlib import Path

import klayout.db as db
import pytest

from scripts import audit_external_checker as audit_module


class FixtureChecker:
    def __init__(self, detect_control=True):
        self.detect_control = detect_control

    def run_full(self, path, top_cell, evidence_dir):
        violations = (
            [{"rule_id": "m1.1"}]
            if Path(path).name == "inv-width-defect-control.gds" and self.detect_control
            else []
        )
        return {
            "gds_sha256": audit_module.sha256(path),
            "violations": violations,
            "checked_category_count": 1,
            "provenance": {"klayout_version": "fixture"},
        }


def fixture_input(tmp_path, monkeypatch):
    source = tmp_path / "input"
    source.mkdir(parents=True)
    gds = source / "sky130_fd_sc_hd__inv_1.gds"
    layout = db.Layout()
    layout.dbu = 0.001
    top = layout.create_cell("sky130_fd_sc_hd__inv_1")
    top.shapes(layout.layer(68, 20)).insert(db.Box(0, 0, 500, 500))
    layout.write(str(gds))
    digest = audit_module.sha256(gds)
    monkeypatch.setattr(audit_module, "CELLS", {"inv_1": ("inv", digest)})
    return source, gds, digest


def test_external_audit_preserves_source_and_records_control(tmp_path, monkeypatch):
    source, gds, digest = fixture_input(tmp_path, monkeypatch)
    output = tmp_path / "out"
    summary = audit_module.audit(source, output, checker=FixtureChecker())
    assert audit_module.sha256(gds) == digest
    assert summary["control"]["detected"]
    assert summary["control"]["added_metal1_rectangle_nm"] == [2500, 2500, 2600, 3000]
    assert len(summary["results"]) == 2
    saved = json.loads((output / "sky130_fd_sc_hd__inv_1.json").read_text())
    assert saved["source_url"].endswith("/cells/inv/sky130_fd_sc_hd__inv_1.gds")
    with pytest.raises(FileExistsError):
        audit_module.audit(source, output, checker=FixtureChecker())


def test_external_audit_rejects_modified_inputs_and_undetected_control(tmp_path, monkeypatch):
    source, gds, _ = fixture_input(tmp_path, monkeypatch)
    gds.write_bytes(b"modified")
    output = tmp_path / "out"
    with pytest.raises(ValueError, match="Missing or modified"):
        audit_module.audit(source, output, checker=FixtureChecker())
    assert not output.exists()

    source, _, _ = fixture_input(tmp_path / "other", monkeypatch)
    output = tmp_path / "other" / "out"
    with pytest.raises(RuntimeError, match="screen failed"):
        audit_module.audit(source, output, checker=FixtureChecker(detect_control=False))
    assert not json.loads((output / "summary.json").read_text())["control"]["detected"]


def test_external_checker_error_is_saved_and_fails_the_audit(tmp_path, monkeypatch):
    source, _, _ = fixture_input(tmp_path, monkeypatch)

    class FailedChecker(FixtureChecker):
        def run_full(self, path, top_cell, evidence_dir):
            if Path(path).name == "sky130_fd_sc_hd__inv_1.gds":
                raise audit_module.CheckerError("checker unavailable")
            return super().run_full(path, top_cell, evidence_dir)

    output = tmp_path / "out"
    with pytest.raises(RuntimeError, match="screen failed"):
        audit_module.audit(source, output, checker=FailedChecker())
    saved = json.loads((output / "sky130_fd_sc_hd__inv_1.json").read_text())
    assert saved["status"] == "ERROR"
    assert saved["error"] == "checker unavailable"
