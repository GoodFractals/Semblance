"""Bisect a synthetic failure history and attach a propose-only Ticket (ticket #5).

The Job reads a commit history with pass/fail results, binary-searches for the
first bad commit, and writes a Ticket draft carrying the reproducer and the
Evidence hash. It never applies, reverts, or force-pushes a fix.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from joblib import append_jsonl, file_hash, seal


def status(commits: list[dict], index: int) -> str:
    return str(commits[index].get("test", "pass")).strip().lower()


def bisect(commits: list[dict]) -> tuple[str | None, int, str | None]:
    if not commits:
        return None, 0, "empty history"
    if status(commits, 0) != "pass":
        return None, 0, "no known-good baseline: first commit fails"
    if status(commits, len(commits) - 1) != "fail":
        return None, 0, "no failing commit in history"
    low, high, probes = 0, len(commits) - 1, 0
    while high - low > 1:
        mid = (low + high) // 2
        probes += 1
        if status(commits, mid) == "pass":
            low = mid
        else:
            high = mid
    return str(commits[high].get("id", f"index-{high}")), probes, None


def make_ticket(history: Path, ticket_id: str) -> tuple[dict | None, str | None]:
    data = json.loads(history.read_text(encoding="utf-8"))
    commits = data.get("commits", [])
    first_bad, probes, error = bisect(commits)
    if error:
        return None, error
    reproducer = str(data.get("reproducer", "run the recorded regression command"))
    ticket = {
        "id": ticket_id,
        "title": f"Bisect: first bad commit {first_bad}",
        "body": (
            f"First bad commit: {first_bad}. "
            f"Reproducer: {reproducer}. "
            f"Evidence: {history.name} (sha256 {file_hash(history)}). "
            f"Bisect probes: {probes}. "
            "Proposal only: no fix applied, reverted, or pushed."
        ),
        "first_bad": first_bad,
        "reproducer": reproducer,
        "evidence": str(history),
        "evidence_sha256": file_hash(history),
        "probes": probes,
        "fix_applied": False,
    }
    return seal(ticket), None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", required=True, type=Path)
    parser.add_argument("--ticket", required=True, type=Path, help="JSONL Ticket draft to append")
    parser.add_argument("--id", default="BISECT-001")
    args = parser.parse_args(argv)

    before = file_hash(args.history)
    try:
        ticket, error = make_ticket(args.history, args.id)
    except (OSError, ValueError, KeyError) as exc:
        print(f"BLOCKED {exc}", file=sys.stderr)
        return 1
    if error:
        print(f"BLOCKED {error}", file=sys.stderr)
        return 1
    if file_hash(args.history) != before:
        print("BLOCKED history was modified", file=sys.stderr)
        return 1
    append_jsonl(args.ticket, ticket)
    print(f"ticket {ticket['id']}: first bad {ticket['first_bad']} "
          f"({ticket['probes']} probes), reproducer attached")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
