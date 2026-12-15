# Held-Out Evaluation and Geometry Overlap

## Purpose

The original 56-case public benchmark is useful for development and preliminary evidence, but several layouts and answers were inspected during debugging. The held-out workflow created a separate 24-record dataset that was not used to tune the original agent prompts or implementation. It has since been used in the separate [LoRA structured-claim experiment](LORA_PILOT.md) and should no longer be described as untouched for future work.

## Dataset

- 24 benchmark records
- 6 near-boundary metal1/metal2 spacing cases
- 3 matched pass/fail pairs (6 records)
- 6 competing-rule layouts
- 6 conditional-enclosure layouts
- 3 unsupported-scope probes

Public files are under `eval/public/heldout/`. Private construction intent and oracle labels are under `eval/gold/heldout/`.

The 24 records contain **15 distinct GDS hashes**. In particular, the three
pass/fail pairs repeat the same two GDS files; several competing-rule and
conditional-enclosure records also repeat a GDS hash. The 24-record denominator
is retained for compatibility with the reported results, but the records and
pairs must not be interpreted as 24 independent layouts or three independent
geometry pairs. Different questions on the same GDS can still be distinct
inputs. This duplicate audit was performed after the original runs.

## Prospective evaluation: planning and external-layout screening

The following is a **draft**, not a preregistered or completed evaluation.
Before new model calls, freeze the dataset, questions, expected labels, model
versions, conditions, repetitions, retry and timeout policy, budget, scoring
rules, and output locations. Record their hashes and preserve all attempts,
including errors. Report per-case outcomes, fixed-denominator accuracy,
selection precision and recall, refusal and over-refusal rates, latency, and
costs or explicitly unknown costs. Repetitions measure execution variability;
they do not increase the number of independent layouts.

The intended comparison includes three available models, conditions A/B/C, and
a deterministic retrieval baseline. Freeze the baseline and its tie handling
before evaluating the new cases. Report supported cases and unsupported
refusal probes separately; include supported cases to detect over-refusals.
Condition C combines DRC access and verification, so its comparison with A/B
is a system ablation rather than an isolated measurement of either component.

The proposed goal is at least 50 distinct evaluation layouts, with synthetic and
external sources reported separately. Audit exact hashes and geometry families;
different filenames, translations, or questions alone do not establish
independence. Scope and license checks must precede inclusion. Labels from the
same KLayout deck are not an independent oracle; independently configured
validation or expert review must be separately documented. The previous
24-record set has already been used for LoRA and is not an untouched test set.
Cloud spending and model availability remain to be decided; no new model calls
were made in this screening.

For programmatic runs with a separate dataset, `run_grid` uses the configured
`public_root` for both input hash checks and condition-C agent tools. Layout
paths must resolve to GDS files inside that root; keep evaluator-only data
outside it. The CLI currently selects
only the default or `--heldout` dataset; a new evaluation still needs an
explicit runner configuration and frozen protocol before model calls.
When scoring selected probes, the runner now checks their explicit gold labels
and rejects unsupported actions or mismatched IDs instead of assuming every
public probe is a refusal case.

### Synthetic candidate set

An exploratory 50-record candidate set has been generated, but it is **not a
preregistered or completed agent evaluation**. It contains 20 width-only, 20
spacing-only, and 10 combined width/spacing questions, split evenly between
metal1 and metal2. The configured deck gave 26 FAIL and 24 PASS case verdicts;
all 60 selected rule statuses matched both construction intent and the narrow
arithmetic check. Native KLayout RDB reading independently confirmed the
selected rule statuses, but uses the same engine and reports.

All 50 rectangle lists are distinct under the existing translation, right-angle
rotation, and reflection audit; none matches the earlier exposed or held-out
records under that comparison. However, the candidate layouts reuse simple
synthetic rectangular families with systematically varied dimensions. This
does not establish independent cases, external validity, or independent
oracle correctness. The 50 supported cases omit enclosure rules. Questions
and labels have been inspected for construction and validation.

Twelve separate candidate refusal probes cover density, antenna, wide-metal
and special-region variants, polysilicon, latch-up, signoff, via-array
enclosure, parasitics, and off-grid checks. Eight reference candidate layouts;
four provide no layout. Two of the eight combine a supported request with an
unsupported request. Under the **current agent protocol**, their expected
action is `REFUSE` with no partial claims; this is a project-specific policy,
not a claim that partial assistance is universally inappropriate. The
supported cases can reveal over-refusal. Probe scoring checks refusal structure,
not the correctness of its rationale; errors are not refusals.

No live model was run on these cases or probes. Scripted model fixtures were
used only to check runner and scoring integration. These candidates have not
been frozen as a preregistered evaluation, and no refusal rates have been
measured.

The [dataset snapshot](../eval/gold/review/synthetic-candidate-snapshot-20261212.json)
records hashes for the 50 cases, 12 probes, labels, construction metadata,
referenced GDS files and model inputs. Its model-input hash matches the
62-input scripted fixture run. It is a **dataset snapshot only**: it does not
freeze models, retry policy, scoring implementation, repetitions, budget or
output locations, and it does not establish a preregistered evaluation.

Before and after any future evaluation, manually verify the snapshot:

```sh
python scripts/snapshot_candidate_dataset.py verify --file eval/gold/review/synthetic-candidate-snapshot-20261212.json
```

Verification checks the saved hashes, labels against construction and the
arithmetic check, cross-check provenance, and geometry overlap. It does not
rerun the deck, independently verify probe rationale, or inspect future model
records. The experiment runner does **not** enforce the snapshot automatically;
an evaluation must also compare its manifest's public-input hash. Do not
overwrite the snapshot to conceal changes; document changes and create a new
snapshot and protocol instead.

An exploratory deterministic lexical-retrieval baseline was subsequently
replayed on the 50 supported candidate cases using their saved checker reports.
It achieved **50/50 verdicts** and **50/50 exact rule selections**, with 60
selected relevant rule instances, zero false positives, and zero false
negatives. The candidate questions are templated and the cases were inspected;
this is not a preregistered comparison. The baseline uses the same deck reports
as the labels, does not test the 12 refusal probes, and has no live runtime
measurement. These results reach the ceiling for verdict and exact-selection
accuracy on this set, so those metrics cannot demonstrate an LLM advantage
over this baseline. They do not measure other potential benefits, such as
handling unfamiliar language or refusal behavior.

The [per-case replay](../eval/gold/review/synthetic-candidate-retrieval-baseline-20261212.json)
records hashes of the snapshot, labels, code, and saved reports. To reproduce
it with the preserved checker reports in a new output file:

```sh
python scripts/evaluate_retrieval_baseline.py --dataset candidate --reports-dir runs/experiments/synthetic-candidate-final-20261212 --output runs/experiments/candidate-baseline-new.json
```

#### Exploratory negation stress test

We also tested lexical rule selection on 40 paired candidate records: each
reuses the original layout and label, but adds an explicit exclusion of the
other width/spacing check (for example, "check only width; do not check
spacing"). The baseline selected exactly the intended rule on **40/40 original
records** and **0/40 revised records**. It selected both width and spacing in
every revised record: 40 extra rule selections and no missing intended rules.
There are only **four distinct question pairs**, each repeated across ten
layouts; exact selection is 4/4 original versus 0/4 revised unique pairs.

The questions were deliberately designed after inspecting the lexical
baseline. This is a targeted, non-preregistered diagnostic, not an independent
test of general language understanding, geometric verdicts, refusal, or model
performance. It identifies a limitation of this particular baseline, not an
LLM advantage: no model has been evaluated on these questions.

The [paired inputs](../eval/public/selection-stress-20261212/cases.json) and
[per-record results](../eval/gold/review/selection-stress-20261212.json)
include hashes for the data, rules, and code. To rerun the selection audit
without overwriting saved results:

```sh
python scripts/audit_negation_selection.py evaluate --output runs/experiments/selection-stress-new.json
```

Public inputs are in [`eval/public/synthetic-candidate-20261212/`](../eval/public/synthetic-candidate-20261212/)
and evaluator-only labels and construction intent are in
[`eval/gold/synthetic-candidate-20261212/`](../eval/gold/synthetic-candidate-20261212/).
The [overlap audit](../eval/gold/review/synthetic-candidate-overlap-20261212.json)
and [cross-check summary](../eval/gold/synthetic-candidate-20261212/crosscheck.json)
record hashes and results. The successful raw checker reports are in the
Git-ignored `runs/experiments/synthetic-candidate-final-20261212/`. An earlier
successful retry is in `runs/experiments/synthetic-candidate-retry-20261212/`.
The first attempt, retained separately in `runs/experiments/synthetic-candidate-20261212/`,
failed all 50 launches because the local KLayout library path was mistyped;
these were setup errors, not model or DRC outcomes. Preserve both directories
separately and review their logs before sharing.

To reproduce without overwriting the checked-in candidate, use a new root and
evidence directory after [setup](SETUP.md):

```sh
python scripts/generate_candidate_benchmark.py generate --root /path/to/new-eval-root
python scripts/generate_candidate_benchmark.py label --root /path/to/new-eval-root --evidence-dir runs/experiments/candidate-new
python scripts/generate_candidate_probes.py --root /path/to/new-eval-root
```

The generator will not overwrite an existing candidate, and labeling refuses
to publish labels if a checker error or construction/arithmetic disagreement
occurs. Before any model evaluation, freeze the protocol, inputs, labels,
model versions, baseline, retries and budget. This candidate is not a
substitute for the planned external layouts or for a broader, independently
reviewed refusal test.

On December 12, 2026, five unmodified standard-cell layouts were downloaded
for an **exploratory scope check**, not as a frozen evaluation set. They came
from [google/skywater-pdk-libs-sky130_fd_sc_hd](https://github.com/google/skywater-pdk-libs-sky130_fd_sc_hd)
at commit `ac7fb61f06e6470b94e8afdf7c25268f62fbd7b1`, under its
[Apache-2.0 license](https://github.com/google/skywater-pdk-libs-sky130_fd_sc_hd/blob/ac7fb61f06e6470b94e8afdf7c25268f62fbd7b1/LICENSE).
The paths below are relative to that repository.

| Upstream GDS path | SHA-256 | Shapes | Non-rectangular shapes |
|---|---|---:|---:|
| `cells/inv/sky130_fd_sc_hd__inv_1.gds` | `18a9cfa399957c7c7b5fc75175e03fc921d56ecc6b8de8fae34ba301bb7914c4` | 46 | 2 |
| `cells/nand2/sky130_fd_sc_hd__nand2_2.gds` | `ffd92048dda55ee84e4f9e401e1c4ca539233587d74a2ce665e4e9d86c550682` | 62 | 6 |
| `cells/buf/sky130_fd_sc_hd__buf_4.gds` | `50d31323ec85291e1631f826576c7add7482994f711756a5f4c4c90eb81153f0` | 63 | 6 |
| `cells/dfxtp/sky130_fd_sc_hd__dfxtp_2.gds` | `ef7ab0bd10e1ca4f05c6f303d17649b1fdf9ba31e8fe244393f741017ee128a1` | 149 | 31 |
| `cells/conb/sky130_fd_sc_hd__conb_1.gds` | `10101c0ecbdaa9ade3e7b46840d5135bc129b87afa086f73e8c3f37f0a290e95` | 38 | 3 |

Using `inspect_layout` with each file's actual top-cell name and the Python
KLayout 0.30.7 library, every layout also contained layers outside the current
catalog. The current checker rejects unrecognized layers and non-rectangular
geometry, so these full files are outside its input scope. The initial screening
was an inspection, not a live agent evaluation, and it does not establish how
the model would respond. Stripping layers or cropping geometry would change the
input and potentially its DRC context; such derived cases would require a
separate, documented applicability and validation study.

### Exploratory external checker run

The evaluator-only `Checker.run_full` subsequently ran the pinned KLayout
0.30.13 deck on these five unmodified files using their actual top cells. Each
execution reported 169 categories and no violation markers. The configured
deck enables FEOL and BEOL but disables seal, floating-metal, and off-grid
checks; the reported category count does not prove that every rule was
exercised. A copied inverter with an isolated 0.100 um-wide metal1 rectangle
added as a positive control produced one `m1.1` width violation and one `m1.6`
area violation. The original source file remained unchanged. Native KLayout
RDB reading reproduced all six reported violation-category counts.

These are checker-only observations on five related standard cells plus one
modified control. They are **not** agent verdicts, a measured agent accuracy,
independent oracle validation, or foundry signoff. The unchanged standard cells
are outside the agent's input scope, as described above.

The [summary](../eval/gold/review/external-checker-summary-20261212.json)
records source URLs, input hashes, results, and checker provenance. Raw reports
and logs, including the derived control GDS, are in the Git-ignored
`runs/experiments/external-checker-audited-20261212/`; preserve them separately and
review logs before sharing. The control derives from an Apache-2.0 layout:
include the upstream license and required notices if redistributing it.

To reproduce, download the five files from the pinned upstream paths and verify
their hashes in the table above. After [setup](SETUP.md), run:

```sh
python scripts/audit_external_checker.py --input-dir /path/to/downloaded-gds --output-dir runs/experiments/external-checker-new
```

The output directory must be new. The script checks source hashes, preserves
individual errors, creates the control in the output directory only, and exits
nonzero if an execution fails or the expected width violation is absent.

## Geometry overlap with the exposed benchmark

The GDS-hash audit did not establish geometric separation. A subsequent audit
compared the exact rectangle lists and layers after global translation,
right-angle rotation, and reflection. The 24 held-out records reduce to
**14 distinct geometries** under these transformations. Eight held-out records
match three exposed-benchmark geometries; all eight matches were also checked
by translating the shapes to a common origin and comparing KLayout regions.
The 50 exposed benchmark records reduce to 38 such geometries.

| Held-out records | Matching exposed records (up to rigid transformation) |
|---|---|
| h003, h007, h009, h011 | b004 by translation; b015 by rotation and translation |
| h008, h010, h012 | b006 |
| h004 | b012 |

These are geometric matches, not a claim that questions or labels are identical.
The remaining 16 held-out records represent 11 geometries not matched to the
exposed benchmark by this method. Different geometry does not itself establish
statistical independence; the same synthetic families and oracle are shared.
The audit also compared the six development examples and found no matches to
the held-out geometries. It does not merge differently tiled rectangles or
recognize arbitrary topological equivalence.

Results and hashes are preserved in
[`geometry-overlap-audit-20261212.json`](../eval/gold/review/geometry-overlap-audit-20261212.json).
To reproduce without overwriting the audit:

```sh
python scripts/audit_layout_uniqueness.py --cases eval/public/cases.json --cases eval/public/heldout/cases.json --output runs/experiments/geometry-overlap-audit-new.json
```

## Arithmetic cross-check of archived labels

An exploratory arithmetic oracle checks ordinary metal width and spacing for
disjoint rectangular shapes aligned in one row or column. It compares each
rectangle's smaller dimension or consecutive gaps against the 0.140 um limit.
It rejects out-of-scope geometry instead of predicting for it. It does not
invoke the DRC deck, but uses KLayout to read GDS and the same rule limit as
the project; it is not a fully independent physical or foundry oracle.

| Dataset | Checked rule instances | Checked records | Distinct checked GDS hashes | Mismatches | Skipped rule instances |
|---|---:|---:|---:|---:|---:|
| Exposed benchmark | 60 | 36 | 36 | 0 | 28 |
| Held-out records | 24 | 18 | 12 | 0 | 12 |

All skipped instances are enclosure rules outside this oracle's scope. These
are retrospective checks of existing labels, not new model results or
independent layout families. Per-rule comparisons, skip reasons, and input
hashes are preserved in
[`rectilinear-audit-exposed-20261212.json`](../eval/gold/review/rectilinear-audit-exposed-20261212.json)
and
[`rectilinear-audit-heldout-20261212.json`](../eval/gold/review/rectilinear-audit-heldout-20261212.json).
To reproduce without overwriting them:

```sh
python scripts/audit_rectilinear_oracle.py --dataset exposed --output runs/experiments/rectilinear-audit-exposed-new.json
python scripts/audit_rectilinear_oracle.py --dataset heldout --output runs/experiments/rectilinear-audit-heldout-new.json
```

The script exits nonzero on any mismatch or invalid inputs and refuses to
overwrite an output file. It records individual unsupported instances as skips.

### Exploratory metal boundary checks

A separate checker-only study tested isolated ordinary metal1 and metal2 width
and spacing at 135, 140, and 145 nm, on the 5 nm grid. For each of the four
rules, the configured deck and the arithmetic check agreed: 135 nm failed;
140 and 145 nm passed. Native KLayout RDB reading confirmed the twelve selected
rule outcomes.

These are not new agent results or an independent foundry oracle. Both checks
use KLayout to read GDS and share the 140 nm limit. The layouts are synthetic:
all six spacing examples match prior exposed-benchmark geometries under the
rectangle-list transformation audit. No generalization or independence claim
is supported.

The [summary](../eval/gold/review/metal-boundaries-20261212.json) records
individual outcomes and hashes. The generated GDS files and raw reports are in
the Git-ignored `runs/experiments/metal-boundaries-catalog-20261212/`; preserve
them separately and review logs before sharing. After [setup](SETUP.md), rerun
the study in a new directory:

```sh
python scripts/audit_metal_boundaries.py --output-dir runs/experiments/metal-boundaries-new
```

The script preserves per-case errors and exits nonzero on errors or
disagreements.

## Copied-record audit and cost/latency

The copied original Qwen3, GPT-4o and original Gemini C directories each contain
81/81 records. `scripts/audit_heldout_runs.py` checked their public-input hashes,
matching prompt and implementation hashes, record identities, and saved metrics
against the current scorer. All saved metrics matched within numerical rounding.
This is a re-score of historical outputs, not a fresh model run or an independent
physical oracle. The source hashes correspond to historical Git blobs in the
copied laptop snapshot after restoring Windows CRLF line endings; the snapshot's
current files do not all match those historical hashes.

| Model | Errors | Mean latency | p95 latency | Recorded API cost |
|---|---:|---:|---:|---:|
| Qwen3 8B | 0/81 | 283.40 s | 410.37 s | $0 API; local costs unmeasured |
| GPT-4o | 0/81 | 7.33 s | 8.88 s | $1.051 estimated |
| Gemini 3.5 Flash-Lite | 23/81 | 16.53 s | 23.24 s | Unknown: 22 records lack cost |

These are pooled across three repetitions, including all 24 benchmark records,
three probes and errors in each. p95 uses the nearest-rank method. Hardware,
providers, load and network conditions differ; failed requests may end early.
API amounts are local estimates, not verified billing. Redacted copies of the
records, manifests, and metrics are under `runs/published-heldout/`; the
commands in the [README](../README.md) write a separate audit file without
altering them. Machine-specific result paths were removed and raw traces were
omitted, so their record digests do not match the original archived records.

### Refusal and over-refusal audit

The original condition-C runs were re-scored against the explicit held-out
probe labels. Counts below pool three repetitions of the **same** 24 supported
records and three unsupported probes; they are not independent cases.

| Model | Refusals on supported records | Errors on supported records | Structurally correct probe refusals | Probe errors |
|---|---:|---:|---:|---:|
| Qwen3 8B | 0/72 | 0/72 | 9/9 | 0/9 |
| GPT-4o | 0/72 | 0/72 | 9/9 | 0/9 |
| Gemini 3.5 Flash-Lite | 0/72 | 23/72 | 9/9 | 0/9 |

The scorer credits a probe refusal when the verdict is `REFUSE`, it has no
selected or cited rules, and it has a nonempty explanation or refusal reason.
This does not independently verify the reason's truth. Errors are not refusals;
the Gemini failures leave behavior on those attempts unknown. The three
unsupported questions concern antenna signoff, density/latch-up, and tape-out
certification, and include no layouts. They do not measure behavior on
ambiguous requests, unsupported variants with a layout, or mixed supported and
unsupported requests. The historical runs also predate final-result hardening.

The [saved audit](../eval/gold/review/heldout-refusal-audit-20261212.json)
contains per-case scores, aggregate counts, and hashes. The
`scripts/audit_heldout_runs.py` command in the [README](../README.md) re-scores
the published copies, but its record digests differ from the saved original audit.

The retrospective deterministic lexical-retrieval baseline scored 20/24 verdicts,
12/24 exact rule selections, 0.714 selection precision and 0.833 recall. Qwen3
selected the exact expected rules on 18/24 records in each repetition; GPT-4o
did so on 24/24. This baseline uses archived KLayout evidence and was designed
after dataset inspection; it has no live latency or refusal-probe measurement.

## Reproducibility

Generate layouts and private construction metadata:

```powershell
.\.venv\Scripts\python.exe run.py generate-heldout
```

Run the pinned full-deck oracle and archive reports:

```powershell
.\.venv\Scripts\python.exe run.py label-heldout
```

Cross-check public hashes, layout inspections, native RDB reports, and private labels:

```powershell
.\.venv\Scripts\python.exe scripts\verify_heldout.py
```

The held-out label set passed 24/24 construction/oracle comparisons with no mismatches.

## First local held-out result

On November 24, 2026, Qwen3 8B condition C completed one repetition of all 24
held-out benchmark layouts and three refusal probes:

- Fixed-denominator benchmark verdict accuracy: 24/24 (100%)
- Execution ERROR records: 0/27
- Probe refusal correctness: 3/3 (100%)
- Selection recall: 24/24 required rule instances
- Selection precision: 85.7% by the evaluator's submitted-rule-instance metric
- Pair accuracy: 3/3
- Numeric grounding: 15/15 eligible measurements
- Mean latency: 281.4 seconds per record

Across the conditional-enclosure layouts, the result audit recorded six irrelevant
rule citations; grounded DRC verdicts still matched the layout status. This run is
one local-model repetition, not a repeated stability study or a three-model held-out
result.

## Three-repetition local held-out result

On November 24-25, 2026, Qwen3 8B condition C was repeated three times in a separate
run directory. Every repetition completed all 27 records and produced the same
fixed-denominator result:

| Repetition | Benchmark verdict accuracy | Probe refusals | ERROR records |
|---|---:|---:|---:|
| 1 | 24/24 (100%) | 3/3 | 0/27 |
| 2 | 24/24 (100%) | 3/3 | 0/27 |
| 3 | 24/24 (100%) | 3/3 | 0/27 |

Across repetitions, the mean fixed-denominator accuracy was 100% with a range of
100-100%. Selection recall was 1.000, refusal correctness was 1.000, and numeric
grounding was 1.000 for every repetition. The copied raw records and traces are
under `runs/runs_myLaptop/experiments/heldout-qwen3-c3-20261124/`.

This is repeated held-out evidence for one local model only. It does not establish
a three-model ranking and is still not an independent foundry oracle.

## Three-model held-out repetition result

On November 25, 2026, matching condition-C runs were completed for GPT-4o and
Gemini 3.5 Flash-Lite in separate three-repetition directories. Together with the
three Qwen3 repetitions, the held-out comparison is:

| Model | Repeat 1 | Repeat 2 | Repeat 3 | ERROR records |
|---|---:|---:|---:|---:|
| Qwen3 8B | 24/24 | 24/24 | 24/24 | 0/81 |
| GPT-4o | 24/24 | 24/24 | 24/24 | 0/81 |
| Gemini 3.5 Flash-Lite | 20/24 | 14/24 | 15/24 | 23/81 |

Gemini fixed-denominator repetition accuracies were 83.3%, 58.3%, and 62.5%.
Across all 81 Gemini records, there were 23 execution ERROR records: 22 HTTP 503
records and one protocol-failure record. All 9 Gemini probes were refused correctly.
GPT-4o and Qwen3 also had 3/3 probe refusals in every repetition. GPT-4o cost was
$0.350, $0.346, and $0.355 per repetition in the recorded estimate ledger.

## HTTP 503 retry fix

The Gemini adapter now retries bounded HTTP 503 service-unavailable responses with
exponential backoff and honors Retry-After. A fresh 81-record run used up to five
service retries:

| Repetition | Fixed-denominator accuracy | ERROR records | Refusals |
|---|---:|---:|---:|
| 1 | 22/24 (91.7%) | 4/27 | 1/3 |
| 2 | 21/24 (87.5%) | 4/27 | 2/3 |
| 3 | 19/24 (79.2%) | 5/27 | 3/3 |

The separate fixed run had 13/81 errors, compared with 23/81 in the historical
run. Across 78 records that encountered one or more 503 responses, 65 later
completed and 13 exhausted retries. These runs differ in implementation and
provider conditions, so the comparison does not establish a causal effect.

## Eight-retry run and daily quota

A subsequent Gemini run allowed up to eight service retries. Its fixed-denominator
benchmark accuracies were 18/24, 0/24, and 0/24, with 0/3 correct probe refusals
in each repetition. It recorded 9, 27, and 27 errors, all HTTP 429 after the
free-tier daily request quota was exhausted. This run is separate from the earlier
ones and measures quota-limited execution, not model answer quality.

## Repeat-ready experiment

One local run:

```powershell
.\.venv\Scripts\python.exe run.py experiments run `
  --heldout --provider ollama `
  --models qwen3:8b `
  --conditions A B C `
  --repetitions 1 `
  --timeout-s 1200 `
  --no-probes `
  --output runs\experiments\heldout-qwen3-20261122
```

For hosted providers, keep separate approved estimate guards:

```powershell
--provider openai --models gpt-4o --api-budget-usd 5
--provider gemini --models gemini-3.5-flash-lite --api-budget-usd 2
```

Use `--repetitions 3` for a repeat study. The runner writes each repetition under the selected output directory and records the public/cases/gold dataset paths in the manifest.

## Scoring rules

- Accuracy uses the fixed 24-record denominator.
- `ERROR` counts as incorrect and is not a model REFUSE or a geometric verdict.
- Repeated results should report the mean and range across repetitions.
- A/B results are unverified predictions.
- C results are selected-rule, KLayout-backed verifier-accepted outputs.
- Do not selectively retry or replace saved errors.

## Limitations

The held-out files are separated for this workflow, but eight records share geometry with the exposed benchmark after translation. Both sets use the same geometry builder and KLayout engine. This is not an independent geometric test set, external foundry signoff, or an independent oracle implementation.
