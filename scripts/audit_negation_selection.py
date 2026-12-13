"""Explore lexical rule selection on paired questions with explicit exclusions."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from drc_explain.common import read_json, sha256  # noqa: E402
from scripts.evaluate_retrieval_baseline import select_rules  # noqa: E402
from scripts.generate_candidate_benchmark import NAME  # noqa: E402
from scripts.snapshot_candidate_dataset import verify  # noqa: E402


STRESS_NAME = "selection-stress-20261212"
SNAPSHOT = "synthetic-candidate-snapshot-20261212.json"


def paired_cases(eval_root):
    eval_root = Path(eval_root)
    verify(eval_root, eval_root / "gold/review" / SNAPSHOT)
    cases = read_json(eval_root / "public" / NAME / "cases.json")
    labels = {
        row["case_id"]: row
        for row in read_json(eval_root / "gold" / NAME / "labels.json")
    }
    original = []
    revised = []
    for case in cases:
        rules = labels[case["case_id"]]["relevant_rule_ids"]
        if len(rules) != 1:
            continue
        rule = rules[0]
        if rule not in {"m1.1", "m1.2", "m2.1", "m2.2"}:
            raise ValueError(f"Unexpected rule in candidate: {rule}")
        subject, excluded = ("width", "spacing") if rule.endswith(".1") else ("spacing", "width")
        layer = rule[1]
        question = (
            f"Check only the ordinary metal{layer} {subject} in TOP; "
            f"do not check {excluded}."
        )
        original.append(case)
        revised.append({**case, "question": question})
    if len(revised) != 40:
        raise ValueError("Expected 40 single-rule candidate cases.")
    return original, revised, labels


def write_new(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as output:
        json.dump(value, output, indent=2, sort_keys=True)
        output.write("\n")


def generate(eval_root):
    _, revised, _ = paired_cases(eval_root)
    destination = Path(eval_root) / "public" / STRESS_NAME / "cases.json"
    write_new(destination, revised)
    return len(revised)


def evaluate(eval_root):
    eval_root = Path(eval_root)
    original, expected_revised, labels = paired_cases(eval_root)
    stress_path = eval_root / "public" / STRESS_NAME / "cases.json"
    revised = read_json(stress_path)
    if revised != expected_revised:
        raise ValueError("Stress questions differ from the defined paired inputs.")
    records = []
    question_pairs = {}
    for before, after in zip(original, revised):
        case_id = before["case_id"]
        expected = set(labels[case_id]["relevant_rule_ids"])
        original_selected = {rule["rule_id"] for rule in select_rules(before["question"])}
        revised_selected = {rule["rule_id"] for rule in select_rules(after["question"])}
        pair = (before["question"], after["question"])
        outcome = (tuple(sorted(expected)), tuple(sorted(original_selected)), tuple(sorted(revised_selected)))
        if pair in question_pairs and question_pairs[pair] != outcome:
            raise ValueError("A repeated question pair has inconsistent expectations or selections.")
        question_pairs[pair] = outcome
        records.append({
            "case_id": case_id,
            "expected_rule_ids": sorted(expected),
            "original_selected": sorted(original_selected),
            "revised_selected": sorted(revised_selected),
            "original_exact": original_selected == expected,
            "revised_exact": revised_selected == expected,
            "revised_false_positive": len(revised_selected - expected),
            "revised_false_negative": len(expected - revised_selected),
        })
    return {
        "scope": (
            "Exploratory paired lexical selection only, not a model evaluation, "
            "new independent layouts, geometric verdicts, or a preregistered test. "
            "Questions were designed after inspecting the existing baseline."
        ),
        "case_count": len(records),
        "original_exact": sum(row["original_exact"] for row in records),
        "revised_exact": sum(row["revised_exact"] for row in records),
        "unique_question_pairs": len(question_pairs),
        "unique_pairs_original_exact": sum(expected == original for expected, original, _ in question_pairs.values()),
        "unique_pairs_revised_exact": sum(expected == revised for expected, _, revised in question_pairs.values()),
        "revised_false_positives": sum(row["revised_false_positive"] for row in records),
        "revised_false_negatives": sum(row["revised_false_negative"] for row in records),
        "input_sha256": {
            "snapshot": sha256(eval_root / "gold/review" / SNAPSHOT),
            "original_cases": sha256(eval_root / "public" / NAME / "cases.json"),
            "revised_cases": sha256(stress_path),
            "labels": sha256(eval_root / "gold" / NAME / "labels.json"),
            "script": sha256(Path(__file__)),
            "baseline": sha256(ROOT / "scripts/evaluate_retrieval_baseline.py"),
            "retrieval": sha256(ROOT / "src/drc_explain/tools.py"),
            "rules": sha256(ROOT / "data/rules.json"),
        },
        "records": records,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("generate", "evaluate"))
    parser.add_argument("--eval-root", type=Path, default=ROOT / "eval")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.action == "generate":
        if args.output is not None:
            parser.error("--output is only valid for evaluation.")
        print(f"Generated {generate(args.eval_root)} paired stress questions.")
    else:
        if args.output is None:
            parser.error("--output is required for evaluation.")
        result = evaluate(args.eval_root)
        write_new(args.output, result)
        print(
            f"Exact selection: {result['original_exact']}/{result['case_count']} original, "
            f"{result['revised_exact']}/{result['case_count']} revised."
        )


if __name__ == "__main__":
    main()
