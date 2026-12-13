"""Propose test vectors from a measured boundary failure (ticket #8).

Vectors are appended to a queue with approval pending. Nothing is injected into
running firmware and nothing is adopted until a human approves it.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from joblib import append_jsonl, file_hash, read_jsonl, seal


def propose(boundary, step: float = 1.0) -> list[str]:
    if isinstance(boundary, (int, float)) and not isinstance(boundary, bool):
        return [
            f"input {boundary - step} (below boundary)",
            f"input {boundary} (at boundary)",
            f"input {boundary + step} (above boundary)",
        ]
    text = str(boundary)
    return [f"input below {text}", f"input at {text}", f"input above {text}"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--failure", required=True, type=Path)
    parser.add_argument("--queue", required=True, type=Path, help="JSONL vector queue to append")
    parser.add_argument("--step", type=float, default=1.0)
    args = parser.parse_args(argv)

    try:
        data = json.loads(args.failure.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"BLOCKED {exc}", file=sys.stderr)
        return 1
    boundary = data.get("boundary")
    if boundary is None:
        print("BLOCKED failure has no boundary", file=sys.stderr)
        return 1
    evidence = Path(str(data.get("evidence", "")))
    if not evidence.is_file():
        print("BLOCKED failure Evidence is missing", file=sys.stderr)
        return 1

    existing = read_jsonl(args.queue)
    next_number = len(existing) + 1
    for vector in propose(boundary, args.step):
        record = {
            "id": f"TV-{next_number:03d}",
            "boundary": boundary,
            "vector": vector,
            "observation": str(data.get("observation", "")),
            "evidence": str(evidence),
            "evidence_sha256": file_hash(evidence),
            "approval": "pending",
            "applied": False,
        }
        append_jsonl(args.queue, seal(record))
        next_number += 1
    print(f"queued {len(propose(boundary, args.step))} proposed vector(s), approval pending")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
