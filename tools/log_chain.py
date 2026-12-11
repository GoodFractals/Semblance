"""Append-only, hash-chained serial log for Worker Evidence.

Each record carries its sequence, predecessor hash, data, and a sha256 of the
canonical record without its own hash. Verification detects tampering with any
historical entry and reports the first broken sequence.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

GENESIS = "0" * 64


def digest(record: dict) -> str:
    canonical = json.dumps(record, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def load(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def append(path: Path, data: str) -> str:
    records = load(path)
    previous = records[-1]["hash"] if records else GENESIS
    record = {
        "seq": len(records) + 1,
        "ts": datetime.now(timezone.utc).isoformat(),
        "prev": previous,
        "data": data,
    }
    record["hash"] = digest(record)
    with path.open("a", encoding="utf-8", newline="") as handle:
        handle.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
    return record["hash"]


def verify(path: Path) -> list[str]:
    records = load(path)
    problems: list[str] = []
    previous = GENESIS
    for index, record in enumerate(records, start=1):
        expected_seq = index
        provided = record.get("hash", "")
        body = {key: value for key, value in record.items() if key != "hash"}
        if record.get("seq") != expected_seq:
            problems.append(f"seq {index}: expected {expected_seq}, got {record.get('seq')}")
        if record.get("prev") != previous:
            problems.append(f"seq {index}: broken predecessor link")
        if digest(body) != provided:
            problems.append(f"seq {index}: hash mismatch")
        previous = provided
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["append", "verify", "head"])
    parser.add_argument("--log", required=True, type=Path)
    parser.add_argument("--data", help="line text for append")
    args = parser.parse_args(argv)

    if args.action == "append":
        if args.data is None:
            parser.error("append requires --data")
        print(append(args.log, args.data))
        return 0
    if args.action == "head":
        records = load(args.log)
        print(records[-1]["hash"] if records else GENESIS)
        return 0
    problems = verify(args.log)
    if problems:
        for problem in problems:
            print(f"BROKEN {problem}", file=sys.stderr)
        return 1
    print(f"verified {len(load(args.log))} record(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
