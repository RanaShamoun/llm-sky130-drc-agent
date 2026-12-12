"""Evaluate LoRA on evidence-to-structured-claim conversion, not agent planning."""

import argparse
import hashlib
import io
import json
import random
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lora_explanation_pilot import MODEL, MODEL_REVISION, SEED, tokenize_example

from drc_explain.reports import parse_report
from drc_explain.verification import VerificationError, verify_answer

INSTRUCTIONS = (
    "Convert the supplied DRC checks to one JSON object. No prose. "
    "Use verdict PASS if all checks pass, otherwise FAIL. "
    "For every check include a selection with rule_id and justification 'Requested check.' "
    "and a claim with rule_id, status, limit_um, measured_values_um and "
    "evidence_call_id 'drc'. Include refusal_reason null. "
    "Use only these four top-level keys: verdict, selections, claims, refusal_reason.\n"
)


def read_json(path):
    return json.loads(path.read_text())


def load_records(heldout):
    public = ROOT / "eval/public"
    gold = ROOT / "eval/gold"
    if heldout:
        cases = read_json(public / "heldout/cases.json")
        labels = read_json(gold / "heldout/labels.json")
        archive_path = gold / "heldout/oracle_reports.zip"
    else:
        cases = [
            c for c in read_json(public / "cases.json") if c["split"] == "benchmark"
        ]
        labels = [
            c for c in read_json(gold / "labels.json") if c["split"] == "benchmark"
        ]
        archive_path = gold / "oracle_reports.zip"
    expected_count = 24 if heldout else 50
    by_id = {case["case_id"]: case for case in cases}
    if (
        len(cases) != expected_count
        or len(by_id) != expected_count
        or len(labels) != expected_count
    ):
        raise ValueError("Unexpected or duplicate dataset records.")
    catalog = {r["rule_id"]: r for r in read_json(ROOT / "data/rules.json")["rules"]}
    records = []
    with zipfile.ZipFile(archive_path) as archive:
        for label in labels:
            case = by_id[label["case_id"]]
            layout_hash = hashlib.sha256(
                (public / case["gds_path"]).read_bytes()
            ).hexdigest()
            archived = json.loads(archive.read(f"{label['case_id']}/result.json"))
            parsed = parse_report(
                io.BytesIO(archive.read(f"{label['case_id']}/report.lyrdb"))
            )
            rules = label["relevant_rule_ids"]
            violations = [v for v in parsed["violations"] if v["rule_id"] in rules]
            if (
                layout_hash != case["gds_sha256"]
                or layout_hash != label["gds_sha256"]
                or layout_hash != archived["gds_sha256"]
                or parsed["violations"] != archived["violations"]
                or violations != label["violations"]
                or set(rules) != set(label["rule_status"])
                or not rules
                or len(set(rules)) != len(rules)
            ):
                raise ValueError(f"Archived evidence mismatch: {label['case_id']}")
            checks = []
            for rule in rules:
                rule_violations = [v for v in violations if v["rule_id"] == rule]
                status = "FAIL" if rule_violations else "PASS"
                if (
                    rule not in parsed["categories"]
                    or status != label["rule_status"][rule]
                ):
                    raise ValueError(
                        f"Rule evidence mismatch: {label['case_id']}, {rule}"
                    )
                checks.append(
                    {
                        "rule_id": rule,
                        "status": status,
                        "limit_um": catalog[rule]["limit_um"],
                        "violations": rule_violations,
                    }
                )
            evidence = {
                "retrieval": {
                    "tool": "retrieve_rules",
                    "response": {
                        "ok": True,
                        "result": {"rules": [catalog[r] for r in rules]},
                    },
                },
                "drc": {
                    "tool": "run_drc",
                    "response": {
                        "ok": True,
                        "result": {"gds_sha256": layout_hash, "checks": checks},
                    },
                },
            }
            compact_checks = [
                {
                    "rule_id": check["rule_id"],
                    "status": check["status"],
                    "limit_um": check["limit_um"],
                    "measured_values_um": sorted(
                        {
                            marker["measured_um"]
                            for violation in check["violations"]
                            for marker in violation["markers"]
                            if marker.get("measured_um") is not None
                        }
                    ),
                }
                for check in checks
            ]
            answer = {
                "verdict": label["verdict"],
                "selections": [
                    {"rule_id": check["rule_id"], "justification": "Requested check."}
                    for check in compact_checks
                ],
                "claims": [
                    dict(check, evidence_call_id="drc") for check in compact_checks
                ],
                "refusal_reason": None,
            }
            verify_answer(answer, evidence, layout_hash)
            prompt = (
                INSTRUCTIONS
                + json.dumps(
                    {"question": case["question"], "checks": compact_checks},
                    separators=(",", ":"),
                )
                + "\nJSON:\n"
            )
            records.append(
                {
                    "case_id": case["case_id"],
                    "gds_sha256": layout_hash,
                    "prompt": prompt,
                    "target": json.dumps(answer, separators=(",", ":")),
                    "evidence": evidence,
                    "verdict": label["verdict"],
                }
            )
    if set(by_id) != {record["case_id"] for record in records}:
        raise ValueError("Cases and labels do not have matching IDs.")
    return records


def evaluate_prediction(record, prediction):
    try:
        answer = json.loads(
            prediction,
            parse_constant=lambda value: (_ for _ in ()).throw(
                ValueError(f"Invalid number: {value}")
            ),
        )
    except (json.JSONDecodeError, ValueError) as exc:
        return {"outcome": "invalid_json", "error": str(exc), "correct": False}
    try:
        result = verify_answer(answer, record["evidence"], record["gds_sha256"])
    except VerificationError as exc:
        return {"outcome": "rejected", "error": str(exc), "correct": False}
    return {
        "outcome": "accepted",
        "verdict": result["verdict"],
        "correct": result["verdict"] == record["verdict"],
        "explanation": result["explanation"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New run directory")
    args = parser.parse_args()

    import peft
    import torch
    import transformers
    from huggingface_hub import snapshot_download
    from peft import LoraConfig, TaskType, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required.")
    train = load_records(False)
    test = load_records(True)
    if {r["gds_sha256"] for r in train} & {r["gds_sha256"] for r in test}:
        raise ValueError("Training and test layouts share a file hash.")
    model_path = Path(
        snapshot_download(MODEL, revision=MODEL_REVISION, local_files_only=True)
    )
    tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=True)
    torch.manual_seed(SEED)
    torch.cuda.manual_seed_all(SEED)
    rng = random.Random(SEED)
    model = AutoModelForCausalLM.from_pretrained(
        model_path, local_files_only=True, torch_dtype=torch.bfloat16
    ).to("cuda")
    model = get_peft_model(
        model,
        LoraConfig(
            r=8,
            lora_alpha=16,
            lora_dropout=0.0,
            target_modules=["q_proj", "v_proj"],
            bias="none",
            task_type=TaskType.CAUSAL_LM,
        ),
    )
    args.output.mkdir(parents=True, exist_ok=False)
    encoded = {r["case_id"]: tokenize_example(tokenizer, r) for r in train}

    def evaluate():
        model.eval()
        predictions = []
        for record in test:
            prompt = tokenizer.encode(record["prompt"], return_tensors="pt").to("cuda")
            with torch.no_grad():
                generated = model.generate(
                    input_ids=prompt,
                    attention_mask=torch.ones_like(prompt),
                    max_new_tokens=512,
                    do_sample=False,
                    pad_token_id=tokenizer.eos_token_id,
                )
            prediction = tokenizer.decode(
                generated[0, prompt.shape[1] :], skip_special_tokens=True
            ).strip()
            result = evaluate_prediction(record, prediction)
            predictions.append(
                {
                    "case_id": record["case_id"],
                    "gds_sha256": record["gds_sha256"],
                    "prediction": prediction,
                    **result,
                }
            )
        return predictions

    torch.cuda.reset_peak_memory_stats()
    start = time.monotonic()
    baseline = evaluate()
    optimizer = torch.optim.AdamW(
        (parameter for parameter in model.parameters() if parameter.requires_grad),
        lr=0.0002,
    )
    model.train()
    losses = []
    for epoch in range(10):
        order = list(train)
        rng.shuffle(order)
        for record in order:
            ids, labels = encoded[record["case_id"]]
            optimizer.zero_grad(set_to_none=True)
            loss = model(
                input_ids=torch.tensor([ids], device="cuda"),
                labels=torch.tensor([labels], device="cuda"),
            ).loss
            loss.backward()
            optimizer.step()
            losses.append(
                {"epoch": epoch + 1, "case_id": record["case_id"], "loss": loss.item()}
            )
    adapted = evaluate()
    model.save_pretrained(args.output / "adapter")
    input_paths = [
        Path(__file__),
        ROOT / "scripts/lora_explanation_pilot.py",
        ROOT / "src/drc_explain/verification.py",
        ROOT / "src/drc_explain/reports.py",
        ROOT / "data/rules.json",
        ROOT / "eval/public/cases.json",
        ROOT / "eval/public/heldout/cases.json",
        ROOT / "eval/gold/labels.json",
        ROOT / "eval/gold/oracle_reports.zip",
        ROOT / "eval/gold/heldout/labels.json",
        ROOT / "eval/gold/heldout/oracle_reports.zip",
    ]
    report = {
        "scope": "Evaluator-provided relevant checks to verified claims; not an agent or rule-selection evaluation.",
        "model": MODEL,
        "model_revision": model_path.name,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "input_sha256": {
            str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in input_paths
        },
        "train_cases": [r["case_id"] for r in train],
        "test_cases": [r["case_id"] for r in test],
        "unique_test_layouts": len({r["gds_sha256"] for r in test}),
        "seed": SEED,
        "epochs": 10,
        "steps": len(losses),
        "learning_rate": 0.0002,
        "lora": {
            "rank": 8,
            "alpha": 16,
            "dropout": 0.0,
            "targets": ["q_proj", "v_proj"],
        },
        "gpu": torch.cuda.get_device_name(0),
        "peak_cuda_allocated_bytes": torch.cuda.max_memory_allocated(),
        "python": sys.version.split()[0],
        "torch": torch.__version__,
        "transformers": transformers.__version__,
        "peft": peft.__version__,
        "elapsed_s": round(time.monotonic() - start, 3),
        "baseline": baseline,
        "adapted": adapted,
        "training_losses": losses,
    }
    (args.output / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    for name in ("baseline", "adapted"):
        rows = report[name]
        print(
            f"{name}: {sum(r['correct'] for r in rows)}/{len(rows)} correct; "
            f"{sum(r['outcome'] == 'accepted' for r in rows)} accepted"
        )


if __name__ == "__main__":
    main()
