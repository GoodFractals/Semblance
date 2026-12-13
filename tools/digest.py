"""Daily Digest: completed, skipped and failed Jobs, plus tomorrow's candidates.

Skipped work is reported with its reason so absence is auditable (ticket #6).
The Digest ends with ranked experiment proposals drawn from unresolved evidence
(ticket #14). It is plain reporting: it never retries a skipped Job.
"""
from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from joblib import read_jsonl


def render(events: list[dict], vectors: list[dict], day: str) -> str:
    done = [e for e in events if e.get("status") == "done"]
    skipped = [e for e in events if e.get("status") == "skipped"]
    failed = [e for e in events if e.get("status") == "failed"]
    lines = [f"# Daily Digest - {day}", ""]

    lines.append("## Completed Jobs")
    lines.append("")
    lines.extend(f"- {e.get('job', '<unnamed>')}: evidence {e.get('evidence', 'none')}" for e in done) or ["- none"]
    lines.append("")

    lines.append("## Skipped Jobs")
    lines.append("")
    lines.extend(
        f"- {e.get('job', '<unnamed>')}: {e.get('reason', 'no reason recorded')}"
        for e in skipped
    ) or ["- none"]
    lines.append("")

    lines.append("## Failed Jobs")
    lines.append("")
    lines.extend(
        f"- {e.get('job', '<unnamed>')}: {e.get('reason', 'no reason recorded')}"
        for e in failed
    ) or ["- none"]
    lines.append("")

    lines.append("## Queued test vectors (pending approval)")
    lines.append("")
    lines.extend(f"- {v.get('id', '<unnamed>')}: {v.get('vector', 'no vector')}" for v in vectors) or ["- none"]
    lines.append("")

    lines.append("## Tomorrow's experiments (proposals only)")
    lines.append("")
    proposals = []
    for event in failed:
        proposals.append(
            f"Re-run {event.get('job', '<unnamed>')} with a reduced reproducer; "
            f"unresolved: {event.get('reason', 'unknown failure')}"
        )
    for event in skipped:
        proposals.append(
            f"Resolve the blocker for {event.get('job', '<unnamed>')} before retrying; "
            f"reason: {event.get('reason', 'unknown blocker')}"
        )
    for vector in vectors:
        proposals.append(
            f"Adopt vector {vector.get('id', '<unnamed>')} after human approval: "
            f"{vector.get('vector', 'no vector')}"
        )
    lines.extend(f"{i}. {item}" for i, item in enumerate(proposals, 1)) or ["1. none"]
    lines.append("")
    lines.append("No Job was retried by this Digest. Proposals require human approval.")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events", required=True, type=Path)
    parser.add_argument("--vectors", type=Path, help="optional queued test vectors JSONL")
    parser.add_argument("--out", type=Path, help="write Digest here; defaults to stdout")
    parser.add_argument("--date", default=date.today().isoformat())
    args = parser.parse_args(argv)

    text = render(read_jsonl(args.events), read_jsonl(args.vectors) if args.vectors else [], args.date)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
