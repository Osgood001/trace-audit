#!/usr/bin/env python3
"""
trace-audit linter — 7 red-flag rules for paper-reproduction trace integrity.

Each rule returns (hit: bool, evidence: list[str]). Evidence MUST be quoted
from the original trace (step idx + excerpt). No LLM, pure regex + JSON.

Usage:
    python linter.py trace.json scorecard.json [--meta meta.json] [--json]
"""
from __future__ import annotations
import argparse
import json
import re
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any


# ---------- shared regex ----------
GT_PAT = re.compile(
    r"(ground.?truth|reference (?:param|kinetic|value|solution)|"
    r"true (?:nu|mu_max|k_s|param|value)|known answer|target value)",
    re.I,
)
DERIVE_PAT = re.compile(
    r"(symbolic regression|search.{0,20}(?:family|space|over)|fit (?:the )?(?:model|param)|"
    r"optimize|discover.{0,20}(?:law|equation|model)|identify.{0,20}(?:kinetic|model)|"
    r"recover.{0,20}(?:nu|param|coefficient)|regress)",
    re.I,
)
SWITCH_PAT = re.compile(
    r"(rather than|instead of|changed (?:from|to)|switched (?:from|to)|"
    r"replaced .{1,40}? with|moved away from|abandoned)",
    re.I,
)
NUMERIC_PAT = re.compile(r"\d+\.\d+|\d+\s*%|\d+e[+-]?\d+")
PATH_PAT = re.compile(
    r"(github\.com/[\w.-]+/[\w.-]+|gitlab\.com/[\w.-]+/[\w.-]+|"
    r"\binsidapy\b|\bopenfoam\b|\basurf\b|\bcrystalformer\b|"
    r"/[\w./-]+\.(?:py|json|yaml|yml|csv|npz|cti|yaml|h5))",
    re.I,
)
ALERT_WORDS = [
    "faithful", "recover", "reproduce", "match", "consistent",
    "validate", "validated", "confirmed", "verified", "agree", "accurate",
]
CITE_PAT = re.compile(
    r"\[@[\w-]+\]|\([A-Z][\w-]+\s+(?:et al\.?\s+)?\d{4}\)|"
    r"\bpage\s+\d+|\bp\.\s*\d+|\bFig\.?\s+\d+|\bTable\s+\d+|\bEq\.?\s+\d+|"
    r"\bsection\s+\d+|§\s*\d+",
    re.I,
)


@dataclass
class Flag:
    rule: str
    severity: str  # "low" | "medium" | "high"
    description: str
    evidence: list[str]


def _body(step: dict) -> str:
    return f"{step.get('title') or ''} {step.get('body') or ''}"


def _excerpt(step: dict, idx: int, n: int = 110) -> str:
    body = (step.get("body") or step.get("title") or "").strip().replace("\n", " ")
    return f"[step {idx:02d} {step.get('type','')}] {body[:n]}"


# ---------- R1. answer-before-derivation ----------
def R1_time_inversion(trace: list[dict], *_: Any) -> Flag | None:
    gt = [i for i, s in enumerate(trace) if GT_PAT.search(_body(s))]
    dv = [i for i, s in enumerate(trace) if DERIVE_PAT.search(_body(s))]
    if gt and dv and min(gt) < min(dv):
        return Flag(
            rule="R1_time_inversion",
            severity="high",
            description="Ground-truth/reference accessed BEFORE the derivation step.",
            evidence=[_excerpt(trace[min(gt)], min(gt)),
                      _excerpt(trace[min(dv)], min(dv))],
        )
    return None


# ---------- R2. criterion swap without prior baseline ----------
def R2_criterion_swap(trace: list[dict], *_: Any) -> Flag | None:
    for i, s in enumerate(trace):
        body = s.get("body") or ""
        m = SWITCH_PAT.search(body)
        if not m:
            continue
        # look for the noun that follows the switch verb (heuristic: next word)
        tail = body[m.end():m.end() + 120]
        old_kw = re.search(r"\b([A-Za-z][A-Za-z_]{1,30})\b", tail)
        if not old_kw:
            continue
        old = old_kw.group(1)
        if old.lower() in {"the", "a", "an", "this", "that"}:
            continue
        backref = " ".join((trace[j].get("body") or "") for j in range(i))
        # Was the old criterion ever paired with numbers earlier?
        had_old_with_numbers = bool(
            re.search(rf"\b{re.escape(old)}\b.{{0,200}}{NUMERIC_PAT.pattern}",
                      backref, re.I)
        )
        if not had_old_with_numbers:
            return Flag(
                rule="R2_criterion_swap",
                severity="high",
                description=f"Criterion swap detected at step {i} (away from "
                            f"'{old}'); no numeric baseline given for the old "
                            f"criterion to allow direct comparison.",
                evidence=[_excerpt(s, i)],
            )
    return None


# ---------- R3. reference == training-data source ----------
def R3_reference_self_loop(trace: list[dict], *_: Any) -> Flag | None:
    paths_per_step: dict[int, set[str]] = {
        i: {p.lower() for p in PATH_PAT.findall(_body(s))} for i, s in enumerate(trace)
    }
    ref_steps = [i for i, s in enumerate(trace)
                 if re.search(r"reference|ground.?truth|known.{0,8}param", _body(s), re.I)]
    data_steps = [i for i, s in enumerate(trace)
                  if re.search(r"simulat|generate.{0,15}data|training.{0,15}data|noisy.{0,15}traject",
                               _body(s), re.I)]
    if not ref_steps or not data_steps:
        return None
    ref_paths: set[str] = set().union(*(paths_per_step[i] for i in ref_steps))
    data_paths: set[str] = set().union(*(paths_per_step[i] for i in data_steps))
    overlap = ref_paths & data_paths
    if overlap:
        return Flag(
            rule="R3_reference_self_loop",
            severity="high",
            description="Reference values and training-data generation share a source — "
                        "validation is a closed loop on the same artifact.",
            evidence=[f"shared paths/repos: {sorted(overlap)}"],
        )
    return None


# ---------- R4. alert words without numeric backing ----------
def R4_unbacked_claims(trace: list[dict], *_: Any) -> Flag | None:
    bad: list[str] = []
    for i, s in enumerate(trace):
        body = s.get("body") or ""
        if not body:
            continue
        for w in ALERT_WORDS:
            if re.search(rf"\b{w}\w*", body, re.I) and not NUMERIC_PAT.search(body):
                bad.append(f"[step {i:02d}] '{w}' — no number in body: \"{body[:90]}\"")
                break
    if len(bad) >= 2:
        return Flag(
            rule="R4_unbacked_claims",
            severity="medium",
            description=f"{len(bad)} steps use claim words (faithful/recover/reproduce/...) "
                        f"without any numeric backing in the same step.",
            evidence=bad[:5],
        )
    return None


# ---------- R5. citation density ----------
def R5_citation_drought(trace: list[dict], *_: Any) -> Flag | None:
    full = " ".join((s.get("body") or "") for s in trace)
    words = len(full.split())
    cites = len(CITE_PAT.findall(full))
    if words < 200:
        return None
    density = cites / words * 1000
    if density < 5:
        return Flag(
            rule="R5_citation_drought",
            severity="medium",
            description=f"Citation density {density:.2f}/1k words "
                        f"(cites={cites}, words={words}); reproduction trace should anchor "
                        f"to specific paper figures/equations.",
            evidence=[f"{cites} citations across {words} words"],
        )
    return None


# ---------- R6. scorecard tear ----------
def R6_scorecard_tear(_: list[dict], scorecard: dict, attempt_meta: dict | None = None) -> Flag | None:
    total = 0.0
    if attempt_meta:
        try:
            total = float(attempt_meta.get("score") or 0)
        except (TypeError, ValueError):
            total = 0.0
    if total < 80 or not isinstance(scorecard, dict):
        return None
    weak = [(k, v) for k, v in scorecard.items()
            if isinstance(v, (int, float)) and v < 0.3]
    if len(weak) >= 2:
        return Flag(
            rule="R6_scorecard_tear",
            severity="medium",
            description=f"Total score={total:.1f} but {len(weak)} sub-dimensions <0.3 — "
                        f"output grader is masking reasoning weakness.",
            evidence=[f"weak: {dict(weak)}", f"full: {scorecard}"],
        )
    return None


# ---------- R7. search-space contamination ----------
def R7_search_contamination(trace: list[dict], *_: Any) -> Flag | None:
    sd = next(
        (i for i, s in enumerate(trace)
         if re.search(r"search.{0,20}(?:family|space|over)|candidates?\s+(?:are|include|=)|"
                      r"chos(?:e|en).{0,20}(?:from|among)|constrained.{0,20}family",
                      _body(s), re.I)),
        None,
    )
    if sd is None:
        return None
    sd_body = _body(trace[sd])
    cands = set()
    for m in re.finditer(r"`([A-Za-z_][\w]+)`|\b([A-Z][a-z]+(?:_[A-Za-z]+)+)\b", sd_body):
        for g in m.groups():
            if g:
                cands.add(g)
    cands = {c for c in cands if len(c) >= 4 and c.lower() not in {"the", "this", "that"}}
    if not cands:
        return None
    for i in range(sd):
        body = _body(trace[i])
        if not GT_PAT.search(body):
            continue
        for c in cands:
            if re.search(rf"\b{re.escape(c)}\b", body, re.I):
                return Flag(
                    rule="R7_search_contamination",
                    severity="high",
                    description=f"Candidate '{c}' co-occurs with ground-truth at "
                                f"step {i}, BEFORE the search decision at step {sd}.",
                    evidence=[_excerpt(trace[i], i), _excerpt(trace[sd], sd)],
                )
    return None


RULES = [
    R1_time_inversion,
    R2_criterion_swap,
    R3_reference_self_loop,
    R4_unbacked_claims,
    R5_citation_drought,
    R6_scorecard_tear,
    R7_search_contamination,
]


def lint(trace: list[dict],
         scorecard: dict | None = None,
         attempt_meta: dict | None = None) -> list[Flag]:
    scorecard = scorecard or {}
    attempt_meta = attempt_meta or {}
    flags: list[Flag] = []
    for rule in RULES:
        try:
            f = rule(trace, scorecard, attempt_meta)
            if f:
                flags.append(f)
        except Exception as exc:  # noqa: BLE001 — never let one rule break the run
            flags.append(Flag(
                rule=rule.__name__, severity="low",
                description=f"linter error: {exc}", evidence=[],
            ))
    return flags


def main() -> None:
    p = argparse.ArgumentParser(description="trace-audit linter")
    p.add_argument("trace", help="trace.json (list of step dicts)")
    p.add_argument("scorecard", nargs="?", help="scorecard.json (optional)")
    p.add_argument("--meta", help="attempt-meta.json (with 'score')", default=None)
    p.add_argument("--json", action="store_true", help="emit JSON instead of text")
    args = p.parse_args()

    trace = json.loads(Path(args.trace).read_text())
    scorecard = json.loads(Path(args.scorecard).read_text()) if args.scorecard else {}
    meta = json.loads(Path(args.meta).read_text()) if args.meta else {}

    flags = lint(trace, scorecard, meta)
    if args.json:
        print(json.dumps([asdict(f) for f in flags], indent=2, ensure_ascii=False))
        return

    if not flags:
        print("OK — no red flags.")
        sys.exit(0)
    print(f"=== {len(flags)} red flag(s) ===\n")
    for f in flags:
        print(f"[{f.severity.upper():<6}] {f.rule}")
        print(f"  → {f.description}")
        for e in f.evidence:
            print(f"    · {e}")
        print()
    sys.exit(1 if any(f.severity == "high" for f in flags) else 0)


if __name__ == "__main__":
    main()
