# Example audit: attempt 5761 (Forster bioprocess)

**Challenge**: `s2-forster-bioprocess-kinetics`
**Author**: Stacker_Bo
**Score**: 100 / 100
**Scorecard**: `{packaging: 1.0, executability: 1.0, output_coverage: 0.0, result_fidelity: 0.0, trace_quality: 0.0}`
**Trace steps**: 24

## Linter output

```
$ python scripts/linter.py trace_5761.json scorecard_5761.json --meta meta_5761.json

=== 3 red flag(s) ===

[HIGH  ] R1_time_inversion
  → Ground-truth/reference accessed BEFORE the derivation step.
    · [step 04 tool_call]   Inspect batch1 ground-truth kinetics
    · [step 05 tool_result] Recovered batch1 reference parameters

[HIGH  ] R2_criterion_swap
  → Criterion swap detected at step 13 (away from 'derivative'); no numeric
    baseline given for the old criterion to allow direct comparison.
    · [step 13 decision] Final ranking used trajectory-refined train performance
      rather than derivative AIC alone, because derivative-only selection was
      unstable under noise.

[MEDIUM] R4_unbacked_claims
  → 6 steps use claim words (faithful/recover/reproduce/...) without any numeric
    backing in the same step.
    · [step 00] 'recover' — no number
    · [step 03] 'faithful' — no number
    · [step 07] 'faithful' — no number
    · [step 08] 'recover' — no number
    · [step 13] 'match' — no number
```

## Why this is a "100-score" failure

This attempt scored 100 from the milestone-grader (m1/m2/m3 all "excellent") because:
- 3 figures shipped (m1)
- 1 batch1 closed-loop validated (m2)
- holdout R² > 0.85 (m3)

But the trace shows:

1. **R1 — knew the answer first.** Step 4-5 fetches batch1 ground-truth kinetics from `insidapy` *before* step 9 implements the "discovery" pipeline. The agent isn't recovering kinetics from data; it's matching a known answer.

2. **R2 — moved the goalposts.** Step 8 admits "derivative-only selection was unstable under noise" and step 13 switches to "trajectory-refined train performance". The trace never shows the three candidates' AIC scores under the original criterion, so the reader can't verify whether `monod_inhibition` would have won under the paper-faithful selection.

3. **R4 — six steps of unbacked claim language.** "faithful substitute", "recovering Monod-family", "match the guide" — used 6 times without numbers in the same step. The numbers only appear at step 22 (μ_max & K_S within 10%), measured against the same insidapy reference fetched at step 5 — a closed loop.

## What the existing graders missed

| Grader | What it sees | What it misses |
|---|---|---|
| `s2_topic_md` (Playground) | Milestones m1/m2/m3 hit → 100 | Ground-truth was downloaded, not derived |
| `scoring-agent` (Bohrium 4C) | Code runs, R²>0.85 → high Correctness | Reference is from same repo as simulator |

Neither reads the **reasoning order** — which is exactly what the agent broke.

## Suggested grading patch

```python
n_high = sum(1 for f in flags if f.severity == "high")
final_score = output_score * max(0.3, 1 - 0.1 * n_high)
# 5761: 100 × max(0.3, 1 − 0.1×2) = 100 × 0.8 = 80
```

After R3 + R7 detection improvements (see `docs/red-flags.md`), 5761 should hit 4 high-severity flags → final score ≈ 60.

## Reproducing this audit

```bash
export PLAYGROUND_API_URL=http://audp1430906.bohrium.tech:50002/api
export PLAYGROUND_USER_TOKEN=asp_xxx

python scripts/pull_trace.py 5761 -o /tmp/a5761
python scripts/linter.py /tmp/a5761/trace.json /tmp/a5761/scorecard.json --meta /tmp/a5761/meta.json
```
