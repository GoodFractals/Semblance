"""Ephemeral per-build container for deterministic toolchain work (ticket #17).

Each build copies pinned inputs into a fresh temporary directory, runs the
compile inside a throwaway container, records artifact hashes and provenance,
then removes both the container and the temporary directory. The Workstation
working tree is never mounted into the container.

Determinism is never asserted on faith: `compare` hashes two build records and
only reports deterministic when the artifact hashes are identical.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", ".venv", "venv"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pinned_inputs(source: Path) -> dict[str, str]:
    files = sorted(p for p in source.rglob("*")
                   if p.is_file() and not (set(p.parts) & SKIP_DIRS))
    return {str(p.relative_to(source)).replace("\\", "/"): sha256(p) for p in files}


def command(runner: Path | None, image: str, *args: str) -> list[str]:
    base = [sys.executable, str(runner)] if runner else ["docker"]
    return [*base, *args]


def build(source: Path, image: str, compile_cmd: str, out: Path,
          runner: Path | None = None, log_head: str | None = None) -> dict:
    if "@sha256:" not in image:
        raise ValueError("image must be pinned by digest (@sha256:)")
    source = source.resolve()
    work = Path(tempfile.mkdtemp(prefix="semblance-ephemeral-"))
    try:
        target = work / "source"
        shutil.copytree(source, target, ignore=shutil.ignore_patterns(*SKIP_DIRS))
        (work / "artifacts").mkdir()
        cidfile = work / "container.id"
        mount = f"{work}:/work"
        argv = command(
            runner, image, "run", "--rm", "--cidfile", str(cidfile),
            "-v", mount, "-w", "/work", image, "sh", "-c", compile_cmd,
        )
        result = subprocess.run(argv, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"container build failed: {result.stderr.strip()}")
        cid = cidfile.read_text(encoding="utf-8").strip() if cidfile.exists() else ""
        inspect = subprocess.run(
            command(runner, image, "container", "inspect", cid),
            capture_output=True, text=True,
        ) if cid else None
        artifacts = {
            str(p.relative_to(work)).replace("\\", "/"): sha256(p)
            for p in sorted((work / "artifacts").rglob("*")) if p.is_file()
        }
        if not artifacts:
            raise RuntimeError("build produced no artifacts")
        record = {
            "image": image,
            "compile": compile_cmd,
            "inputs": pinned_inputs(source),
            "artifacts": artifacts,
            "log_head": log_head,
            "container_id": cid,
            "container_removed": bool(cid and inspect and inspect.returncode != 0),
            "workdir": str(work),
        }
        record["record_hash"] = hashlib.sha256(
            json.dumps(record, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return record
    finally:
        shutil.rmtree(work, ignore_errors=True)


def compare(first: dict, second: dict) -> tuple[bool, list[str]]:
    problems = []
    if first.get("artifacts") != second.get("artifacts"):
        problems.append("artifact hashes differ")
    if first.get("inputs") != second.get("inputs"):
        problems.append("pinned inputs differ")
    if first.get("image") != second.get("image"):
        problems.append("images differ")
    return (not problems), problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["build", "compare"])
    parser.add_argument("--source", type=Path, help="pinned source directory")
    parser.add_argument("--image", help="container image pinned by @sha256 digest")
    parser.add_argument("--compile", default="sh -c 'true'", help="compile command inside container")
    parser.add_argument("--out", type=Path, help="build record to write or first record for compare")
    parser.add_argument("--second", type=Path, help="second build record for compare")
    parser.add_argument("--runner", type=Path, help="test runner shim instead of the docker CLI")
    parser.add_argument("--log-head", help="log-chain head to attach")
    args = parser.parse_args(argv)

    if args.action == "build":
        if not args.source or not args.image or not args.out:
            parser.error("build requires --source, --image and --out")
        try:
            record = build(args.source, args.image, args.compile, args.out,
                           args.runner, args.log_head)
        except (ValueError, RuntimeError) as exc:
            print(f"BLOCKED {exc}", file=sys.stderr)
            return 1
        print(f"built {len(record['artifacts'])} artifact(s); "
              f"container removed: {record['container_removed']}")
        return 0

    if not args.out or not args.second:
        parser.error("compare requires --out and --second")
    first = json.loads(args.out.read_text(encoding="utf-8"))
    second = json.loads(args.second.read_text(encoding="utf-8"))
    same, problems = compare(first, second)
    if problems:
        for problem in problems:
            print(f"NOT DETERMINISTIC {problem}", file=sys.stderr)
        return 1
    print("deterministic: identical artifact hashes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
