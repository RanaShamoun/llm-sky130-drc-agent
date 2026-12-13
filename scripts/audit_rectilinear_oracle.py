"""Compare archived labels with a narrow arithmetic width/spacing oracle."""

import argparse
import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from drc_explain.common import read_json, sha256  # noqa: E402
from drc_explain.layouts import inspect_layout  # noqa: E402


LIMIT = Decimal("0.140")
GRID = Decimal("0.005")
SUPPORTED_RULES = {"m1.1", "m1.2", "m2.1", "m2.2"}


class OutsideAuditScope(ValueError):
    """A layout or rule is outside this arithmetic oracle's narrow scope."""


def check_rule(layout, rule):
    if rule not in SUPPORTED_RULES:
        raise OutsideAuditScope("Rule is not a supported width or spacing rule.")
    if not layout["layers"]:
        raise OutsideAuditScope("Layout has no geometry.")
    for layer in layout["layers"]:
        if layer["name"] not in {"li", "m1", "m2", "via"}:
            raise OutsideAuditScope("Layout contains an unrecognized layer.")
        for polygon in layer["polygons"]:
            if not polygon["is_rectangle"]:
                raise OutsideAuditScope("Layout contains non-rectangular geometry.")
            box = [Decimal(str(value)) for value in polygon["bbox_um"]]
            if any(value % GRID for value in box):
                raise OutsideAuditScope("Layout contains off-grid geometry.")
            width, height = box[2] - box[0], box[3] - box[1]
            if width <= 0 or height <= 0:
                raise OutsideAuditScope("Layout contains degenerate geometry.")
            if layer["name"] in {"m1", "m2"} and min(width, height) >= 3:
                raise OutsideAuditScope("Layout contains wide metal.")
            if layer["name"] == "via" and (width != Decimal("0.15") or height != Decimal("0.15")):
                raise OutsideAuditScope("Layout contains an unsupported via.")

    layers = [layer for layer in layout["layers"] if layer["name"] == rule[:2]]
    if len(layers) != 1 or not layers[0]["polygons"]:
        raise OutsideAuditScope("Required metal layer is absent or ambiguous.")
    boxes = [
        tuple(Decimal(str(value)) for value in polygon["bbox_um"])
        for polygon in layers[0]["polygons"]
    ]
    if all((box[1], box[3]) == (boxes[0][1], boxes[0][3]) for box in boxes):
        spans = sorted((box[0], box[2]) for box in boxes)
    elif all((box[0], box[2]) == (boxes[0][0], boxes[0][2]) for box in boxes):
        spans = sorted((box[1], box[3]) for box in boxes)
    else:
        raise OutsideAuditScope("Metal rectangles are not aligned in a single row or column.")
    gaps = [right[0] - left[1] for left, right in zip(spans, spans[1:])]
    if any(gap <= 0 for gap in gaps):
        raise OutsideAuditScope("Metal rectangles touch or overlap.")
    if rule.endswith(".1"):
        violates = any(min(box[2] - box[0], box[3] - box[1]) < LIMIT for box in boxes)
    else:
        violates = any(gap < LIMIT for gap in gaps)
    return "FAIL" if violates else "PASS"


def audit(dataset):
    if dataset not in {"exposed", "heldout"}:
        raise ValueError("Dataset must be exposed or heldout.")
    public = ROOT / "eval/public"
    cases_path = public / ("heldout/cases.json" if dataset == "heldout" else "cases.json")
    labels_path = ROOT / "eval/gold" / ("heldout/labels.json" if dataset == "heldout" else "labels.json")
    cases = [case for case in read_json(cases_path) if case["split"] == "benchmark"]
    labels = [label for label in read_json(labels_path) if label["split"] == "benchmark"]
    cases_by_id = {case["case_id"]: case for case in cases}
    labels_by_id = {label["case_id"]: label for label in labels}
    if (
        len(cases_by_id) != len(cases)
        or len(labels_by_id) != len(labels)
        or set(cases_by_id) != set(labels_by_id)
    ):
        raise ValueError("Public cases and gold labels must have matching unique IDs.")

    checked = []
    skipped = []
    for case in cases:
        case_id = case["case_id"]
        label = labels_by_id[case_id]
        relevant = label["relevant_rule_ids"]
        statuses = label["rule_status"]
        if (
            not relevant
            or len(set(relevant)) != len(relevant)
            or set(relevant) != set(statuses)
            or any(status not in {"PASS", "FAIL"} for status in statuses.values())
        ):
            raise ValueError(f"Invalid rule labels: {case_id}")
        path = (public / case["gds_path"]).resolve()
        if not path.is_relative_to(public.resolve()):
            raise ValueError(f"GDS path escapes public root: {case_id}")
        if sha256(path) != case["gds_sha256"] or label["gds_sha256"] != case["gds_sha256"]:
            raise ValueError(f"GDS hash mismatch: {case_id}")
        layout = inspect_layout(path, case["layout"]["top_cell"])
        if layout != case["layout"]:
            raise ValueError(f"Stored layout inspection mismatch: {case_id}")
        for rule, archived_status in statuses.items():
            try:
                status = check_rule(layout, rule)
            except OutsideAuditScope as exc:
                skipped.append({"case_id": case_id, "rule_id": rule, "reason": str(exc)})
                continue
            checked.append({
                "case_id": case_id,
                "rule_id": rule,
                "arithmetic_status": status,
                "archived_status": archived_status,
                "matches": status == archived_status,
            })
    if not checked:
        raise ValueError("No rule instances were eligible for arithmetic validation.")
    return {
        "dataset": dataset,
        "scope": (
            "Exploratory arithmetic cross-check of ordinary aligned rectangular metal "
            "width and spacing. Uses KLayout to read GDS and the same 0.140um rule "
            "limit; no DRC deck is executed. Not an independent foundry oracle."
        ),
        "input_sha256": {
            "cases": sha256(cases_path),
            "labels": sha256(labels_path),
            "layout_reader": sha256(ROOT / "src/drc_explain/layouts.py"),
            "script": sha256(Path(__file__)),
        },
        "checked_rule_instances": len(checked),
        "checked_cases": len({item["case_id"] for item in checked}),
        "mismatches": sum(not item["matches"] for item in checked),
        "skipped_rule_instances": len(skipped),
        "skipped_reasons": dict(Counter(item["reason"] for item in skipped)),
        "checked": checked,
        "skipped": skipped,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=("exposed", "heldout"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.dataset)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2)
        output.write("\n")
    print(json.dumps({key: value for key, value in result.items() if key not in {"checked", "skipped"}}, indent=2))
    if result["mismatches"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
