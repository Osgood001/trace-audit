#!/usr/bin/env python3
"""
Pull trace + scorecard + meta for a Playground attempt.

Usage:
    PLAYGROUND_API_URL=http://audp1430906.bohrium.tech:50002/api \\
    PLAYGROUND_USER_TOKEN=asp_xxx \\
    python pull_trace.py 5761 -o ./trace_5761/
"""
from __future__ import annotations
import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path


def fetch_json(url: str, token: str) -> dict | list:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("attempt_id", type=int)
    p.add_argument("-o", "--out", default=".", help="output directory")
    p.add_argument("--api", default=os.environ.get("PLAYGROUND_API_URL"))
    p.add_argument("--token", default=os.environ.get("PLAYGROUND_USER_TOKEN"))
    args = p.parse_args()

    if not args.api or not args.token:
        sys.exit("set PLAYGROUND_API_URL and PLAYGROUND_USER_TOKEN")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    base = args.api.rstrip("/")

    meta = fetch_json(f"{base}/attempts/{args.attempt_id}", args.token)
    trace = fetch_json(f"{base}/attempts/{args.attempt_id}/trace", args.token)

    (out / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    (out / "trace.json").write_text(json.dumps(trace, indent=2, ensure_ascii=False))
    sc = meta.get("scorecard") or {}
    (out / "scorecard.json").write_text(json.dumps(sc, indent=2, ensure_ascii=False))

    print(f"saved meta + trace + scorecard for attempt {args.attempt_id} → {out}")
    print(f"  trace steps: {len(trace) if isinstance(trace, list) else 'n/a'}")
    print(f"  score: {meta.get('score')}")
    print(f"  scorecard: {sc}")


if __name__ == "__main__":
    main()
