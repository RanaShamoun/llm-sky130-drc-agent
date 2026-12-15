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

## Speaker notes and shot plan

Target **1:50**, leaving ten seconds under the limit. Keep your face clearly
visible and your full name, **Rana Shamoun**, on screen throughout the video.
Keep speaking on camera through 1:18 (78 seconds); a face-in-camera overlay is
fine during screen shares. Speak conversationally and rehearse once with a timer.

| Time | Picture and delivery |
|---|---|
| 0:00–0:22 | Face on camera; show lower-third “Rana Shamoun.” **Say:** “Hi, I’m Rana Shamoun. A chip layout must meet manufacturing rules for width, spacing, and enclosure. A DRC checker can detect geometric violations, but users still need to ask focused questions and understand what was checked. DRC Explain is a bounded assistant for that task; KLayout, not the language model, remains the geometry authority.” |
| 0:22–0:55 | Show the `run.py agent` command and its successful result; keep your face and name visible in a corner. If you show a capture from the rehearsal instead of running it live, label it “Recorded earlier.” **Say:** “On the known b004 layout, the agent checks metal1 width and spacing. It reports FAIL for the requested rules. The width check passes against a 0.140-micrometer limit. The spacing check fails: the measured gap is 0.135 micrometers, below that same limit. The run is verified, and its source links point to the pinned SKY130 deck. This is a demonstration case, not a new benchmark result.” |
| 0:55–1:18 | Keep the face overlay on screen; show `Model: qwen3:8b` and `Verified: True`. **Say:** “Qwen3 proposed the checks, KLayout produced the geometric evidence, and a deterministic verifier accepted the structured claims. Verified means the claims match the returned evidence; it does not mean every relevant rule was selected or that this is signoff.” |
| 1:18–1:42 | Show the final report’s A/B/C accuracy chart on page 3; keep the name visible. **Say:** “On our previously exposed, 50-layout benchmark, single-run condition C accuracy was 50 of 50 for Qwen3, 50 of 50 for GPT-4o, and 46 of 50 for Gemini. Errors count as incorrect; execution errors were 5, 0, and 9. This is preliminary evidence, not an independent foundry test.” |
| 1:42–1:50 | Return to full camera or keep the overlay. **Say:** “The prototype covers eight curated rules; it is not full-chip signoff or a tape-out guarantee. Thanks for watching.” |

Show only genuine output from a successful run. If it is prerecorded, label it
as such; do not present prerecorded output as live or imply the tool-only
fallback is an LLM response.

## Live-agent rehearsal command

The recommended video demo is the agent command below. It completed
successfully in rehearsal on `b004`, returning `Model: qwen3:8b`,
`Verified: True`, and the 0.135 um spacing violation. This known demonstration
case is not benchmark evidence. Test the command before recording; local model
inference may take several minutes. If it is too slow for the two-minute video,
show a clearly labeled recording of the successful run or fall back to
`run.py demo`, explicitly identifying that fallback as tool-only.

```powershell
.\.venv\Scripts\python.exe run.py agent --gds benchmark\b004.gds --question "Check ordinary width and spacing of metal1 routing."
```

If the run returns ERROR, explain that an execution error is not a geometric FAIL; use the deterministic `run.py demo` fallback instead of retrying repeatedly.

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
