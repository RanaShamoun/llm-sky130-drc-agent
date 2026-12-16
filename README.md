# DRC Explain

**Team:** Giovanni Cascone and Rana Shamoun
**Course:** CMPE 258 Deep Learning

DRC Explain is a bounded LLM agent for explaining SKY130 layout checks. It retrieves supported design rules, requests geometry checks from KLayout, and submits only structured claims that are verified against tool evidence.

This repository is prepared for instructor review. It contains the implementation, benchmark, automated tests, evidence audit, experiment manifests, course-report draft, demo guide, and progress report.

## Repository status

- Core local Qwen3 8B workflow is implemented and usable without an API key.
- Optional Gemini 3.5 Flash-Lite and OpenAI GPT-4o provider adapters are implemented.
- A/B/C experiment runner supports resumable grids and evaluator-only scoring.
- On November 25, 2026, 117 automated tests passed and 1 platform-specific test was skipped.
- On December 14, 2026, 183 tests passed in a clean LF checkout; 1 symlink test
  was skipped because Windows did not grant the required privilege.
- Complete 168-record frozen grids for Qwen3 8B, GPT-4o, and Gemini 3.5 Flash-Lite are tracked on `main`, merged from `recovered-experiments`. All 504 records were re-scored and matched their saved metrics; public-input, prompt, and implementation hashes match across models.
- The copied three-model held-out C runs each contain 81/81 records; their saved metrics were independently recomputed from the records. The copied project includes an environment file: do not stage or share the snapshot without reviewing it for credentials.
- Three earlier Qwen3, GPT-4o and Llama 3.1 grids each contain all 168 records and were re-scored. Their Qwen prompt and implementation differ from GPT-4o/Llama, so they are not a controlled three-model ranking.

The frozen-grid outcomes are summarized below. Accuracy uses the fixed 50-layout benchmark denominator; probe results and `ERROR` records are reported separately.

| Model | A verdict accuracy | B verdict accuracy | C verdict accuracy | ERROR records |
|---|---:|---:|---:|---:|
| Qwen3 8B | 23/50 (46%) | 29/50 (58%) | 50/50 (100%) | 5 |
| GPT-4o | 29/50 (58%) | 27/50 (54%) | 50/50 (100%) | 0 |
| Gemini 3.5 Flash-Lite | 41/50 (82%) | 43/50 (86%) | 46/50 (92%) | 9 |

The comparison has one repetition and uses a small, previously exposed benchmark. It is not a foundry-signoff study or a substitute for independent held-out layouts. Gemini's 9 errors included HTTP 503, turn-budget, and protocol failures; its 429 retry count was zero. GPT-4o and Gemini API cost values are estimates or held usage ledgers, not proof of final provider billing.

See the [final report](docs/FINAL_REPORT_8PAGE.pdf), [video demo](https://drive.google.com/file/d/1ULVp_JtFKM6GGJP7ebuA5hinCY0-cNK-/view?usp=drive_link), [Experiment Results](docs/EXPERIMENT_RESULTS.md), and [Demo Guide](docs/DEMO_GUIDE.md). The older `docs/FINAL_REPORT.pdf` and course-report draft are historical and predate the geometry-overlap audit.

To rebuild the final report with a LaTeX distribution that includes IEEEtran,
TikZ, `latexmk`, and `pdflatex`, run from the `docs` directory:

```powershell
latexmk -pdf -interaction=nonstopmode FINAL_REPORT_8PAGE.tex
```

The `docs/Makefile` also builds this report by default. Check that the generated
PDF remains within the eight-page limit and that the video link is accessible.

## Deterministic baseline and held-out trade-offs

A retrospective baseline selects all rules tied for the highest score from the
existing lexical retriever and replays those rules against archived full-deck
reports. It obtained 46/50 verdicts and 30/50 exact selections on the exposed
benchmark, and 20/24 verdicts and 12/24 exact selections on the held-out
records. It was designed after inspecting the datasets, uses the same KLayout
oracle, and does not evaluate refusal probes or live runtime. It is not a
deployed replacement for the agent.

On the later 50 synthetic candidate cases, the same retrieval-and-report replay
obtained 50/50 correct verdicts and exact selections. The questions are
templated and the candidates were inspected, so this is an exploratory ceiling
for those metrics, not evidence that an LLM adds value on this set. No candidate
probe or live-model results are included. See [Held-Out Evaluation](docs/HELDOUT_EVALUATION.md).

On the three copied condition-C held-out runs, each covering three repetitions
of 24 records and three probes, Qwen3, GPT-4o and Gemini had respectively
0/81, 0/81 and 23/81 errors. Mean latencies were 283.40, 7.33 and 16.53 seconds;
these include probes and errors. GPT-4o's total application-estimated API cost
was $1.051; Gemini's total is unknown because 22 records have unknown costs.
Qwen incurred no API charge, but local hardware and electricity are unmeasured.
The systems and provider conditions differ; these are observations, not a
controlled hardware comparison. Details and p95 values are in
[Held-Out Evaluation](docs/HELDOUT_EVALUATION.md).

After completing [Setup](docs/SETUP.md), reproduce the baseline without overwriting prior results:

```sh
python scripts/evaluate_retrieval_baseline.py --dataset exposed --output runs/experiments/retrieval-baseline-exposed-new.json
python scripts/evaluate_retrieval_baseline.py --dataset heldout --output runs/experiments/retrieval-baseline-heldout-new.json
```

The five historical held-out runs reported in the paper are available under
`runs/published-heldout/`. Each contains its manifest, saved metrics, and 81
case records. The copies replace machine-specific `result_path` values with
`[redacted local path]` and omit raw tool traces and budget ledgers; original
run files remain unchanged. Consequently, record hashes for these copies differ
from the original archives. The saved metrics can be re-scored as follows:

```sh
python scripts/audit_heldout_runs.py \
  --run runs/published-heldout/heldout-qwen3-c3-20261124 \
  --run runs/published-heldout/heldout-gpt4o-c3-20261125 \
  --run runs/published-heldout/heldout-gemini35-c3-20261125 \
  --output runs/experiments/heldout-audit-new.json

python scripts/audit_heldout_runs.py \
  --run runs/published-heldout/heldout-gemini35-c3-503fixed-20261125 \
  --output runs/experiments/heldout-audit-5-retries-new.json

python scripts/audit_heldout_runs.py \
  --run runs/published-heldout/heldout-gemini35-c3-503retry8-20261125 \
  --output runs/experiments/heldout-audit-8-retries-new.json
```

The retry-policy runs have different implementations and are audited separately.
The scripts reject an existing output file; `runs/` is Git-ignored, so preserve
new outputs separately.

## LoRA feasibility pilot

A small GPU pilot produced an unsupported tape-out claim and is not integrated
into the agent. A separate LoRA follow-up improved conversion of
evaluator-provided DRC evidence into verified structured claims; it did not test
rule selection or the full agent. The agent rejects prose-only answers and
replaces unverified model refusal reasons and selection justifications in final
results with deterministic notices. See [LoRA Pilot](docs/LORA_PILOT.md) for
both experiments, limitations, and reproduction commands.

## Held-out workflow

A separate held-out set has 24 records (15 distinct GDS hashes and 14 distinct geometries after translation, rotation, and reflection) and zero construction/oracle mismatches. Eight records match three exposed-benchmark geometries after translation, so this is not a geometrically independent test set. Files are kept outside the original 56-case public and gold benchmark:

- Public layouts and questions: `eval/public/heldout/`
- Private labels and oracle archive: `eval/gold/heldout/`
- Dataset documentation: [Held-Out Evaluation](docs/HELDOUT_EVALUATION.md)

Generate and label the held-out set:

```powershell
.\.venv\Scripts\python.exe run.py generate-heldout
.\.venv\Scripts\python.exe run.py label-heldout
.\.venv\Scripts\python.exe scripts\verify_heldout.py
```

Run the held-out grid on one repetition:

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

For stronger evidence, add `--repetitions 3` and run each model in a separate, newly named output directory. Keep all original `ERROR` records, because they are part of end-to-end reliability. `--heldout` also changes the experiment's public/cases/gold manifest paths, and the held-out labels are private to the evaluator.

## Benchmark scope and external suites

The benchmark is not derived from a standard open-source SKY130/OpenROAD DRC suite. It is a project-constructed collection of synthetic rectangular layouts plus unsupported-scope probes. Oracle labels come from the pinned upstream KLayout SKY130 DRC deck in `data/sources.lock.json`, but that deck is not a complete installed fabrication PDK and the project does not claim external tape-out signoff. Although the held-out GDS hashes do not overlap the original benchmark, eight held-out records match exposed-benchmark geometry after translation. The sets also use the same geometry builder and KLayout oracle; they are not independent geometric or foundry validation.

## Quick start

First follow [Setup](docs/SETUP.md) to create a Python 3.11+ environment,
install the required Python packages and standalone KLayout 0.30.13, and fetch
the pinned deck. The commands below assume setup is complete.

Source and JSON files are checked out with LF line endings because the archived
dataset checks use byte-level hashes. After updating from an older Windows
checkout, use a fresh clone if provenance checks report line-ending mismatches.

### Windows

```powershell
.\.venv\Scripts\python.exe run.py doctor
.\.venv\Scripts\python.exe run.py check
.\.venv\Scripts\python.exe run.py demo
```

For live local inference:

```powershell
.\.venv\Scripts\python.exe run.py pull-local
.\.venv\Scripts\python.exe run.py agent --gds benchmark/b004.gds `
  --question "Check ordinary width and spacing of metal1 routing."
```

### macOS/Linux

```sh
source .venv/bin/activate
python run.py doctor
python run.py check
python run.py demo
python run.py pull-local
python run.py agent --gds benchmark/b004.gds
```

`b004` is a known demonstration layout. It has a 0.135 um metal1 spacing result against a 0.140 um limit.

## Project structure

```text
run.py                 Everyday commands
src/drc_explain/       Agent, provider adapters, KLayout tools, verifier, UI, and scoring
scripts/               Setup and benchmark verification helpers
tests/                 Automated unit and integration tests
data/                  Pinned sources, rules, layers, and deck hashes
eval/public/           Layouts and public questions
eval/gold/             Private labels and oracle evidence
docs/                  Setup, handoff, report, validation, and demo documents
runs/                  Recovered tracked grids; other generated runs are ignored by Git
```

Give models only `eval/public/`. Keep `eval/gold/` in the evaluator.

## Web demo

```powershell
.\.venv\Scripts\python.exe run.py ui --port 8765
```

Open `http://127.0.0.1:8765`. The UI shows layout geometry, the selected layout, model response, deterministic verdict, sources, and tool trace. Local inference can take several minutes.

Do not run UI demonstrations while a cloud or local experiment is active.

## Evaluation commands

```powershell
# Run tests and verify saved benchmark evidence
.\.venv\Scripts\python.exe run.py check

# Run scripted agent integration checks
.\.venv\Scripts\python.exe run.py agent-smoke

# Run tool coverage across supported rules
.\.venv\Scripts\python.exe run.py smoke

# Score a copy without changing the archived results
$copy = 'runs\experiments\rescored-gpt4o'
if (Test-Path $copy) { throw "Choose a new copy path; $copy already exists." }
Copy-Item -Recurse 'runs\experiments\final-comparison-gpt4o-20261121' $copy
.\.venv\Scripts\python.exe run.py experiments score `
  --output $copy
```

Full grids are expensive and should only be rerun intentionally. Historical
summaries identify these original run directories:

- `runs/experiments/final-comparison-qwen3-20261121/`
- `runs/experiments/final-comparison-gpt4o-20261121/`
- `runs/experiments/final-comparison-gemini35-20261121/`

The complete records are tracked on `main` at the paths above, having been
merged from `recovered-experiments`. The earlier copies under
`runs/runs_myLaptop/experiments/` are incomplete and should not be used as the
complete frozen grids. Preserve manifests, records (including errors), traces
and provider metadata. Review files for credentials or private information
before sharing; never copy `.env` or API keys. Other `runs/` outputs remain
Git-ignored and need separate archiving.

`experiments score --output <copied-run-directory>` writes `metrics.json` and
`results.md` into the specified directory, so run it on a working copy, not
the untouched archive. Compare the regenerated metrics and manifest hashes
against the paper, and investigate discrepancies rather than overwriting evidence.
Historical code and data versions may be needed to reproduce historical scores.

## Mapping the report to evidence

| Report result | Code and evidence |
|---|---|
| Exposed A/B/C model grids | [Experiment Results](docs/EXPERIMENT_RESULTS.md); complete `final-comparison-*` runs are tracked on `main`. |
| Repeated held-out condition C | [Held-Out Evaluation](docs/HELDOUT_EVALUATION.md); 243 original records were re-scored locally. Public cases and evaluator labels are under `eval/public/heldout/` and `eval/gold/heldout/`. |
| Deterministic retrieval baseline | `scripts/evaluate_retrieval_baseline.py`; replayed archived KLayout evidence, not a live-agent timing study. |
| Arithmetic label cross-check | `scripts/audit_rectilinear_oracle.py`; limited aligned rectangular width/spacing only, with results and exclusions in [Held-Out Evaluation](docs/HELDOUT_EVALUATION.md). |
| Geometry overlap audit | `scripts/audit_layout_uniqueness.py`; identifies rectangle-list matches up to translation, rotation and reflection, not statistical independence. |
| External checker screen | `scripts/audit_external_checker.py`; five external cells and one seeded control, without running the agent or an independent oracle. See [Held-Out Evaluation](docs/HELDOUT_EVALUATION.md). |
| LoRA pilot and structured-claim conversion | [LoRA Pilot](docs/LORA_PILOT.md), including model revision, data, limitations, and commands. The run `results.json` files, including raw predictions, are tracked; the generated adapters are Git-ignored. |
| Verification and evidence checks | `src/drc_explain/verification.py`, `scripts/verify_benchmark.py`, and `scripts/verify_heldout.py`; `python run.py check` runs the tests and archived-evidence checks. |

## Progress report

The submission-ready progress report can be regenerated from the project script:

```powershell
.\.venv\Scripts\python.exe scripts\generate_progress_report.py
```

This produces:

- `DRC_Explain_Progress_Report.docx`
- `DRC_Explain_Progress_Report.pdf`

The report summarizes completed work, the three-model frozen-grid results, limitations, and specific questions for professor feedback.

## Hosted-provider setup

Hosted providers are opt-in:

```powershell
.\.venv\Scripts\python.exe run.py configure openai
.\.venv\Scripts\python.exe run.py configure gemini
```

Configure keys interactively. Credentials remain in the ignored `.env` file and should never be pasted into chat, traces, source control, or submission documents.

Gemini uses `gemini-3.5-flash-lite` in the implementation default. Existing `.env` values are preserved. GPT-4o and Gemini experiment runs require explicit application estimate caps:

```powershell
--api-budget-usd 5
--api-budget-usd 2
```

These are runner-side estimate guards, not guaranteed billing caps. Provider account dashboards and billing settings are authoritative.

## Scope and limitations

The implementation currently supports eight curated ordinary metal1/metal2 width, spacing, and via-enclosure rules. It supports limited rectangular geometry and does not provide full-chip signoff.

Important limitations:

- The benchmark is small and contains previously exposed team-development cases.
- The oracle and implementation use the same KLayout engine.
- A/B outputs are unverified coordinate/retrieval predictions.
- C outputs are constrained by deterministic verification but cover only selected rules.
- The exposed model grids have one repetition, so their run-to-run uncertainty is not estimated; the held-out C repetitions reuse the same records.
- `ERROR` is separate from PASS/FAIL/REFUSE and remains visible in all accuracy denominators.

See [Tool Contract](docs/TOOL_CONTRACT.md), [Enclosure Audit](docs/ENCLOSURE_AUDIT.md), and [Debug Case Disclosure](docs/DEBUG_CASE_DISCLOSURE.md).

## Development commands

```powershell
.\.venv\Scripts\python.exe run.py format
.\.venv\Scripts\python.exe run.py generate
.\.venv\Scripts\python.exe run.py label
.\.venv\Scripts\python.exe run.py check
```

After editing code, run `check`. After changing checker behavior, run `smoke` too. After changing benchmark geometry, run `generate`, `label`, and `check`.
