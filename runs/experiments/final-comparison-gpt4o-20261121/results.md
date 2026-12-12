# Experiment Results

A: coordinates only. B: coordinates + retrieval. C: retrieval + KLayout + verified rendering.

| Model | Condition | Repeat | Runs | Verdict accuracy | Selection recall | Grounding | Refusal | Mean seconds | API cost (USD) |
|---|---|---|---|---|---|---|---|---|---|
| gpt-4o | A | 1 | 56/56 | 0.580 | 0.000 | 0.000 | 1.000 | 2.079 | 0.154 |
| gpt-4o | B | 1 | 56/56 | 0.540 | 0.955 | 0.420 | 1.000 | 3.836 | 0.418 |
| gpt-4o | C | 1 | 56/56 | 1.000 | 1.000 | 1.000 | 1.000 | 13.311 | 0.774 |

Missing cases remain in accuracy denominators. ERROR is not REFUSE. Null metrics have no eligible observations.

C adds deterministic answer verification as well as DRC access: this is a system ablation, not an isolated measurement of KLayout alone. A/B numeric claims are predictions, not engine measurements.

OpenAI API cost uses standard GPT-4o token rates from https://developers.openai.com/api/docs/pricing/ (as of 2026-11-20); the per-run cap is $5.00. Unknown in-flight request cost is held in the budget ledger.
Prior debug cases must be disclosed; see manifest and the local acceptance archive.
