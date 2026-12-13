"""Publish failed approaches as first-class, hash-chained Evidence (ticket #11).

Only synthetic or deliberately published detail is accepted. Real-looking IPs,
Windows user paths and SEMBLANCE_* secrets are rejected so a negative result
cannot leak the private topology it describes.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from joblib import append_jsonl, file_hash, read_jsonl, seal

GENESIS = "0" * 64
NEGATIVE = {"failed", "abandoned", "unmet"}
LEAK = (
    re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b"),
    re.compile(r"[A-Za-z]:\\Users\\", re.IGNORECASE),
    re.compile(r"SEMBLANCE_[A-Za-z0-9_]+"),
)


def validate(record: dict, root: Path) -> str | None:
    if str(record.get("result", "")).strip().lower() not in NEGATIVE:
        return "result must be failed, abandoned or unmet"
    if not str(record.get("reason", "")).strip():
        return "abandonment reason is required"
    evidence = Path(str(record.get("evidence", "")))
    if not evidence.is_absolute():
        evidence = root / evidence
    if not evidence.is_file():
        return "Evidence file is missing"
    digest = str(record.get("sha256", "")).strip().lower()
    if digest != file_hash(evidence):
        return "Evidence sha256 mismatch"
    blob = json.dumps({key: record.get(key, "") for key in
                       ("experiment", "approach", "result", "reason")}, sort_keys=True).lower()
    for pattern in LEAK:
        if pattern.search(blob):
            return "record contains private-looking detail"
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", required=True, type=Path)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--publish", action="store_true", help="acknowledge deliberate publication")
    args = parser.parse_args(argv)

    if not args.publish:
        print("BLOCKED publication requires --publish acknowledgement", file=sys.stderr)
        return 1
    try:
        record = json.loads(args.record.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"BLOCKED {exc}", file=sys.stderr)
        return 1
    error = validate(record, args.root)
    if error:
        print(f"BLOCKED {error}", file=sys.stderr)
        return 1

    previous = read_jsonl(args.archive)
    entry = {
        "experiment": str(record.get("experiment", "")),
        "approach": str(record.get("approach", "")),
        "result": str(record.get("result", "")),
        "reason": str(record.get("reason", "")),
        "evidence": str(record.get("evidence", "")),
        "sha256": str(record.get("sha256", "")).lower(),
        "published": True,
        "published_at": datetime.now(timezone.utc).isoformat(),
        "prev": previous[-1]["record_hash"] if previous else GENESIS,
    }
    append_jsonl(args.archive, seal(entry))
    print(f"published negative result: {entry['experiment']} ({entry['result']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
