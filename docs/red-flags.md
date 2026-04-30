# Red-flag rules (full reference)

Each rule is one function in `scripts/linter.py`. Returns `Flag(rule, severity, description, evidence)` or `None`.

---

## R1 — `time_inversion` (severity: high)

**Detects**: Ground-truth or reference values accessed earlier in the trace than the derivation/discovery step.

**Signal**:
- `GT_PAT` matches `ground.?truth | reference (param|kinetic|value|solution) | true (nu|mu_max|k_s|param) | known answer | target value`
- `DERIVE_PAT` matches `symbolic regression | search.{0,20}(family|space|over) | fit (the )?(model|param) | optimize | discover.{0,20}(law|equation|model) | identify.{0,20}(kinetic|model) | recover.{0,20}(nu|param|coefficient) | regress`
- Hit if `min(gt_steps) < min(derive_steps)`.

**Why this matters**: Genuine reproduction discovers structure; an agent that downloads ground-truth before "deriving" it is template-matching against a known answer.

**Failure modes & known false positives**:
- Trace mentions ground-truth in the *task description* before the derivation — usually fine because the agent didn't *fetch* it. Mitigation: future v2 should distinguish "task statement" from "tool output".
- Some legitimate workflows fetch reference data for *unit testing* the simulator. Mitigation: cross-check with R3 — if R1 *and* R3 fire, it's almost certainly contamination.

---

## R2 — `criterion_swap` (severity: high)

**Detects**: Mid-trace switch of selection/ranking criterion without showing the original criterion's results on all candidates.

**Signal**:
- `SWITCH_PAT` matches `rather than | instead of | changed (from|to) | switched (from|to) | replaced .{1,40} with | moved away from | abandoned`
- After a switch hit at step `i`, identify the noun following the switch verb (the *abandoned* criterion).
- Look back through `trace[:i]` for any pairing of that criterion-keyword with a number (`\d+\.\d+ | \d+%`).
- Hit if no such pairing found.

**Why this matters**: Switching from a strict criterion (paper-faithful) to a permissive one (agent-friendly) without showing the strict one's table on the candidates is goalpost-shifting. The reader cannot verify whether the chosen model would also win under the original criterion.

**Failure modes**:
- Some traces phrase changes neutrally ("we report both AIC and trajectory R²"). The regex won't catch genuine dual-reporting because no `SWITCH_PAT` keyword is present — correct behavior, no false positive.
- "instead of" appearing in unrelated context (e.g., "we used numpy instead of scipy"). The follow-up "no numbers for old criterion" check filters most of these because library swaps don't have associated baselines.

---

## R3 — `reference_self_loop` (severity: high)

**Detects**: The reference values used for evaluation come from the same source that generated the training/test data.

**Signal**:
- `PATH_PAT` extracts repo names + file paths from each step body.
- `ref_steps` = steps mentioning "reference / ground.truth / known.{0,8}param".
- `data_steps` = steps mentioning "simulat / generate.{0,15}data / training.{0,15}data / noisy.{0,15}traject".
- Hit if the path-set intersection is non-empty.

**Why this matters**: When the simulator and the validation reference live in the same repo, "data → fit → matches reference" is a closed loop. The agent is effectively asking "did my fit recover the simulator's hardcoded parameters?" — yes, by construction. The paper's actual claim ("our SR tool can discover this from data without prior knowledge") is sidestepped.

**Failure modes**:
- Some legitimate workflows have the simulator and ground-truth in the same package because that's how the dataset is distributed. The audit then needs human judgment to decide whether the *paper's claim* is actually closed-loop or whether the agent imported reference values from elsewhere. R3 marks the risk; doesn't determine guilt.

---

## R4 — `unbacked_claims` (severity: medium)

**Detects**: Claim-words like "faithful", "recover", "reproduce" used without any number in the same trace step.

**Signal**:
- `ALERT_WORDS = ["faithful", "recover", "reproduce", "match", "consistent", "validate", "validated", "confirmed", "verified", "agree", "accurate"]`
- For each step, if any alert word appears AND no `NUMERIC_PAT` (`\d+\.\d+ | \d+% | \d+e[+-]?\d+`) appears, log it.
- Hit if ≥2 such steps.

**Why this matters**: Calibrates the trust gradient. "We faithfully reproduced X" with no number is rhetoric; "we recovered nu=0.0254 (true=0.025, error=1.6%)" is verifiable.

**Failure modes**:
- Setup steps legitimately have no numbers ("Plan strategy"). Mitigation: the rule fires only on alert-word + no number — pure planning steps without alert words pass.
- Some traces split claim from number across two adjacent steps. R4 will false-positive in that case. v2: scan a sliding window of ±1 step.

---

## R5 — `citation_drought` (severity: medium)

**Detects**: A reproduction trace that doesn't anchor to specific paper artifacts.

**Signal**:
- `CITE_PAT` matches `[@key] | (Author Year) | page X | Fig X | Table X | Eq X | section X | §X`
- Density = citations / total_words × 1000.
- Hit if total_words ≥ 200 and density < 5/1k.

**Why this matters**: If you're claiming to reproduce Figure 3 of a paper, the trace should mention "Fig 3" at least once. Zero citations across 1500 words means the reproduction is detached from the source — most likely operating from cached "vibes" of what the paper is about.

**Failure modes**:
- Very short traces skip the rule (threshold: 200 words).
- Heavily code-focused traces have low natural density. v2: weight code blocks differently.

---

## R6 — `scorecard_tear` (severity: medium)

**Detects**: Total score ≥80 but ≥2 sub-dimensions <0.3.

**Signal**:
- Reads `attempt.score` and `attempt.scorecard`.
- Hit if total ≥80 and 2+ keys in scorecard have value <0.3.

**Why this matters**: The grading system itself is leaving signal on the floor. If `output_coverage=0` and `result_fidelity=0` but the milestone-grader gives 100, the grader is rewarding form over substance. R6 surfaces the *grader's* blind spot, not just the submission's.

**Failure modes**:
- Very low — directly reads structured data. No regex. The threshold ≥2 is calibrated to avoid firing on systems that genuinely have unused dimensions.

---

## R7 — `search_contamination` (severity: high)

**Detects**: A candidate name (in the search space defined at step `sd`) appears earlier in the trace alongside ground-truth keywords.

**Signal**:
- `sd` = first step matching `search.{0,20}(family|space|over) | candidates? (are|include|=) | chos(e|en).{0,20}(from|among) | constrained.{0,20}family`.
- Extract candidate names from `sd`'s body — quoted backtick words and CamelCase identifiers.
- For each step before `sd`: if ground-truth keywords AND any candidate name both appear → hit.

**Why this matters**: If "monod_inhibition" was already in the trace as part of the *known answer* before the agent decided to search over `{linear, Monod, monod_inhibition}`, the search space was reverse-engineered from the answer.

**Failure modes**:
- Common chemistry/physics terms might trigger spuriously. The CamelCase + length≥4 filter helps. v2: domain-specific stop-list.

---

## Rule weighting summary

```
high:    R1, R2, R3, R7   (structural — chain integrity broken)
medium:  R4, R5, R6       (stylistic / coverage / grader-blind-spot)
low:     reserved for linter-internal errors
```

Suggested grader integration: `score *= max(0.3, 1 − 0.1 × n_high)`. A submission with 4 high flags drops to 60% of output score.
