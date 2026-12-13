"""Replay a deterministic retrieval baseline against archived full-deck reports."""

import argparse
import hashlib
import json
import sys
from contextlib import nullcontext
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from drc_explain.common import read_json, sha256  # noqa: E402
from drc_explain.reports import parse_report  # noqa: E402
from drc_explain.scoring import aggregate  # noqa: E402
from drc_explain.tools import retrieve_rules  # noqa: E402
from scripts.generate_candidate_benchmark import NAME  # noqa: E402
from scripts.snapshot_candidate_dataset import verify as verify_candidate  # noqa: E402


def select_rules(question):
    rules = retrieve_rules(question, limit=8)["rules"]
    if not rules:
        return []
    highest_score = rules[0]["retrieval_score"]
    return [rule for rule in rules if rule["retrieval_score"] == highest_score]


def predict(question, report):
    rules = select_rules(question)
    if not rules:
        return {
            "verdict": "REFUSE",
            "selections": [],
            "checks": [],
            "explanation": "No supported rule was retrieved.",
        }

    checks = []
    for rule in rules:
        rule_id = rule["rule_id"]
        if rule_id not in report["categories"]:
            raise ValueError(f"Selected rule missing from archived report: {rule_id}")
        violations = [
            item for item in report["violations"] if item["rule_id"] == rule_id
        ]
        measurements = sorted(
            {
                marker["measured_um"]
                for violation in violations
                for marker in violation["markers"]
                if marker.get("measured_um") is not None
            }
        )
        checks.append(
            {
                "rule_id": rule_id,
                "status": "FAIL" if violations else "PASS",
                "limit_um": rule["limit_um"],
                "measured_values_um": measurements,
            }
        )
    return {
        "verdict": "FAIL" if any(c["status"] == "FAIL" for c in checks) else "PASS",
        "selections": [{"rule_id": rule["rule_id"]} for rule in rules],
        "checks": checks,
    }


def evaluate(dataset, reports_dir=None):
    if dataset not in {"exposed", "heldout", "candidate"}:
        raise ValueError("Dataset must be exposed, heldout or candidate.")
    if dataset == "candidate":
        if reports_dir is None:
            raise ValueError("Candidate evaluation requires a reports directory.")
        verify_candidate(
            ROOT / "eval", ROOT / "eval/gold/review/synthetic-candidate-snapshot-20261212.json"
        )
    elif reports_dir is not None:
        raise ValueError("A reports directory is only supported for the candidate dataset.")
    suffix = {"exposed": "", "heldout": "heldout", "candidate": NAME}[dataset]
    public = ROOT / "eval/public"
    cases_path = public / suffix / "cases.json"
    gold_root = ROOT / "eval/gold" / suffix
    labels_path = gold_root / "labels.json"
    archive_path = gold_root / "oracle_reports.zip"
    cases = [c for c in read_json(cases_path) if c.get("split") == "benchmark"]
    expected_count = 24 if dataset == "heldout" else 50
    if len(cases) != expected_count or len({c["case_id"] for c in cases}) != len(cases):
        raise ValueError("Unexpected number of cases or duplicate case IDs.")

    labels = [x for x in read_json(labels_path) if x.get("split") == "benchmark"]
    labels_by_id = {label["case_id"]: label for label in labels}
    if len(labels) != expected_count or set(labels_by_id) != {
        case["case_id"] for case in cases
    }:
        raise ValueError("Public cases and gold labels differ.")
    if any(
        labels_by_id[case["case_id"]]["gds_sha256"] != case["gds_sha256"]
        for case in cases
    ):
        raise ValueError("Public and gold layout hashes differ.")

    records = []
    report_digest = hashlib.sha256()
    source = nullcontext(Path(reports_dir)) if dataset == "candidate" else ZipFile(archive_path)
    with source as reports:
        for case in cases:
            path = (public / case["gds_path"]).resolve()
            if not path.is_relative_to(public.resolve()):
                raise ValueError("Layout path escapes the public dataset.")
            if sha256(path) != case["gds_sha256"]:
                raise ValueError(f"Layout hash mismatch: {case['case_id']}")
            if not case["case_id"].isalnum():
                raise ValueError(f"Invalid case ID: {case['case_id']}")
            if dataset == "candidate":
                report_data = (reports / case["case_id"] / "report.lyrdb").read_bytes()
                result_data = (reports / case["case_id"] / "result.json").read_bytes()
                for name, content in (("report.lyrdb", report_data), ("result.json", result_data)):
                    report_digest.update(f"{case['case_id']}/{name}".encode() + b"\0")
                    report_digest.update(hashlib.sha256(content).digest())
            else:
                report_data = reports.read(f"{case['case_id']}/report.lyrdb")
                result_data = reports.read(f"{case['case_id']}/result.json")
            report = parse_report(BytesIO(report_data))
            archived = json.loads(result_data)
            if (
                archived["gds_sha256"] != case["gds_sha256"]
                or archived["violations"] != report["violations"]
                or (
                    dataset == "candidate"
                    and (
                        archived["categories"] != report["categories"]
                        or archived["provenance"] != labels_by_id[case["case_id"]]["provenance"]
                    )
                )
            ):
                raise ValueError(f"Archived report mismatch: {case['case_id']}")
            records.append(
                {
                    "case_id": case["case_id"],
                    "result": predict(case["question"], report),
                }
            )

    metrics = aggregate(records, labels, [c["case_id"] for c in cases])
    return {
        "method": "Highest lexical retrieval score, retaining ties; replay selected rules against archived full-deck reports.",
        "scope": "Benchmark cases only; no refusal-probe, live runtime, or independent-oracle evaluation.",
        "dataset": dataset,
        "input_sha256": {
            "cases": sha256(cases_path),
            "labels": sha256(labels_path),
            **(
                {
                    "oracle_reports": report_digest.hexdigest(),
                    "dataset_snapshot": sha256(
                        ROOT / "eval/gold/review/synthetic-candidate-snapshot-20261212.json"
                    ),
                }
                if dataset == "candidate"
                else {"oracle_archive": sha256(archive_path)}
            ),
            "rules": sha256(ROOT / "data/rules.json"),
            "retrieval": sha256(ROOT / "src/drc_explain/tools.py"),
            "parser": sha256(ROOT / "src/drc_explain/reports.py"),
            "scoring": sha256(ROOT / "src/drc_explain/scoring.py"),
            "script": sha256(Path(__file__)),
        },
        "metrics": metrics,
        "records": records,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=("exposed", "heldout", "candidate"), required=True)
    parser.add_argument("--reports-dir", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate(args.dataset, args.reports_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2)
        output.write("\n")
    metrics = result["metrics"]
    print(
        json.dumps(
            {
                "dataset": args.dataset,
                "cases": metrics["expected_count"],
                "verdict_accuracy": metrics["verdict_accuracy"],
                "selection_precision": metrics["selection_precision"],
                "selection_recall": metrics["selection_recall"],
                "selection_exact_accuracy": metrics["selection_exact_accuracy"],
                "grounding_rate": metrics["grounding_rate"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
