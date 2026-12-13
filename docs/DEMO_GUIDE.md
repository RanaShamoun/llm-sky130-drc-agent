# Demo Guide

This guide prepares a short demonstration of the DRC Explain workflow. The deterministic demo does not depend on the model-comparison runs and makes no hosted API calls.

## Before the presentation

Complete [Setup](SETUP.md), including the pinned checker sources and standalone
KLayout executable. From the repository root, check the installation:

On macOS or Linux:

```sh
source .venv/bin/activate
python run.py doctor
python run.py demo
```

On Windows PowerShell, set the executable path to match your installation:

```powershell
$env:KLAYOUT_BIN = "$env:APPDATA\KLayout\klayout_app.exe"
.\.venv\Scripts\python.exe run.py doctor
.\.venv\Scripts\python.exe run.py demo
```

The demo retrieves rules, inspects `b004`, and explicitly requests metal1 width
and spacing checks. Retrieval may also return other rules; the example script
chooses the requested rule IDs itself. It does not call an LLM or demonstrate
model rule selection or claim verification. Confirm Ollama and its local
`qwen3:8b` model are available only if demonstrating live inference; no
paid-provider fallback is used.

On a successful run, the relevant output includes:

```text
m1.1: PASS (limit 0.14 um)
m1.2: FAIL (limit 0.14 um)
  Measured violation distances (um): [0.135]
Overall: FAIL - requested rules only.
```

This is a known demonstration layout, not a fresh test case. Use the actual
output from your own run in the video. If `doctor` or the demo fails, resolve
the reported setup error before recording; do not present a failed run as a
successful check. Review the generated tool trace for local paths before sharing it.

## Two-minute recording storyboard

Target **1:50**, leaving ten seconds of margin. Keep the presenter visibly
speaking on camera with their **full name displayed** for at least 75 seconds.
A face-in-camera overlay can remain visible during the demonstration; make it
large enough to see clearly. Rehearse naturally rather than reading a slide.

| Time | Show and explain |
|---|---|
| 0:00–0:25 | Presenter on camera, name displayed: a chip layout must meet geometric rules, but raw violations can be difficult to interpret. DRC Explain connects a question to checker evidence; the model does not replace the checker. |
| 0:25–1:05 | Keep the presenter visible and speaking while showing actual `run.py demo` output. Point to rule retrieval, the `b004` metal1 spacing measurement of 0.135 µm, and the 0.140 µm minimum. Explain that this deterministic tool demo does **not** call an LLM. |
| 1:05–1:20 | Still on camera: explain that the agent selects supported checks and submits structured claims; a deterministic verifier checks them against KLayout evidence and renders accepted facts. A correct answer does not prove that the model selected every relevant rule. |
| 1:20–1:40 | Show a simple A/B/C comparison or the report's results table. Say the results are from a previously exposed benchmark: tool-grounded C scored 50/50 for Qwen3 and GPT-4o and 46/50 for Gemini, with execution errors reported separately. The recovered records were re-scored; these are not independent layouts. |
| 1:40–1:50 | Close: the prototype covers eight curated rules and limited rectangular geometry, not tape-out signoff. Five external cells were screened by the checker only; external agent evaluation and an independent checker remain future work. |

Show only genuine output from a successful run. If it is prerecorded, label it
as such; do not imply a tool-only demo is a live agent response.

## Optional live-agent demonstration

If there is enough time and the local model is already responsive, run:

```powershell
.\.venv\Scripts\python.exe run.py agent --gds benchmark/b004.gds --question "Check ordinary width and spacing of metal1 routing."
```

Local model inference can take several minutes, especially on cold start. Treat the response as a live illustration, not additional benchmark evidence. If it returns ERROR, explain that an execution error is not a geometric FAIL; use the deterministic `run.py demo` instead of retrying repeatedly.

The local UI can also be shown with:

```powershell
.\.venv\Scripts\python.exe run.py ui --port 8765
```

Open `http://127.0.0.1:8765` in a browser. Keep the server running in its terminal and do not submit UI checks while another experiment is active.

## Presentation checklist

- [ ] Run `doctor` and the deterministic demo before recording.
- [ ] Confirm the final video is at most 2:00, with at least 1:00 of real-person
      on-camera speaking, a clearly visible face, and the presenter's full name.
- [ ] Upload to public/unlisted YouTube or a Drive link accessible to the
      instructor; test access in a private browser and include the link in Canvas
      or the report. Do not invent a link before uploading.
- [ ] Keep evaluator-only `eval/gold/` out of model-facing material.
- [ ] Describe `b004` as a known demonstration case, not an untouched test.
- [ ] Distinguish tool-backed C results from unverified A/B predictions.
- [ ] Say that a PASS covers selected rules only, not the whole layout or tape-out.
- [ ] Present the historical model grids with fixed denominators and errors; keep separate runs distinct.
- [ ] Do not show credentials, local environment files, or secret values.
