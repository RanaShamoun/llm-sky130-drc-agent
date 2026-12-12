"""Run a tiny, offline LoRA feasibility pilot on archived verified explanations."""

import argparse
import hashlib
import json
import random
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "eval/gold/local_agent_traces.zip"
ACCEPTANCE = ROOT / "eval/gold/local_agent_acceptance.json"
TRAIN = ("spacing_failure", "corner_enclosure_failure", "antenna_refusal")
TEST = ("spacing_pass",)
MODEL = "Qwen/Qwen2.5-0.5B"
MODEL_REVISION = "060db6499f32faf8b98477b0a26969ef7d8b9987"
SEED = 42


def load_examples():
    acceptance = json.loads(ACCEPTANCE.read_text())
    digest = hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()
    if digest != acceptance["trace_archive_sha256"]:
        raise ValueError("Archived traces do not match the acceptance summary hash.")
    accepted = {entry["scenario"]: entry for entry in acceptance["accepted_examples"]}
    examples = {}
    with zipfile.ZipFile(ARCHIVE) as archive:
        for scenario in TRAIN + TEST:
            summary = accepted[scenario]
            result = json.loads(archive.read(f"accepted/{scenario}/result.json"))
            if (
                not summary["verification"]["accepted"]
                or not result["verification"]["accepted"]
                or result["run_id"] != summary["run_id"]
                or result["verdict"] != summary["verdict"]
            ):
                raise ValueError(f"Acceptance evidence does not match: {scenario}")
            checks = [
                {
                    key: check[key]
                    for key in ("rule_id", "status", "limit_um", "measured_values_um")
                }
                for check in result["checks"]
            ]
            evidence = {
                "question": result["question"],
                "verdict": result["verdict"],
                "checks": checks,
            }
            prompt = (
                "Write a concise DRC explanation using only the supplied evidence. "
                "Do not invent measurements or claim tape-out approval.\n"
                f"Evidence: {json.dumps(evidence, sort_keys=True)}\nExplanation:\n"
            )
            examples[scenario] = {"prompt": prompt, "target": result["explanation"]}
    return examples, digest


def tokenize_example(tokenizer, example):
    prompt_ids = tokenizer.encode(example["prompt"], add_special_tokens=False)
    target_ids = tokenizer.encode(example["target"], add_special_tokens=False)
    input_ids = prompt_ids + target_ids + [tokenizer.eos_token_id]
    if len(input_ids) > 2048:
        raise ValueError("Example exceeds the pilot's 2048-token limit.")
    return input_ids, [-100] * len(prompt_ids) + target_ids + [tokenizer.eos_token_id]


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
        raise RuntimeError("The pilot requires an available CUDA GPU.")
    examples, archive_hash = load_examples()
    model_path = Path(
        snapshot_download(MODEL, revision=MODEL_REVISION, local_files_only=True)
    )
    tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=True)
    torch.manual_seed(SEED)
    torch.cuda.manual_seed_all(SEED)
    random.seed(SEED)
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
    encoded = {name: tokenize_example(tokenizer, item) for name, item in examples.items()}

    def loss_for(name):
        ids, labels = encoded[name]
        with torch.no_grad():
            return model(
                input_ids=torch.tensor([ids], device="cuda"),
                labels=torch.tensor([labels], device="cuda"),
            ).loss.item()

    def evaluate():
        model.eval()
        losses = {name: loss_for(name) for name in TRAIN + TEST}
        prompt = tokenizer.encode(examples[TEST[0]]["prompt"], return_tensors="pt").to("cuda")
        with torch.no_grad():
            generated = model.generate(
                input_ids=prompt,
                attention_mask=torch.ones_like(prompt),
                max_new_tokens=192,
                do_sample=False,
                pad_token_id=tokenizer.eos_token_id,
            )
        prediction = tokenizer.decode(
            generated[0, prompt.shape[1] :], skip_special_tokens=True
        ).strip()
        return {
            "target_token_cross_entropy": losses,
            "test_prediction": prediction,
            "test_target": examples[TEST[0]]["target"],
            "test_exact_match": prediction == examples[TEST[0]]["target"].strip(),
        }

    torch.cuda.reset_peak_memory_stats()
    start = time.monotonic()
    baseline = evaluate()
    optimizer = torch.optim.AdamW(
        (parameter for parameter in model.parameters() if parameter.requires_grad),
        lr=0.0002,
    )
    model.train()
    training_losses = []
    for epoch in range(20):
        order = list(TRAIN)
        random.shuffle(order)
        for name in order:
            ids, labels = encoded[name]
            optimizer.zero_grad(set_to_none=True)
            loss = model(
                input_ids=torch.tensor([ids], device="cuda"),
                labels=torch.tensor([labels], device="cuda"),
            ).loss
            loss.backward()
            optimizer.step()
            training_losses.append({"epoch": epoch + 1, "example": name, "loss": loss.item()})
    adapted = evaluate()
    model.save_pretrained(args.output / "adapter")
    report = {
        "scope": "Explanation-rendering feasibility pilot; not an agent or benchmark evaluation.",
        "model": MODEL,
        "model_revision": model_path.name,
        "archive_sha256": archive_hash,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "train": TRAIN,
        "test": TEST,
        "split_warning": "Test and training include a closely related spacing pair with the same question.",
        "seed": SEED,
        "epochs": 20,
        "steps": len(training_losses),
        "learning_rate": 0.0002,
        "lora": {"rank": 8, "alpha": 16, "dropout": 0.0, "targets": ["q_proj", "v_proj"]},
        "gpu": torch.cuda.get_device_name(0),
        "peak_cuda_allocated_bytes": torch.cuda.max_memory_allocated(),
        "python": sys.version.split()[0],
        "torch": torch.__version__,
        "transformers": transformers.__version__,
        "peft": peft.__version__,
        "elapsed_s": round(time.monotonic() - start, 3),
        "baseline": baseline,
        "adapted": adapted,
        "training_losses": training_losses,
    }
    (args.output / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("scope", "elapsed_s", "baseline", "adapted")}, indent=2))


if __name__ == "__main__":
    main()
