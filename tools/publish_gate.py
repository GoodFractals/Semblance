"""Publish Job that gates a target document on hash-stamped claims (ticket #1).

This is the Job the claims ledger blocks. It reports an allow/deny decision and
writes that decision as Evidence. It never edits published text, with or without
approval, so a denial cannot silently become a publication.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from check_claims import check
from joblib import file_hash, seal


def gate(ledger: Path, root: Path, target: Path) -> dict:
    problems = check(ledger, root)
    if not target.is_file():
        problems.append(f"target missing: {target}")
    decision = {
        "target": str(target),
        "target_sha256": file_hash(target) if target.is_file() else "",
        "ledger": str(ledger),
        "ledger_sha256": file_hash(ledger),
        "allowed": not problems,
        "problems": problems,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
    return seal(decision)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--target", required=True, type=Path, help="document to publish")
    parser.add_argument("--decision", required=True, type=Path, help="decision Evidence JSON to write")
    args = parser.parse_args(argv)

    before = file_hash(args.target) if args.target.is_file() else None
    try:
        decision = gate(args.ledger, args.root, args.target)
    except (OSError, ValueError, KeyError) as exc:
        print(f"BLOCKED {exc}", file=sys.stderr)
        return 1
    after = file_hash(args.target) if args.target.is_file() else None
    if before != after:
        print("BLOCKED target was modified", file=sys.stderr)
        return 1

    args.decision.parent.mkdir(parents=True, exist_ok=True)
    args.decision.write_text(json.dumps(decision, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if decision["allowed"]:
        print(f"allowed: {args.target} (sha256 {decision['target_sha256']})")
        return 0
    for problem in decision["problems"]:
        print(f"UNSUPPORTED {problem}", file=sys.stderr)
    print(f"blocked: {len(decision['problems'])} unsupported claim(s)", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
