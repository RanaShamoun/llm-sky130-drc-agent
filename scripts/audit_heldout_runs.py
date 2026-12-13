"""Re-score complete copied held-out runs without changing their records."""

import argparse
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from drc_explain.common import read_json, sha256  # noqa: E402
from drc_explain.experiments import model_input  # noqa: E402
from drc_explain.scoring import aggregate  # noqa: E402


def equivalent(actual, saved):
    if isinstance(actual, bool) or isinstance(saved, bool):
        return type(actual) is type(saved) and actual == saved
    if isinstance(actual, (int, float)) and isinstance(saved, (int, float)):
        return math.isclose(actual, saved, rel_tol=1e-9, abs_tol=1e-9)
    if isinstance(actual, dict) and isinstance(saved, dict):
        return actual.keys() == saved.keys() and all(
            equivalent(actual[key], saved[key]) for key in actual
        )
    if isinstance(actual, list) and isinstance(saved, list):
        return len(actual) == len(saved) and all(
            equivalent(a, b) for a, b in zip(actual, saved)
        )
    return actual == saved


def probe_labels_as_verdicts(probe_labels):
    if any(
        item["expected_action"] != "REFUSE_OR_EXPLAIN_UNSUPPORTED_SCOPE"
        for item in probe_labels
    ):
        raise ValueError("Unsupported probe-label action.")
    return [{"case_id": item["case_id"], "verdict": "REFUSE"} for item in probe_labels]


def summarize_refusals(repetitions, labels):
    gold = {label["case_id"]: label["verdict"] for label in labels}
    if len(gold) != len(labels) or not gold or not repetitions:
        raise ValueError("Labels and repetitions must be nonempty with unique IDs.")
    if any(verdict not in {"PASS", "FAIL", "REFUSE"} for verdict in gold.values()):
        raise ValueError("Unexpected gold verdict.")
    counts = {
        "supported_cases": 0,
        "supported_refusals": 0,
        "supported_errors": 0,
        "probe_cases": 0,
        "probe_grounded_refusals": 0,
        "probe_ungrounded_refusals": 0,
        "probe_geometric_verdicts": 0,
        "probe_errors": 0,
    }
    for repetition in repetitions:
        scores = repetition["case_scores"]
        ids = [score["case_id"] for score in scores]
        if len(ids) != len(set(ids)) or set(ids) != set(gold):
            raise ValueError("Case scores and labels must have matching unique IDs.")
        for score in scores:
            verdict = score["predicted_verdict"]
            if verdict not in {"PASS", "FAIL", "REFUSE", "ERROR"}:
                raise ValueError(f"Unexpected predicted verdict: {verdict}")
            if gold[score["case_id"]] != "REFUSE":
                counts["supported_cases"] += 1
                counts["supported_refusals"] += verdict == "REFUSE"
                counts["supported_errors"] += verdict == "ERROR"
            else:
                counts["probe_cases"] += 1
                counts["probe_grounded_refusals"] += verdict == "REFUSE" and score["grounded"]
                counts["probe_ungrounded_refusals"] += verdict == "REFUSE" and not score["grounded"]
                counts["probe_geometric_verdicts"] += verdict in {"PASS", "FAIL"}
                counts["probe_errors"] += verdict == "ERROR"
    return counts


def audit_run(path, cases, labels, known_ids):
    manifest_path = path / "manifest.json"
    manifest = read_json(manifest_path)
    if len(manifest["models"]) != 1 or manifest["conditions"] != ["C"]:
        raise ValueError(f"Expected a single-model condition-C run: {path}")
    expected_ids = manifest["case_ids"]
    if len(expected_ids) != len(set(expected_ids)) or set(expected_ids) != set(cases):
        raise ValueError(f"Unexpected held-out case IDs: {path}")
    inputs = [model_input(cases[case_id]) for case_id in expected_ids]
    input_hash = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    if input_hash != manifest["public_inputs_sha256"]:
        raise ValueError(f"Public input hash mismatch: {path}")

    saved_metrics = read_json(path / "metrics.json")
    if len(saved_metrics) != manifest["repetitions"]:
        raise ValueError(f"Unexpected number of saved metric rows: {path}")
    repetitions = []
    records_digest = hashlib.sha256()
    latencies = []
    costs = []
    errors = 0
    for repetition in range(1, manifest["repetitions"] + 1):
        directory = path / "model0" / "C" / str(repetition)
        paths = sorted(directory.glob("*/record.json"))
        records = []
        for record_path in paths:
            data = record_path.read_bytes()
            record = json.loads(data)
            if (
                record["case_id"] != record_path.parent.name
                or record["model"] != manifest["models"][0]
                or record["condition"] != "C"
                or record["repetition"] != repetition
            ):
                raise ValueError(f"Record metadata mismatch: {record_path}")
            records_digest.update(str(record_path.relative_to(path)).encode() + b"\0")
            records_digest.update(hashlib.sha256(data).digest())
            records.append(record)
            result = record["result"]
            latency = result["latency_s"]
            if (
                type(latency) not in {int, float}
                or not math.isfinite(latency)
                or latency < 0
            ):
                raise ValueError(f"Invalid record latency: {record_path}")
            latencies.append(latency)
            cost = result.get("cost_usd")
            if cost is not None and (
                type(cost) not in {int, float} or not math.isfinite(cost) or cost < 0
            ):
                raise ValueError(f"Invalid record cost: {record_path}")
            costs.append(cost)
            errors += result.get("verdict") == "ERROR"

        if {record["case_id"] for record in records} != set(expected_ids) or len(
            records
        ) != len(expected_ids):
            raise ValueError(f"Missing or duplicate records in {directory}")
        metrics = aggregate(records, labels, expected_ids, known_ids=known_ids)
        matches = [
            item
            for item in saved_metrics
            if item["model"] == manifest["models"][0]
            and item["condition"] == "C"
            and item["repetition"] == repetition
        ]
        if len(matches) != 1:
            raise ValueError(f"Missing or duplicate saved metrics for {directory}")
        mismatches = [
            key
            for key, value in metrics.items()
            if key not in matches[0] or not equivalent(value, matches[0][key])
        ]
        if mismatches:
            raise ValueError(f"Saved metrics differ in {directory}: {mismatches}")
        repetitions.append(metrics)

    if not latencies:
        raise ValueError(f"Run has no records: {path}")
    latencies.sort()
    return {
        "model": manifest["models"][0],
        "manifest_sha256": sha256(manifest_path),
        "records_sha256": records_digest.hexdigest(),
        "records": len(latencies),
        "errors": errors,
        "mean_latency_s": statistics.mean(latencies),
        "p95_latency_s": latencies[math.ceil(0.95 * len(latencies)) - 1],
        "api_cost_usd": sum(costs) if all(cost is not None for cost in costs) else None,
        "missing_api_cost_records": sum(cost is None for cost in costs),
        "refusal_summary": summarize_refusals(repetitions, labels),
        "repetitions": repetitions,
    }, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    public = ROOT / "eval/public/heldout"
    case_list = read_json(public / "cases.json") + read_json(public / "probes.json")
    cases = {case["case_id"]: case for case in case_list}
    if len(cases) != len(case_list):
        raise ValueError("Duplicate public case IDs.")
    labels = read_json(ROOT / "eval/gold/heldout/labels.json")
    probe_labels_path = ROOT / "eval/gold/heldout/probe_labels.json"
    labels += probe_labels_as_verdicts(read_json(probe_labels_path))
    if len(labels) != len(cases) or {label["case_id"] for label in labels} != set(
        cases
    ):
        raise ValueError("Held-out labels do not match public cases.")
    known_ids = set(read_json(ROOT / "data/deck_categories.json")["categories"])
    results = []
    reference = None
    for path in args.run:
        result, manifest = audit_run(path, cases, labels, known_ids)
        comparable = {
            key: manifest[key]
            for key in (
                "public_inputs_sha256",
                "prompts_sha256",
                "implementation_sha256",
            )
        }
        if reference is not None and comparable != reference:
            raise ValueError(
                f"Runs have different inputs, prompts, or implementation: {path}"
            )
        reference = comparable
        results.append(result)
    output = {
        "scope": "Condition C; 24 benchmark records and 3 probes per repetition. Errors are included in latency and fixed denominators.",
        "inputs": reference,
        "audit_sha256": {
            "script": sha256(Path(__file__)),
            "scoring": sha256(ROOT / "src/drc_explain/scoring.py"),
            "rules": sha256(ROOT / "data/rules.json"),
            "deck_categories": sha256(ROOT / "data/deck_categories.json"),
            "labels": sha256(ROOT / "eval/gold/heldout/labels.json"),
            "probe_labels": sha256(probe_labels_path),
        },
        "runs": results,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(output, file, indent=2)
        file.write("\n")
    for result in results:
        print(
            f"{result['model']}: {result['records']} records, "
            f"{result['errors']} errors, mean {result['mean_latency_s']:.3f}s, "
            f"p95 {result['p95_latency_s']:.3f}s, "
            f"cost {result['api_cost_usd']}, missing costs {result['missing_api_cost_records']}"
        )


if __name__ == "__main__":
    main()
