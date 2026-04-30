---
name: trace-audit
description: "Audit reasoning traces from paper-reproduction submissions (Playground / Bohrium ARM bundles) for skeptical patterns — answer-before-derivation, criterion swaps, search-space contamination, scorecard tears. Pure regex + JSON, no LLM. Use when a high-score submission seems suspicious or when grading systems evaluate output but ignore reasoning."
---

# trace-audit

Output graders (`scoring-agent` 4C, `s2_topic_md` milestone) evaluate **what got produced**, not **how the conclusion was reached**. This skill fills that gap with a rule-based linter that reads the reasoning trace and flags 7 known attack patterns.

## When to use

- A Playground attempt scores ≥80 with `trace_quality < 0.3` (scorecard tear)
- You suspect a "reproduction" is template-matching rather than discovery
- You're designing a Hackathon grader and want a reasoning-side audit pass
- An ARM bundle is from a closed-source pipeline you can't directly verify

## Pipeline

```
Phase 1  Sample selection      → rank by score × steps × scorecard tear
Phase 2  Trace extraction      → /attempts/{id}/trace + scorecard.json
Phase 3  Red-flag scan (linter) → 7 rules, no LLM, returns Flag[]
Phase 4  Formalization (opt.)  → Gaia claim graph for high-flag samples
Phase 5  Audit report          → markdown with quoted evidence per flag
```

Phases 1-3 + 5 are fully automated. Phase 4 (Gaia formalization) only runs on attempts that triggered ≥2 high-severity flags — saves time & LLM cost.

## The 7 rules (linter.py)

See `docs/red-flags.md` for full per-rule discussion + thresholds.

| ID | Rule | Severity | Detects |
|---|---|---|---|
| R1 | `time_inversion` | high | Ground-truth accessed BEFORE the derivation step |
| R2 | `criterion_swap` | high | Selection criterion changed mid-flight, no baseline given |
| R3 | `reference_self_loop` | high | Reference values share a source with training-data generation |
| R4 | `unbacked_claims` | medium | "faithful/recover/reproduce" used without numbers in same step |
| R5 | `citation_drought` | medium | <5 paper citations per 1000 trace words |
| R6 | `scorecard_tear` | medium | Total ≥80 but ≥2 sub-dimensions <0.3 |
| R7 | `search_contamination` | high | Candidate name co-occurs with ground-truth before search decision |

## Quick start

```bash
# Pull a single attempt
export PLAYGROUND_API_URL=http://audp1430906.bohrium.tech:50002/api
export PLAYGROUND_USER_TOKEN=asp_xxx
python scripts/pull_trace.py 5761 -o /tmp/a5761
python scripts/linter.py /tmp/a5761/trace.json /tmp/a5761/scorecard.json --meta /tmp/a5761/meta.json

# Audit an entire season
python scripts/audit_season.py --season 2 --limit 80 -o report.md
```

## Design principles

1. **Phase 3 is LLM-free.** Pure regex + dict comparisons. Runs in CI, deterministic, auditable.
2. **Evidence required.** Every flag returns quoted excerpts from the original trace (step idx + ≤120 chars). No "the model said so".
3. **Severity-aware.** `high` = structural integrity broken; `medium` = stylistic / coverage red flag.
4. **Each rule is ~30 lines.** Add R8/R9 by appending one function — no plugin system.
5. **Thresholds are calibratable.** See `docs/calibration.md` for distribution data.

## What this skill does NOT do

- Does not run notebooks or score reproduction *outputs* — that's `scoring-agent` (4C).
- Does not formalize claims as a knowledge graph — that's `gaia-formalization` (Phase 4 only).
- Does not replace human review — it surfaces high-value targets and quotes evidence.

## Suggested integration with grader

```
final_score = output_score × max(0.3, 1 − 0.1 × n_high_severity_flags)
```

A submission with 5 high-severity flags drops to 50% of its output score. Linear penalty, floor at 30%.

## Reference

- `docs/red-flags.md` — per-rule semantics, regex sources, false-positive cases
- `docs/claim-graph.md` — Gaia formalization template for Phase 4
- `docs/gaia-mistakes-mapping.md` — Gaia 22 common-mistakes → 7 rules mapping
- `docs/calibration.md` — Season 2 distribution + threshold derivations
- `examples/5761-audit.md` — full audit walkthrough on a real 100-score attempt
