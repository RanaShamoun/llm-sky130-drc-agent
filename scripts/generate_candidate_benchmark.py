"""Generate and label an exploratory synthetic width/spacing candidate set."""

import argparse
import sys
from pathlib import Path

import klayout.db as db

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from drc_explain.common import read_json, sha256, write_json  # noqa: E402
from drc_explain.layouts import inspect_layout  # noqa: E402
from drc_explain.runner import Checker, CheckerError  # noqa: E402
from scripts.audit_rectilinear_oracle import check_rule  # noqa: E402


NAME = "synthetic-candidate-20261212"
VALUES_NM = (100, 120, 125, 130, 135, 140, 145, 150, 160, 180)


def designs():
    rows = []
    for layer in ("m1", "m2"):
        for kind in ("width", "spacing", "combined"):
            count = 5 if kind == "combined" else len(VALUES_NM)
            for index in range(count):
                length = 610 + 10 * index
                width = VALUES_NM[index] if kind == "width" else 400
                gap = VALUES_NM[index] if kind == "spacing" else None
                if kind == "combined":
                    width = (125, 135, 140, 145, 155)[index]
                    gap = (155, 125, 140, 135, 145)[index]
                boxes = [[0, 0, width, length]]
                if gap is not None:
                    boxes.append([width + gap, 0, 2 * width + gap, length])
                rules = []
                expected = {}
                if kind in {"width", "combined"}:
                    rule = f"{layer}.1"
                    rules.append(rule)
                    expected[rule] = "FAIL" if width < 140 else "PASS"
                if kind in {"spacing", "combined"}:
                    rule = f"{layer}.2"
                    rules.append(rule)
                    expected[rule] = "FAIL" if gap < 140 else "PASS"
                subject = "width and spacing" if kind == "combined" else kind
                rows.append({
                    "case_id": f"n{len(rows) + 1:03}",
                    "case_type": kind,
                    "layer": layer,
                    "boxes_nm": boxes,
                    "question": f"Check ordinary metal{layer[-1]} {subject} in TOP.",
                    "relevant_rule_ids": rules,
                    "expected_by_construction": expected,
                })
    return rows


def generate(root):
    root = Path(root)
    public = root / "public" / NAME
    gold = root / "gold" / NAME
    if public.exists() or gold.exists():
        raise FileExistsError("Candidate public or gold directory already exists.")
    public.mkdir(parents=True)
    gold.mkdir(parents=True)
    layers = read_json(ROOT / "data/rules.json")["layers"]
    cases = []
    rows = designs()
    for row in rows:
        layout = db.Layout()
        layout.dbu = 0.001
        top = layout.create_cell("TOP")
        layer = layers[row["layer"]]
        index = layout.layer(layer["layer"], layer["datatype"])
        for box in row["boxes_nm"]:
            top.shapes(index).insert(db.Box(*box))
        path = public / f"{row['case_id']}.gds"
        options = db.SaveLayoutOptions()
        options.gds2_write_timestamps = False
        layout.write(str(path), options)
        digest = sha256(path)
        row["gds_path"] = f"{NAME}/{path.name}"
        row["gds_sha256"] = digest
        cases.append({
            "case_id": row["case_id"],
            "split": "benchmark",
            "question": row["question"],
            "gds_path": row["gds_path"],
            "gds_sha256": digest,
            "layout": inspect_layout(path),
        })
    write_json(public / "cases.json", cases)
    write_json(gold / "designs.json", rows)
    return len(cases)


def label(root, evidence_dir, checker=None):
    root = Path(root)
    gold = root / "gold" / NAME
    output = gold / "labels.json"
    if output.exists():
        raise FileExistsError(f"Candidate labels already exist: {output}")
    rows = read_json(gold / "designs.json")
    cases = read_json(root / "public" / NAME / "cases.json")
    by_id = {case["case_id"]: case for case in cases}
    if len(rows) != 50 or len(by_id) != 50 or {row["case_id"] for row in rows} != set(by_id):
        raise ValueError("Candidate case and design IDs must match uniquely.")
    evidence_dir = Path(evidence_dir)
    evidence_dir.mkdir(parents=True, exist_ok=False)
    checker = checker or Checker()
    labels = []
    failures = []
    for row in rows:
        case_id = row["case_id"]
        case = by_id[case_id]
        path = (root / "public" / case["gds_path"]).resolve()
        if not path.is_relative_to((root / "public" / NAME).resolve()):
            raise ValueError(f"Candidate path escapes its directory: {case_id}")
        if (
            row["gds_path"] != case["gds_path"]
            or row["question"] != case["question"]
            or case["split"] != "benchmark"
            or sha256(path) != case["gds_sha256"]
            or row["gds_sha256"] != case["gds_sha256"]
            or inspect_layout(path) != case["layout"]
        ):
            raise ValueError(f"Candidate public input mismatch: {case_id}")
        if (
            not row["relevant_rule_ids"]
            or len(set(row["relevant_rule_ids"])) != len(row["relevant_rule_ids"])
            or set(row["relevant_rule_ids"]) != set(row["expected_by_construction"])
        ):
            raise ValueError(f"Invalid candidate rule labels: {case_id}")
        arithmetic = {
            rule: check_rule(case["layout"], rule)
            for rule in row["relevant_rule_ids"]
        }
        try:
            result = checker.run_full(path, evidence_dir=evidence_dir / case_id)
        except CheckerError as exc:
            failures.append({"case_id": case_id, "error": str(exc)})
            continue
        if result["gds_sha256"] != case["gds_sha256"] or sha256(path) != case["gds_sha256"]:
            raise ValueError(f"Candidate layout changed during checking: {case_id}")
        if not set(row["relevant_rule_ids"]) <= set(result["categories"]):
            raise ValueError(f"Candidate rule missing from report: {case_id}")
        violated = {item["rule_id"] for item in result["violations"]}
        statuses = {
            rule: "FAIL" if rule in violated else "PASS"
            for rule in row["relevant_rule_ids"]
        }
        if statuses != row["expected_by_construction"] or statuses != arithmetic:
            failures.append({
                "case_id": case_id,
                "construction": row["expected_by_construction"],
                "arithmetic": arithmetic,
                "deck": statuses,
            })
        labels.append({
            "case_id": case_id,
            "split": "benchmark",
            "case_type": row["case_type"],
            "pair_id": None,
            "gds_sha256": case["gds_sha256"],
            "relevant_rule_ids": row["relevant_rule_ids"],
            "rule_status": statuses,
            "verdict": "FAIL" if "FAIL" in statuses.values() else "PASS",
            "violations": [v for v in result["violations"] if v["rule_id"] in statuses],
            "provenance": result["provenance"],
        })
        print(f"{case_id}: checked", flush=True)
    summary = {
        "scope": (
            "Exploratory synthetic candidate; not an agent evaluation, "
            "independent layout family, or independent foundry oracle."
        ),
        "cases": len(rows),
        "completed": len(labels),
        "failures": failures,
        "input_sha256": {
            "cases": sha256(root / "public" / NAME / "cases.json"),
            "designs": sha256(gold / "designs.json"),
            "script": sha256(Path(__file__)),
            "arithmetic": sha256(ROOT / "scripts/audit_rectilinear_oracle.py"),
            "checker": sha256(ROOT / "src/drc_explain/runner.py"),
            "layout_reader": sha256(ROOT / "src/drc_explain/layouts.py"),
            "rules": sha256(ROOT / "data/rules.json"),
        },
    }
    write_json(evidence_dir / "summary.json", summary)
    if failures or len(labels) != len(rows):
        raise RuntimeError(f"Candidate labeling failed; inspect {evidence_dir}")
    write_json(output, labels)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("generate", "label"))
    parser.add_argument("--root", type=Path, default=ROOT / "eval")
    parser.add_argument("--evidence-dir", type=Path)
    args = parser.parse_args()
    if args.action == "generate":
        if args.evidence_dir is not None:
            parser.error("--evidence-dir is only valid for labeling.")
        print(f"Generated {generate(args.root)} candidate cases.")
    else:
        if args.evidence_dir is None:
            parser.error("--evidence-dir is required for labeling.")
        summary = label(args.root, args.evidence_dir)
        print(f"Labeled {summary['completed']} candidate cases.")


if __name__ == "__main__":
    main()
