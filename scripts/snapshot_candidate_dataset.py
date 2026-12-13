"""Snapshot or verify the synthetic candidate inputs and evaluator labels."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from drc_explain.common import read_json, sha256  # noqa: E402
from drc_explain.experiments import model_input  # noqa: E402
from drc_explain.layouts import inspect_layout  # noqa: E402
from drc_explain.scoring import probe_labels_as_verdicts  # noqa: E402
from scripts.audit_layout_uniqueness import audit  # noqa: E402
from scripts.audit_rectilinear_oracle import check_rule  # noqa: E402
from scripts.generate_candidate_benchmark import NAME  # noqa: E402


def _unique_by_id(rows, description):
    indexed = {row["case_id"]: row for row in rows}
    if len(indexed) != len(rows):
        raise ValueError(f"Duplicate {description} IDs.")
    return indexed


def snapshot(eval_root):
    eval_root = Path(eval_root).resolve()
    public = eval_root / "public"
    candidate = public / NAME
    gold = eval_root / "gold" / NAME
    files = {
        "cases": candidate / "cases.json",
        "probes": candidate / "probes.json",
        "labels": gold / "labels.json",
        "probe_labels": gold / "probe_labels.json",
        "designs": gold / "designs.json",
        "crosscheck": gold / "crosscheck.json",
        "exposed_cases": public / "cases.json",
        "heldout_cases": public / "heldout" / "cases.json",
    }
    data = {key: read_json(path) for key, path in files.items()}
    cases = _unique_by_id(data["cases"], "candidate")
    probes = _unique_by_id(data["probes"], "probe")
    labels = _unique_by_id(data["labels"], "label")
    designs = _unique_by_id(data["designs"], "design")
    probe_labels = _unique_by_id(data["probe_labels"], "probe label")
    if (
        len(cases) != 50
        or len(probes) != 12
        or set(cases) != set(labels)
        or set(cases) != set(designs)
        or set(probes) != set(probe_labels)
        or set(cases) & set(probes)
    ):
        raise ValueError("Candidate inputs and labels have unexpected IDs or counts.")
    probe_labels_as_verdicts(data["probe_labels"])

    layout_hashes = {}
    for row in data["cases"] + data["probes"]:
        case_id = row["case_id"]
        if not isinstance(row.get("question"), str) or not row["question"].strip():
            raise ValueError(f"Invalid question: {case_id}")
        if row.get("gds_path") is None:
            if case_id in cases or "layout" in row or "gds_sha256" in row:
                raise ValueError(f"Invalid layout fields: {case_id}")
            continue
        path = (public / row["gds_path"]).resolve()
        if not path.is_relative_to(candidate) or path.suffix.lower() != ".gds":
            raise ValueError(f"Layout path is outside the candidate directory: {case_id}")
        if sha256(path) != row["gds_sha256"] or inspect_layout(path) != row["layout"]:
            raise ValueError(f"Layout hash or inspection mismatch: {case_id}")
        layout_hashes[case_id] = row["gds_sha256"]

    for case_id, case in cases.items():
        label = labels[case_id]
        design = designs[case_id]
        rules = label["relevant_rule_ids"]
        statuses = label["rule_status"]
        if (
            case["split"] != "benchmark"
            or label["split"] != "benchmark"
            or case["question"] != design["question"]
            or case["gds_path"] != design["gds_path"]
            or case["gds_sha256"] != design["gds_sha256"]
            or case["gds_sha256"] != label["gds_sha256"]
            or not rules
            or len(rules) != len(set(rules))
            or set(rules) != set(statuses)
            or rules != design["relevant_rule_ids"]
            or statuses != design["expected_by_construction"]
            or any(status not in {"PASS", "FAIL"} for status in statuses.values())
            or label["verdict"] != ("FAIL" if "FAIL" in statuses.values() else "PASS")
        ):
            raise ValueError(f"Candidate label or construction mismatch: {case_id}")
        if any(check_rule(case["layout"], rule) != statuses[rule] for rule in rules):
            raise ValueError(f"Arithmetic check mismatch: {case_id}")
        violations = {item["rule_id"] for item in label["violations"]}
        if violations != {rule for rule, status in statuses.items() if status == "FAIL"}:
            raise ValueError(f"Violation status mismatch: {case_id}")

    crosscheck = data["crosscheck"]
    expected_hashes = {
        "cases": sha256(files["cases"]),
        "designs": sha256(files["designs"]),
        "script": sha256(ROOT / "scripts/generate_candidate_benchmark.py"),
        "arithmetic": sha256(ROOT / "scripts/audit_rectilinear_oracle.py"),
        "checker": sha256(ROOT / "src/drc_explain/runner.py"),
        "layout_reader": sha256(ROOT / "src/drc_explain/layouts.py"),
        "rules": sha256(ROOT / "data/rules.json"),
    }
    if (
        crosscheck["cases"] != 50
        or crosscheck["completed"] != 50
        or crosscheck["failures"]
        or crosscheck["input_sha256"] != expected_hashes
    ):
        raise ValueError("Candidate checker cross-check provenance mismatch.")

    geometry = audit(
        [files["exposed_cases"], files["heldout_cases"], files["cases"]], public
    )
    if any(
        any(record["case_id"] in cases for record in group["records"])
        for group in geometry["duplicate_groups"]
    ):
        raise ValueError("Candidate geometry overlaps another audited record.")
    inputs = [model_input(item) for item in data["cases"] + data["probes"]]
    return {
        "scope": (
            "Dataset snapshot only, not a preregistered or completed model "
            "evaluation. Synthetic layouts share design families; the arithmetic "
            "check and deck are not independent foundry oracles."
        ),
        "case_count": len(cases),
        "probe_count": len(probes),
        "model_inputs_sha256": hashlib.sha256(
            json.dumps(inputs, sort_keys=True).encode()
        ).hexdigest(),
        "input_sha256": {name: sha256(path) for name, path in files.items()},
        "gds_sha256_by_case": layout_hashes,
    }


def verify(eval_root, lock_path):
    if snapshot(eval_root) != read_json(lock_path):
        raise ValueError("Candidate dataset differs from the saved snapshot.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("snapshot", "verify"))
    parser.add_argument("--eval-root", type=Path, default=ROOT / "eval")
    parser.add_argument("--file", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "snapshot":
        value = snapshot(args.eval_root)
        args.file.parent.mkdir(parents=True, exist_ok=True)
        with args.file.open("x", encoding="utf-8") as output:
            json.dump(value, output, indent=2, sort_keys=True)
            output.write("\n")
        print(f"Saved dataset snapshot: {args.file}")
    else:
        verify(args.eval_root, args.file)
        print("Candidate dataset matches the saved snapshot.")


if __name__ == "__main__":
    main()
