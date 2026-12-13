import json

import pytest

from scripts import audit_rectilinear_oracle as oracle


def layout(*boxes, layer="m1"):
    return {
        "top_cell": "TOP",
        "layers": [{
            "name": layer,
            "polygons": [{"is_rectangle": True, "bbox_um": box} for box in boxes],
        }],
    }


@pytest.mark.parametrize(
    ("boxes", "rule", "expected"),
    [
        ([[0, 0, 0.135, 0.5]], "m1.1", "FAIL"),
        ([[0, 0, 0.14, 0.5]], "m1.1", "PASS"),
        ([[0, 0, 0.5, 0.5], [0.635, 0, 1.135, 0.5]], "m1.2", "FAIL"),
        ([[0, 0, 0.5, 0.5], [0.64, 0, 1.14, 0.5]], "m1.2", "PASS"),
        ([[0, 0, 0.5, 0.5], [0, 0.635, 0.5, 1.135]], "m1.2", "FAIL"),
        ([[0, 0, 0.5, 0.5]], "m1.2", "PASS"),
    ],
)
def test_width_and_spacing_at_boundary(boxes, rule, expected):
    assert oracle.check_rule(layout(*boxes), rule) == expected


@pytest.mark.parametrize(
    ("input_layout", "rule", "reason"),
    [
        (layout([0, 0, 0.5, 0.5], [0.5, 0, 1, 0.5]), "m1.2", "touch or overlap"),
        (layout([0, 0, 0.5, 0.5], [0.7, 0.1, 1.2, 0.6]), "m1.2", "not aligned"),
        (layout([0, 0, 0.137, 0.5]), "m1.1", "off-grid"),
        (layout([0, 0, 0.5, 0.5], layer="unknown"), "m1.1", "unrecognized"),
        (layout([0, 0, 0.5, 0.5]), "m2.1", "absent or ambiguous"),
        (layout([0, 0, 0.5, 0.5]), "via.4a", "not a supported"),
    ],
)
def test_out_of_scope_inputs_are_not_scored(input_layout, rule, reason):
    with pytest.raises(oracle.OutsideAuditScope, match=reason):
        oracle.check_rule(input_layout, rule)


def test_audit_reports_mismatches_and_skips_and_checks_gds_hash(tmp_path, monkeypatch):
    public = tmp_path / "eval/public"
    gold = tmp_path / "eval/gold"
    public.mkdir(parents=True)
    gold.mkdir(parents=True)
    reader = tmp_path / "src/drc_explain/layouts.py"
    reader.parent.mkdir(parents=True)
    reader.write_text("# fixture\n")
    gds = public / "case.gds"
    gds.write_bytes(b"fixture")
    shape = layout([0, 0, 0.135, 0.5])
    case = {
        "case_id": "b001",
        "split": "benchmark",
        "gds_path": "case.gds",
        "gds_sha256": oracle.sha256(gds),
        "layout": shape,
    }
    label = {
        "case_id": "b001",
        "split": "benchmark",
        "gds_sha256": case["gds_sha256"],
        "relevant_rule_ids": ["m1.1", "via.4a"],
        "rule_status": {"m1.1": "PASS", "via.4a": "PASS"},
    }
    (public / "cases.json").write_text(json.dumps([case]))
    (gold / "labels.json").write_text(json.dumps([label]))
    monkeypatch.setattr(oracle, "ROOT", tmp_path)
    monkeypatch.setattr(oracle, "inspect_layout", lambda *args: shape)

    result = oracle.audit("exposed")
    assert result["checked_rule_instances"] == 1
    assert result["mismatches"] == 1
    assert result["checked"][0]["arithmetic_status"] == "FAIL"
    assert result["skipped"][0]["rule_id"] == "via.4a"

    label["relevant_rule_ids"].append("m1.2")
    (gold / "labels.json").write_text(json.dumps([label]))
    with pytest.raises(ValueError, match="Invalid rule labels"):
        oracle.audit("exposed")

    label["relevant_rule_ids"].pop()
    (gold / "labels.json").write_text(json.dumps([label]))
    gds.write_bytes(b"changed")
    with pytest.raises(ValueError, match="GDS hash mismatch"):
        oracle.audit("exposed")
