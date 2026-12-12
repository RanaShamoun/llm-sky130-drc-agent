# Experiment Results

A: coordinates only. B: coordinates + retrieval. C: retrieval + KLayout + verified rendering.

| Model | Condition | Repeat | Runs | Verdict accuracy | Selection recall | Grounding | Refusal | Mean seconds | API cost (USD) |
|---|---|---|---|---|---|---|---|---|---|
| gemini-3.5-flash-lite | A | 1 | 56/56 | 0.820 | 0.318 | 0.060 | 1.000 | 6.162 | N/A |
| gemini-3.5-flash-lite | B | 1 | 56/56 | 0.860 | 0.943 | 0.220 | 1.000 | 14.143 | 0.107 |
| gemini-3.5-flash-lite | C | 1 | 56/56 | 0.920 | 0.852 | 0.920 | 1.000 | 20.881 | 0.149 |

Missing cases remain in accuracy denominators. ERROR is not REFUSE. Null metrics have no eligible observations.

C adds deterministic answer verification as well as DRC access: this is a system ablation, not an isolated measurement of KLayout alone. A/B numeric claims are predictions, not engine measurements.

Gemini API cost is estimated at Google's standard paid-tier token rates from https://ai.google.dev/gemini-api/docs/pricing#gemini-3.5-flash-lite (as of 2026-11-21); the per-run cap is $2.00. Unknown in-flight request cost is held in the budget ledger.
Prior debug cases must be disclosed; see manifest and the local acceptance archive.
