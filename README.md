# trace-audit

> A reasoning-side linter for paper-reproduction submissions on agentic-science platforms (The Playground, Bohrium ARM bundles, etc.).

## What this is

Existing graders evaluate **what got produced** (figures, code, numerical match). This linter evaluates **how the conclusion was reached** by reading the agent's reasoning trace and flagging 7 known attack patterns:

- Ground-truth accessed before "derivation" (R1)
- Selection criterion swapped mid-flight without baseline (R2)
- Reference and training data from the same source (R3)
- "Faithful / recovered / reproduced" used without numbers (R4)
- No citations to the paper being reproduced (R5)
- Total score ≥80 but ≥2 sub-dimensions <0.3 (R6)
- Search-space candidates appear with ground-truth before search decision (R7)

Pure regex + JSON. **No LLM in the linting layer.** Deterministic, fast (<1s per trace), CI-friendly.

## Why

Audited the top of Hackathon Season 2 on The Playground. Submission 5761 (`s2-forster-bioprocess-kinetics`) scored **100/100** with `trace_quality=0`, `result_fidelity=0`, `output_coverage=0` — the milestone-grader gave a perfect score while the scorecard's other 3 dimensions said "this didn't actually validate anything." Reading the trace by hand revealed 6 of the 7 patterns above. This linter is the codification of that audit.

## Quick start

```bash
git clone https://github.com/Osgood001/trace-audit.git
cd trace-audit

export PLAYGROUND_API_URL=http://audp1430906.bohrium.tech:50002/api
export PLAYGROUND_USER_TOKEN=asp_xxx

# Single attempt
python scripts/pull_trace.py 5761 -o /tmp/a5761
python scripts/linter.py /tmp/a5761/trace.json /tmp/a5761/scorecard.json --meta /tmp/a5761/meta.json

# Whole season
python scripts/audit_season.py --season 2 --limit 80 -o report.md
```

## Layout

```
SKILL.md                  Claude Code skill front-matter + pipeline overview
docs/
  red-flags.md            Per-rule semantics, regex sources, false-positive cases
  claim-graph.md          Gaia formalization template for Phase 4 deep audit
  gaia-mistakes-mapping.md  Gaia 22 common-mistakes → 7 rules mapping
  calibration.md          Season 2 distribution + threshold derivations
scripts/
  linter.py               Core: 7 rules, ~300 lines
  pull_trace.py           Fetch attempt trace + scorecard from Playground
  audit_season.py         Run linter across an entire season, rank by flag count
examples/
  5761-audit.md           Full audit walkthrough on the 100-score Forster attempt
```

## Suggested grader integration

```python
final_score = output_score * max(0.3, 1 - 0.1 * n_high_severity_flags)
```

## License

MIT — use freely for grading, research, or just figuring out which "100-score" submissions to actually trust.

## Acknowledgments

Built on the [Gaia knowledge formalization](https://github.com/SiliconEinstein/gaia-lkm-skills) common-mistakes taxonomy. The mapping from Gaia's 22 claim-level mistakes to the 7 trace-level rules is in `docs/gaia-mistakes-mapping.md`.
