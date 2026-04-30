# Threshold calibration

The 7 rules have a few magic numbers. This document tracks how they were chosen and how to recalibrate.

## Current thresholds

| Rule | Threshold | Source |
|---|---|---|
| R4 | ≥2 alert-word steps without numbers | manual: 1 is noise, 3+ is rare |
| R5 | <5 citations per 1000 words; min 200 words | manual: 1500-word trace with 0 cites should fire |
| R6 | total ≥80 AND ≥2 sub-dimensions <0.3 | manual: avoid firing on systems with unused dims |
| R7 | candidate name length ≥4 + CamelCase or backtick-quoted | filter common short words |

## Recalibration workflow

```bash
python scripts/audit_season.py --season 2 --limit 80 -o report.md
# Inspect report.md — count true positives, false positives per rule
# Adjust thresholds in linter.py
```

## Future audits

This skill is meant to be re-run as new seasons / new submissions arrive. Each audit produces additional ground-truth labels that improve the rule set:

- New attack patterns observed → new rules (R8, R9, ...)
- False positives observed → tighten regex or thresholds
- False negatives observed → broaden signal or add a related rule

Track each audit run in this directory as `runs/season-N-YYYY-MM-DD.md`.
