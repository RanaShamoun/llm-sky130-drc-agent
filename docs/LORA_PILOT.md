# LoRA explanation-rendering feasibility pilot

## Scope and data

This is a small GPU feasibility experiment, not a DRC-agent evaluation. It trains
an adapter to render an explanation from a question, a supplied verdict and
structured check results. It does not choose rules, call tools, verify generated
prose, or run the held-out benchmark. The existing agent continues to use
deterministic rendering; the adapter is not integrated into it.

After this pilot, the agent's final-result boundary was strengthened: it no longer
displays model-written refusal reasons or rule-selection justifications as facts.
It substitutes deterministic notices; original model output remains in the audit
trace and is unverified. This change does not make the pilot adapter safe or improve
the measured pilot results.

The source is the four accepted archived examples in
[`local_agent_traces.zip`](../eval/gold/local_agent_traces.zip). Their geometric
claims were checked against tool evidence; the refusal was structurally accepted,
but the verifier does not establish whether a refusal is appropriate. The pilot
checks the archive hash and acceptance records before use. The targets are the
project's deterministic explanations, not independently reviewed free-form prose.

Training uses `spacing_failure` (b004), `corner_enclosure_failure` (b039), and
`antenna_refusal`. The single test example is `spacing_pass` (b005). The spacing
examples have the same question and are closely related; this is **not** an
independent layout-family split. All examples were exposed during development.
No held-out benchmark examples or labels are used.

## Setup

- Base model: `Qwen/Qwen2.5-0.5B` at revision
  `060db6499f32faf8b98477b0a26969ef7d8b9987`, not the project's Qwen3 8B model.
- One RTX 5080, bfloat16; peak CUDA allocation was about 1.74 GiB.
- LoRA rank 8, alpha 16, dropout 0; `q_proj` and `v_proj` only.
- Three examples, 20 epochs, 60 optimizer steps, learning rate 0.0002, seed 42.
- Greedy generation, maximum 192 new tokens, identical prompt for base and adapter.
- Python 3.10.12, PyTorch 2.11.0+cu128, Transformers 4.44.0, PEFT 0.4.0.
  The repository itself specifies Python 3.11 or newer; this standalone pilot
  was run with the machine's existing Python installation.
- The recorded 3.65 seconds covers baseline evaluation, training, adapted
  evaluation and saving, but not model loading. It is not end-to-end agent latency.

## Results

| Metric on the single test example | Base | Adapted |
|---|---:|---:|
| Target-token cross entropy, teacher-forced | 2.446 | 0.138 |
| Exact match to deterministic explanation | No | No |

Lower teacher-forced loss did **not** establish better generated explanations.
The base output identified PASS and both rule IDs, but did not reproduce the
reference explanation. The adapted output incorrectly asserted that no illegal
tape-out patterns were found and called itself an "approved tape-out summary".
Those claims are unsupported and contradict the required selected-rule-only
scope. This is a material safety failure, not a verified explanation.

The first diagnostic run omitted an explicit attention mask; the separate masked
and pinned runs produced the same outputs. The NVIDIA management library reported
a driver/library mismatch, although CUDA computation and training succeeded.

## Reproduction and follow-up

The scripts require CUDA-capable PyTorch, Transformers, PEFT and the pinned model
snapshot in the local Hugging Face cache. Install PyTorch using the
[official instructions](https://pytorch.org/get-started/locally/) for your CUDA
environment; the recorded versions are listed above. For example, after
installing the compatible PyTorch build, install the recorded model libraries:

```sh
python -m pip install 'transformers==4.44.0' 'peft==0.4.0'
```

Download the exact public base-model revision once (this requires network access
and disk space):

```sh
python -c "from huggingface_hub import snapshot_download; snapshot_download('Qwen/Qwen2.5-0.5B', revision='060db6499f32faf8b98477b0a26969ef7d8b9987')"
```

After that, the scripts load the snapshot locally and do not call a hosted
model. Different hardware or library versions may change reproducibility.
With the prerequisites:

```sh
python scripts/lora_explanation_pilot.py \
  --output runs/experiments/lora-explanation-pilot-new
python -m unittest discover -s tests -p test_lora_pilot.py -v
```

The output directory must be new. It contains the adapter, predictions, reference,
per-example losses, model revision, archive and script hashes, and run metadata.
The recorded pinned run is under `runs/experiments/lora-explanation-pilot-pinned-20261212/`;
the earlier diagnostic runs remain separate. Their `results.json` files are tracked
in Git, but the adapters are ignored. Archive the adapters separately if they must
accompany a submission.

Before making a performance claim, collect a substantially larger reviewed
training set, separate layout families and questions, and evaluate the base and
adapted models on fresh data with the same agent, tools and verifier. Score
grounding, unsupported claims, refusal and over-refusal, selection, execution
errors and latency, not loss alone. Generated prose must not replace the current
deterministic renderer without an effective verification mechanism.

## Follow-up: structured claims from archived evidence

A separate experiment changed the task rather than trying to make free-form
prose safe. It trained the same 0.5B base model on the 50 previously exposed
benchmark cases and evaluated 24 held-out records. Each input supplies the
evaluator-selected relevant rules **and their archived DRC statuses, limits,
and measurements**. The model's job is only to convert those facts into the
agent's structured answer format; it does not select rules, calculate geometry,
call tools, or decide whether to refuse.

For each example the script checks the GDS hash and cross-checks the archived
KLayout report against the label. Every training target is accepted by the
existing verifier. During evaluation, invalid JSON and verifier rejections are
counted as incorrect. Accepted explanations are rendered by the verifier, not
by the model. Raw model outputs remain untrusted. The original 50-case
benchmark is now training data for this adapter and cannot also be its test set.

| Held-out records | Base model | LoRA adapter |
|---|---:|---:|
| Correct verifier-accepted structured answers | 0/24 | 24/24 |
| Rejected or invalid answers | 24/24 | 0/24 |

These are **record-level conversion results**, not DRC-agent verdict accuracy.
The base model returned structured input rather than a valid final answer for
all 24 records. The test records have 15 unique GDS hashes; all 15 hashes are
represented by correct adapted answers. Their hashes do not overlap training,
but eight held-out records match three training-set benchmark geometries after
translation. The model was supplied rule facts rather than layout coordinates;
this is not evidence that it memorized geometry. Both sets also share geometry
families and an oracle. The held-out records have
now been inspected for this experiment and should not be called untouched in
future work. No refusal probes or adversarial model evaluation were run.

The run used rank 8, alpha 16, 10 epochs, 500 steps, seed 42, learning rate
0.0002, and greedy decoding with at most 512 new tokens. The final run took 57.7 seconds
for both evaluations, training, and saving, excluding model loading; peak CUDA
allocation was about 2.45 GiB. The saved adapter reproduced a recorded
accepted answer when reloaded. A separate earlier run with the same settings
produced identical raw predictions; these are not independent test datasets.
These measurements do not establish end-to-end
latency, safety, generalization, or improvement over the deployed Qwen3 agent.

With the same local CUDA and model prerequisites described above:

```sh
python scripts/lora_structured_evaluation.py \
  --output runs/experiments/lora-structured-new
```

The final run, including raw predictions, rejections, per-step losses, input
hashes and adapter, is under
`runs/experiments/lora-structured-pinned-20261212/`; the earlier run remains in
`runs/experiments/lora-structured-20261212/`. Their `results.json` files are tracked
in Git, but the adapters are ignored and must be archived separately if needed.
Keep them separate from the original pilot and the historical three-model agent
results.
