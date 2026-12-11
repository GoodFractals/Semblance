"""Record and verify a pinned build-input provenance bundle (ticket #9).

The bundle captures a commit, toolchain versions, hashes of every pinned input,
and a log-chain head. Verification re-hashes the inputs so the bundle is enough
to reconstruct the world the build ran in.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", ".venv", "venv"}
COMMANDS = {
    "python": [sys.executable, "--version"],
    "cmake": ["cmake", "--version"],
    "ninja": ["ninja", "--version"],
    "cc": ["cc", "--version"],
}


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def toolchain() -> dict[str, str]:
    versions = {}
    for name, command in COMMANDS.items():
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=10)
            output = (result.stdout or result.stderr).strip().splitlines()
            versions[name] = output[0] if output else "unavailable"
        except (OSError, subprocess.SubprocessError):
            versions[name] = "unavailable"
    return versions


def collect_inputs(root: Path, inputs: list[Path]) -> list[dict]:
    entries: list[dict] = []
    for raw in inputs:
        path = raw if raw.is_absolute() else root / raw
        if path.is_dir():
            files = sorted(p for p in path.rglob("*")
                           if p.is_file() and not (set(p.parts) & SKIP_DIRS))
        elif path.is_file():
            files = [path]
        else:
            files = []
        for item in files:
            name = str(item.relative_to(root)) if root in item.parents else str(item)
            entries.append({"path": name, "sha256": file_hash(item),
                            "bytes": item.stat().st_size})
    return entries


def git_commit(root: Path) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=10,
        )
        return result.stdout.strip() if result.returncode == 0 else "unavailable"
    except (OSError, subprocess.SubprocessError):
        return "unavailable"


def create(root: Path, inputs: list[Path], log_head: str | None, commit: str | None) -> dict:
    body = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "commit": commit or git_commit(root),
        "toolchain": toolchain(),
        "inputs": collect_inputs(root, inputs),
        "log_head": log_head,
    }
    body["bundle_hash"] = hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return body


def verify(bundle: dict, root: Path | None) -> list[str]:
    problems: list[str] = []
    recorded = bundle.get("bundle_hash", "")
    body = {key: value for key, value in bundle.items() if key != "bundle_hash"}
    actual = hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if recorded != actual:
        problems.append("bundle hash mismatch")
    if root is not None:
        for entry in bundle.get("inputs", []):
            path = Path(entry["path"])
            if not path.is_absolute():
                path = root / path
            if not path.is_file():
                problems.append(f"input missing: {entry['path']}")
            elif file_hash(path) != entry.get("sha256"):
                problems.append(f"input hash mismatch: {entry['path']}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["create", "verify"])
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--input", action="append", default=[], type=Path,
                        help="pinned file or directory; repeatable")
    parser.add_argument("--log-head", help="head hash from tools/log_chain.py")
    parser.add_argument("--commit", help="override git HEAD")
    args = parser.parse_args(argv)

    if args.action == "create":
        if not args.input:
            parser.error("create requires at least one --input")
        bundle = create(args.root, args.input, args.log_head, args.commit)
        args.bundle.write_text(
            json.dumps(bundle, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(f"wrote {args.bundle} with {len(bundle['inputs'])} pinned input(s)")
        return 0

    problems = verify(json.loads(args.bundle.read_text(encoding="utf-8")), args.root)
    if problems:
        for problem in problems:
            print(f"BROKEN {problem}", file=sys.stderr)
        return 1
    print("provenance verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
