"""Explore configured-deck metal width and spacing behavior at the rule limit."""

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


VALUES_NM = (135, 140, 145)


def cases():
    for layer in ("m1", "m2"):
        for kind, suffix in (("width", "1"), ("spacing", "2")):
            for value in VALUES_NM:
                yield {
                    "case_id": f"{layer}-{kind}-{value}",
                    "layer": layer,
                    "rule_id": f"{layer}.{suffix}",
                    "kind": kind,
                    "value_nm": value,
                }


def write_layout(case, path, layers):
    layout = db.Layout()
    layout.dbu = 0.001
    top = layout.create_cell("TOP")
    spec = layers[case["layer"]]
    target = layout.layer(spec["layer"], spec["datatype"])
    value = case["value_nm"]
    if case["kind"] == "width":
        boxes = [(0, 0, value, 500)]
    else:
        boxes = [(0, 0, 500, 500), (500 + value, 0, 1000 + value, 500)]
    for box in boxes:
        top.shapes(target).insert(db.Box(*box))
    options = db.SaveLayoutOptions()
    options.gds2_write_timestamps = False
    layout.write(str(path), options)


def audit(output_dir, checker=None):
    output_dir = Path(output_dir)
    rules = read_json(ROOT / "data/rules.json")
    for rule_id in ("m1.1", "m1.2", "m2.1", "m2.2"):
        matching = [rule for rule in rules["rules"] if rule["rule_id"] == rule_id]
        if len(matching) != 1 or matching[0]["limit_um"] != 0.14:
            raise ValueError(f"Expected one 0.140 um rule in catalog: {rule_id}")
    output_dir.mkdir(parents=True, exist_ok=False)
    checker = checker or Checker()
    layers = rules["layers"]
    results = []
    for case in cases():
        case_dir = output_dir / case["case_id"]
        case_dir.mkdir()
        gds = case_dir / "input.gds"
        write_layout(case, gds, layers)
        digest = sha256(gds)
        arithmetic = check_rule(inspect_layout(gds), case["rule_id"])
        entry = {
            **case,
            "gds_sha256": digest,
            "arithmetic_status": arithmetic,
        }
        try:
            result = checker.run_full(gds, evidence_dir=case_dir / "checker")
        except CheckerError as exc:
            entry.update(status="ERROR", error=str(exc))
        else:
            if result["gds_sha256"] != digest or sha256(gds) != digest:
                raise ValueError(f"Layout changed during checking: {case['case_id']}")
            if case["rule_id"] not in result["categories"]:
                raise ValueError(f"Rule missing from report: {case['case_id']}")
            deck_status = (
                "FAIL"
                if any(v["rule_id"] == case["rule_id"] for v in result["violations"])
                else "PASS"
            )
            entry.update(
                status="COMPLETED",
                deck_status=deck_status,
                matches=deck_status == arithmetic,
                provenance=result["provenance"],
            )
        write_json(case_dir / "audit.json", entry)
        results.append(entry)
        print(f"{case['case_id']}: {entry['status']}", flush=True)

    summary = {
        "scope": (
            "Exploratory checker-only tests of isolated rectangular metal width and "
            "spacing at 135, 140, and 145 nm. Arithmetic shares the documented "
            "limit and KLayout GDS reader; it is not an independent foundry oracle. "
            "These cases are not a fresh agent benchmark."
        ),
        "input_sha256": {
            "script": sha256(Path(__file__)),
            "arithmetic": sha256(ROOT / "scripts/audit_rectilinear_oracle.py"),
            "checker": sha256(ROOT / "src/drc_explain/runner.py"),
            "layout_reader": sha256(ROOT / "src/drc_explain/layouts.py"),
            "rules": sha256(ROOT / "data/rules.json"),
        },
        "results": results,
    }
    write_json(output_dir / "summary.json", summary)
    if any(entry["status"] != "COMPLETED" or not entry["matches"] for entry in results):
        raise RuntimeError(f"Boundary audit has errors or mismatches; inspect {output_dir}")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    summary = audit(args.output_dir)
    print(f"Matched {len(summary['results'])} boundary cases.")


if __name__ == "__main__":
    main()
