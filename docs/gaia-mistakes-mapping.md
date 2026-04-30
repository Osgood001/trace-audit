# Mapping: Gaia common-mistakes → trace-audit rules

The 7 linter rules are derived from the Gaia formalization skill's 22-row "Common Mistakes" table (`/personal/bohrclaw/Gaia/skills/formalization/SKILL.md`). This document shows the mapping so future rules can be added systematically.

## Direct mappings

| Gaia mistake | Linter rule | Why this rule catches it |
|---|---|---|
| Abduction without providing an alternative | R7 (search_contamination) | If candidate name appeared with ground-truth pre-search, the alternative ("non-this-family explains data") was suppressed by construction |
| Theoretical prediction and experimental result mixed in one claim | R4 (unbacked_claims) | Mixed claims hide behind alert-words ("matches", "agrees") without separating what was predicted vs. observed |
| Same claim in multiple paths to same conclusion | R3 (reference_self_loop) | When training-data and reference share a source, the same claim enters the conclusion twice |
| Missing implicit premises in reasoning | R5 (citation_drought) | If no figures/equations from the paper are cited, the agent's chain is missing the paper's premises |
| Not verifying numerical values | R5 + R4 | No citations + alert-words without numbers ⇒ values asserted but not verified |
| Using deduction for numerical computation | R2 (criterion_swap) | Deterministic-sounding criterion changes mid-trace expose the deduction-vs-support confusion |
| Reason written too briefly (one sentence) | (covered by Phase 4 manual review) | hard to detect with regex; needs claim-graph |
| Missing prior for orphaned claim | (Phase 4 only) | Discovered when running `gaia check --hole` |
| Marking a questionable proposition as setting | (Phase 4 only) | Requires DSL inspection |
| Anonymous strategy / `_`-prefixed claim | (Phase 4 only) | Inspection of compiled .gaia/ir.json |

## Newly identified at trace level (not in Gaia table)

These rules emerged from auditing actual reproduction traces — they're meta-level patterns Gaia's claim-level taxonomy doesn't capture:

| Pattern | Rule | Description |
|---|---|---|
| Time-line inversion | R1 | Reasoning order matters: knowing the answer before "deriving" it is a process flaw, not a claim flaw |
| Goalpost shifting | R2 | Mid-trace criterion changes are claim-level coherent but process-level suspicious |
| Self-loop validation | R3 | The information-theoretic version of "same claim, multiple paths" |
| Scorecard tear | R6 | A meta-pattern about the *grader*, not the submission. Flags when grader output is internally inconsistent |

## What's NOT covered

The following Gaia mistakes require true claim-graph formalization (Phase 4) and cannot be detected by the trace-level linter:

- 4+ premise flat support → requires DSL parsing
- Wrong contradiction (claims can both be true) → requires operator semantics
- Setting prior on derived claim → requires distinguishing derived vs. independent
- Induction support direction reversed → requires strategy-type analysis
- Observation claim missing prior → requires role classification

These are caught when the audit-flagged sample is escalated to Phase 4 and a `priors.py` is written.

## Adding a new rule

1. Identify the pattern in the Gaia mistakes table OR observed in real traces.
2. Decide the signal: regex on body? structural property of trace? scorecard relation?
3. Write a function in `linter.py` returning `Flag | None`. ~30 lines.
4. Add severity: `high` if structural integrity broken, `medium` if stylistic.
5. Document in `red-flags.md` with: signal, why-it-matters, false-positive cases.
6. Update this mapping table.
7. Re-run `audit_season.py` on Season 2 to recalibrate thresholds.
