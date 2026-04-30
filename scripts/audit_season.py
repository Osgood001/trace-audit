#!/usr/bin/env python3
"""
Run linter across an entire Playground hackathon season; rank attempts by
"red-flag count × score" — the highest-value targets for human review.

Usage:
    PLAYGROUND_API_URL=... PLAYGROUND_USER_TOKEN=... \\
    python audit_season.py --season 2 --limit 80 -o report.md
"""
from __future__ import annotations
import argparse
import json
import os
import sys
import urllib.request
from dataclasses import asdict
from pathlib import Path

# allow `python audit_season.py` from any CWD
sys.path.insert(0, str(Path(__file__).resolve().parent))
from linter import lint  # noqa: E402


def fetch_json(url: str, token: str) -> dict | list:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--season", type=int, required=True)
    p.add_argument("--limit", type=int, default=80)
    p.add_argument("-o", "--out", default="report.md")
    p.add_argument("--cache", default=".audit_cache")
    p.add_argument("--api", default=os.environ.get("PLAYGROUND_API_URL"))
    p.add_argument("--token", default=os.environ.get("PLAYGROUND_USER_TOKEN"))
    args = p.parse_args()

    if not args.api or not args.token:
        sys.exit("set PLAYGROUND_API_URL and PLAYGROUND_USER_TOKEN")

    cache = Path(args.cache)
    cache.mkdir(exist_ok=True)
    base = args.api.rstrip("/")

    list_url = f"{base}/attempts?hackathonSeasonId={args.season}&limit={args.limit}"
    print(f"fetching {list_url} ...", file=sys.stderr)
    listing = fetch_json(list_url, args.token)
    attempts = listing["attempts"] if isinstance(listing, dict) else listing
    print(f"  got {len(attempts)} attempts", file=sys.stderr)

    rows = []
    for a in attempts:
        aid = a["id"]
        cf = cache / f"trace_{aid}.json"
        if cf.exists():
            trace = json.loads(cf.read_text())
        else:
            try:
                trace = fetch_json(f"{base}/attempts/{aid}/trace", args.token)
            except Exception as e:
                print(f"  [{aid}] trace fetch failed: {e}", file=sys.stderr)
                trace = []
            cf.write_text(json.dumps(trace, ensure_ascii=False))
        if not isinstance(trace, list):
            trace = []
        flags = lint(trace, a.get("scorecard") or {}, a)
        rows.append({
            "id": aid,
            "score": float(a.get("score") or 0),
            "steps": len(trace),
            "challenge": a.get("challengeId") or "",
            "author": a.get("author_name") or "",
            "n_flags": len(flags),
            "high": sum(1 for f in flags if f.severity == "high"),
            "flags": [asdict(f) for f in flags],
        })

    # rank by (high-severity count, then total flags, then score)
    rows.sort(key=lambda r: (r["high"], r["n_flags"], r["score"]), reverse=True)

    lines = [f"# Season {args.season} trace-audit report", "",
             f"_Total attempts audited: {len(rows)}_", ""]
    lines.append("## Summary table")
    lines.append("")
    lines.append("| id | score | steps | flags | high | challenge | author |")
    lines.append("|---:|---:|---:|---:|---:|---|---|")
    for r in rows:
        lines.append(
            f"| {r['id']} | {r['score']:.0f} | {r['steps']} | {r['n_flags']} | "
            f"{r['high']} | {r['challenge'][:32]} | {r['author'][:18]} |"
        )

    lines.append("\n## Flag details (only attempts with ≥1 flag)\n")
    for r in [r for r in rows if r["n_flags"] > 0]:
        lines.append(f"### attempt {r['id']} — {r['challenge']} (score {r['score']:.0f})")
        lines.append("")
        for f in r["flags"]:
            lines.append(f"- **{f['rule']}** ({f['severity']}) — {f['description']}")
            for e in f["evidence"][:3]:
                lines.append(f"    - `{e}`")
        lines.append("")

    Path(args.out).write_text("\n".join(lines))
    print(f"\nwrote {args.out}", file=sys.stderr)
    print(f"  {sum(1 for r in rows if r['high'])} attempt(s) with high-severity flags",
          file=sys.stderr)
    print(f"  {sum(1 for r in rows if r['n_flags'])} attempt(s) with ≥1 flag",
          file=sys.stderr)


if __name__ == "__main__":
    main()
