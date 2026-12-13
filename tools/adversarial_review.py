"""Read-only adversarial reviewer that tickets unsupported claims (ticket #10).

A second persona whose only job is to break self-reported evidence: it checks
claims against hash-stamped Evidence and probes absolute language for untested
boundaries. It appends Ticket drafts and never edits claims or closes Tickets.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from check_claims import check
from joblib import append_jsonl, file_hash, read_jsonl, seal

ABSOLUTE = ("guaranteed", "always", "never", "zero data loss", "cannot fail", "all cases", "every case")


def review(ledger: Path, root: Path) -> list[dict]:
    data = json.loads(ledger.read_text(encoding="utf-8"))
    claims = data.get("claims", [])
    findings: dict[tuple[str, str], dict] = {}

    for problem in check(ledger, root):
        claim_id = problem.split(":", 1)[0]
        findings[(claim_id, "unsupported")] = {
            "claim": claim_id,
            "category": "unsupported",
            "problem": problem,
        }
    for claim in claims:
        claim_id = str(claim.get("id", "<missing-id>"))
        statement = str(claim.get("statement", "")).lower()
        for word in ABSOLUTE:
            if word in statement and (claim_id, "unsupported") not in findings:
                findings[(claim_id, "untested-boundary")] = {
                    "claim": claim_id,
                    "category": "untested-boundary",
                    "problem": f"absolute language {word!r} without a boundary test",
                }
                break
    return list(findings.values())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--tickets", required=True, type=Path, help="JSONL Ticket drafts to append")
    args = parser.parse_args(argv)

    before = file_hash(args.ledger)
    try:
        findings = review(args.ledger, args.root)
    except (OSError, ValueError, KeyError) as exc:
        print(f"BLOCKED {exc}", file=sys.stderr)
        return 1
    if file_hash(args.ledger) != before:
        print("BLOCKED ledger was modified", file=sys.stderr)
        return 1

    existing = read_jsonl(args.tickets)
    next_number = len(existing) + 1
    for finding in findings:
        ticket = {
            "id": f"REV-{next_number:03d}",
            "title": f"{finding['category']}: claim {finding['claim']}",
            "body": finding["problem"],
            "claim": finding["claim"],
            "category": finding["category"],
            "severity": "blocking" if finding["category"] == "unsupported" else "review",
            "closed": False,
        }
        append_jsonl(args.tickets, seal(ticket))
        next_number += 1
    print(f"reviewed {len(findings)} finding(s); ledger unchanged")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
