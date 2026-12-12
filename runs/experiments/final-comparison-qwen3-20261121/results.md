# Experiment Results

A: coordinates only. B: coordinates + retrieval. C: retrieval + KLayout + verified rendering.

| Model | Condition | Repeat | Runs | Verdict accuracy | Selection recall | Grounding | Refusal | Mean seconds | API cost (USD) |
|---|---|---|---|---|---|---|---|---|---|
| qwen3:8b | A | 1 | 56/56 | 0.460 | 0.000 | 0.000 | 0.833 | 97.204 | 0.000 |
| qwen3:8b | B | 1 | 56/56 | 0.580 | 0.909 | 0.100 | 0.500 | 224.875 | 0.000 |
| qwen3:8b | C | 1 | 56/56 | 1.000 | 1.000 | 0.860 | 0.667 | 326.408 | 0.000 |

Missing cases remain in accuracy denominators. ERROR is not REFUSE. Null metrics have no eligible observations.

C adds deterministic answer verification as well as DRC access: this is a system ablation, not an isolated measurement of KLayout alone. A/B numeric claims are predictions, not engine measurements.

Local API cost is zero; hardware/electricity cost is unestimated.
Prior debug cases must be disclosed; see manifest and the local acceptance archive.
