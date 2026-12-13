import json

import klayout.db as db
import pytest

from drc_explain.common import sha256
from drc_explain.layouts import inspect_layout
from scripts.audit_layout_uniqueness import audit, canonical_geometry


def layout(*boxes, layer=68):
    return {
        "layers": [{
            "layer": layer,
            "datatype": 20,
            "polygons": [{"is_rectangle": True, "bbox_um": box} for box in boxes],
        }],
    }


def test_translation_rotation_reflection_and_shape_order_are_equivalent():
    original = layout([0, 0, 0.5, 0.2], [0.65, 0, 0.85, 0.2])
    translated = layout([3.65, 4, 3.85, 4.2], [3, 4, 3.5, 4.2])
    rotated = layout([0, 0, 0.2, 0.5], [0, 0.65, 0.2, 0.85])
    reflected = layout([-0.5, 0, 0, 0.2], [-0.85, 0, -0.65, 0.2])
    assert canonical_geometry(original) == canonical_geometry(translated)
    assert canonical_geometry(original) == canonical_geometry(rotated)
    assert canonical_geometry(original) == canonical_geometry(reflected)


def test_dimension_spacing_and_layers_remain_distinct():
    original = layout([0, 0, 0.5, 0.2], [0.65, 0, 0.85, 0.2])
    different_gap = layout([0, 0, 0.5, 0.2], [0.66, 0, 0.86, 0.2])
    different_layer = layout([0, 0, 0.5, 0.2], [0.65, 0, 0.85, 0.2], layer=69)
    assert canonical_geometry(original) != canonical_geometry(different_gap)
    assert canonical_geometry(original) != canonical_geometry(different_layer)


def test_non_rectangles_and_subnanometer_coordinates_are_rejected():
    bad = layout([0, 0, 0.5, 0.2])
    bad["layers"][0]["polygons"][0]["is_rectangle"] = False
    with pytest.raises(ValueError, match="rectangles only"):
        canonical_geometry(bad)
    with pytest.raises(ValueError, match="integer nanometer"):
        canonical_geometry(layout([0, 0, 0.5005, 0.2]))


def test_audit_checks_files_and_reports_equivalent_geometries(tmp_path):
    cases = []
    for case_id, box in [
        ("b001", db.Box(0, 0, 500, 200)),
        ("b002", db.Box(1000, 2000, 1200, 2500)),
    ]:
        gds = tmp_path / f"{case_id}.gds"
        drawing = db.Layout()
        drawing.dbu = 0.001
        top = drawing.create_cell("TOP")
        top.shapes(drawing.layer(68, 20)).insert(box)
        drawing.write(str(gds))
        cases.append({
            "case_id": case_id,
            "gds_path": gds.name,
            "gds_sha256": sha256(gds),
            "split": "benchmark",
            "layout": inspect_layout(gds),
        })
    manifest = tmp_path / "cases.json"
    manifest.write_text(json.dumps(cases))
    result = audit([manifest], tmp_path)
    assert len(result["duplicate_groups"]) == 1
    assert {row["case_id"] for row in result["duplicate_groups"][0]["records"]} == {
        "b001", "b002"
    }

    (tmp_path / "b001.gds").write_bytes(b"modified")
    with pytest.raises(ValueError, match="GDS hash mismatch"):
        audit([manifest], tmp_path)
