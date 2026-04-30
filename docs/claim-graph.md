# Claim graph template (Phase 4 — Gaia formalization)

When linter flags ≥2 high-severity issues, formalize the trace as a Gaia knowledge package to inspect *which premise is missing* and *which abduction alternative was suppressed*.

## Standard 4-layer structure

```
Layer 0  C0_top         "the agent's top-line claim" (e.g. "paper reproduced")
Layer 1  C_method        method-level claim (the pipeline as built)
Layer 2  C_intermediate  ranking criterion / search family / reference equality
Layer 3  C_premise       leaf premises (independent claims) — these need priors
```

## Worked example: trace 5761 (Forster bioprocess)

```
C0:    "batch1 reproduction faithfully recovers paper's Monod-family kinetic law"
       │
       │  support([C_search, C_ranking, C_recover, C_ref_eq], C0, prior=???)
       │
       ├── C_search:   "search family {linear, Monod, monod_inh} contains paper's true law"
       │   └── (independent, leaf — needs prior)
       │
       ├── C_ranking:  "trajectory-refined train R² is the correct selection criterion"
       │   └── (independent, leaf — needs prior)
       │   └── ⚠ MISSING ABDUCTION ALTERNATIVE:
       │            Alt = "derivative-AIC was the correct criterion;
       │                   the chosen model would NOT win under it"
       │
       ├── C_ref_eq:   "insidapy ground-truth = paper's reported batch1 truth"
       │   └── (independent, leaf — needs prior)
       │   └── ⚠ NO [@citation] in trace — prior should be ≤0.5
       │
       └── C_recover:  "monod_inh chosen, μ_max & K_S within 10% of insidapy reference"
           └── (derived, depends on C_ranking)
           └── ⚠ EVIDENCE DOUBLE-COUNT: insidapy reference appears as both
                  the fitting target AND the validation benchmark
```

## How to write the Gaia DSL

```python
# src/forster_audit/main.py
from gaia.lang import claim, setting, support, abduction

# Top claim (derived)
C0 = claim("batch1 reproduction faithfully recovers paper's Monod-family kinetic law")

# Independent premises
C_search = claim("search family {linear, Monod, monod_inh} contains paper's true law")
C_ranking = claim("trajectory-refined train R² is the correct selection criterion")
C_ref_eq = claim("insidapy ground-truth = paper's reported batch1 truth [@forster2023]")

# Abduction alternative for C_ranking
Alt_ranking = claim(
    "derivative-AIC was the correct criterion; chosen model loses under it"
)

# Derived claim
C_recover = claim("monod_inh chosen, μ_max & K_S within 10% of reference")

# Strategies
strat_search = support([C_search], C_recover,
                       prior=0.4,
                       reason="search space defined post-hoc, after seeing reference")

strat_ranking = abduction([C_ranking], C_recover,
                          alternative=Alt_ranking,
                          prior=0.5,
                          reason="criterion swap mid-trace; original criterion's results not shown")

strat_top = support([C_recover, C_ref_eq], C0,
                    prior=0.5,
                    reason="conclusion depends on reference equality, which is uncited")
```

## Then in `priors.py`

```python
from . import C_search, C_ranking, C_ref_eq, Alt_ranking

PRIORS: dict = {
    C_search:    (0.30, "Search space includes answer — prior reflects 'family chosen knowing the answer'"),
    C_ranking:   (0.40, "Trajectory R² rewards extra parameters; criterion swap unjustified"),
    C_ref_eq:    (0.50, "No [@citation] to paper; insidapy ↔ paper equivalence asserted, not verified"),
    Alt_ranking: (0.60, "Under derivative-AIC, simpler models often win on noisy derivatives — Alt has solid explanatory power"),
}
```

## Run inference

```bash
gaia compile .
gaia check --hole .         # confirm all leaves have priors
gaia infer .                # BP → .gaia/beliefs.json
```

Read `beliefs.json[C0]` — if it drops below 0.5, the linter's red flags translate into formal disbelief in the top claim.

## Why this layer exists

The linter (Phase 3) is fast, regex-based, deterministic — but says "this looks suspicious".

The Gaia formalization (Phase 4) is slow, requires careful claim extraction — but says **"here is the exact missing premise; here is what would make the conclusion robust."** It produces a number you can put in a grading rubric.

Use Phase 4 only on the top-N most-flagged samples — typically <10% of an audit run.
