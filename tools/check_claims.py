"""Verify that every published claim has hash-stamped Evidence.

A claim without an Evidence file, a sha256, or a matching hash is unsupported
and exits non-zero, so a publishing Job can be blocked on it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(ledger: Path, root: Path) -> list[str]:
    data = json.loads(ledger.read_text(encoding="utf-8"))
    problems: list[str] = []
    for claim in data.get("claims", []):
        cid = str(claim.get("id", "<missing-id>"))
        if not str(claim.get("statement", "")).strip():
            problems.append(f"{cid}: empty statement")
        evidence = str(claim.get("evidence", "")).strip()
        digest = str(claim.get("sha256", "")).strip().lower()
        if not evidence:
            problems.append(f"{cid}: no Evidence path")
            continue
        path = Path(evidence)
        if not path.is_absolute():
            path = root / path
        if not path.is_file():
            problems.append(f"{cid}: Evidence missing: {evidence}")
            continue
        if not digest:
            problems.append(f"{cid}: no sha256 recorded")
        elif digest != sha256(path):
            problems.append(f"{cid}: sha256 mismatch: {evidence}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", required=True, type=Path, help="claims JSON ledger")
    parser.add_argument("--root", type=Path, default=Path("."), help="base for relative Evidence paths")
    args = parser.parse_args(argv)

    problems = check(args.ledger, args.root)
    if problems:
        for problem in problems:
            print(f"UNSUPPORTED {problem}", file=sys.stderr)
        print(f"blocked: {len(problems)} unsupported claim(s)", file=sys.stderr)
        return 1
    print("all claims supported by hash-stamped Evidence")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
