"""Derive a sanitized Reference Build tree from a private source tree.

Only synthetic output is written. If a private inventory is supplied, the tool
fails closed when any listed identifier survives sanitization.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

TEXT_SUFFIXES = {
    ".md", ".txt", ".env", ".json", ".yaml", ".yml", ".py",
    ".csv", ".html", ".toml", ".ini", ".cfg",
}

IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
HOST_RE = re.compile(r"\b[A-Za-z0-9-]+\.(?:internal|local|lan)\b", re.I)
WIN_USER_RE = re.compile(r"[A-Za-z]:\\Users\\[^\\\s\"']+")
MOUNT_RE = re.compile(r"/mnt/[A-Za-z0-9_-]+")
SECRET_RE = re.compile(
    r"(?im)^(SEMBLANCE_[A-Z0-9_]*(?:TOKEN|PASSWORD|KEY|SECRET)\s*=\s*).+$"
)


def sanitize(text: str) -> str:
    ips: dict[str, str] = {}
    hosts: dict[str, str] = {}

    def ip_sub(match: re.Match[str]) -> str:
        raw = match.group(0)
        if raw not in ips:
            ips[raw] = f"192.0.2.{len(ips) + 1}"
        return ips[raw]

    def host_sub(match: re.Match[str]) -> str:
        raw = match.group(0)
        if raw not in hosts:
            hosts[raw] = f"node-{chr(ord('a') + len(hosts))}.example.invalid"
        return hosts[raw]

    text = IP_RE.sub(ip_sub, text)
    text = HOST_RE.sub(host_sub, text)
    text = WIN_USER_RE.sub(lambda m: m.group(0)[:2] + r"\Users\operator", text)
    text = MOUNT_RE.sub("/mnt/storage-target", text)
    text = SECRET_RE.sub(lambda m: m.group(1) + "REDACTED", text)
    return text


def derive(source: Path, out: Path) -> list[Path]:
    written = []
    for path in sorted(source.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        if out in path.parents:
            continue
        target = out / path.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        original = path.read_text(encoding="utf-8", errors="replace")
        with target.open("w", encoding="utf-8", newline="") as handle:
            handle.write(sanitize(original))
        written.append(target)
    return written


def check_inventory(files: list[Path], inventory: Path | None) -> list[tuple[str, str]]:
    if inventory is None:
        return []
    tokens = [line.strip() for line in inventory.read_text(encoding="utf-8").splitlines()]
    tokens = [token for token in tokens if token]
    leaks = []
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        for token in tokens:
            if token in text:
                leaks.append((str(path), token))
    return leaks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="private source tree")
    parser.add_argument("--out", required=True, type=Path, help="sanitized output tree")
    parser.add_argument("--inventory", type=Path, help="newline-separated private identifiers")
    args = parser.parse_args(argv)

    if not args.source.is_dir():
        print(f"error: source not found: {args.source}", file=sys.stderr)
        return 2
    written = derive(args.source, args.out)
    leaks = check_inventory(written, args.inventory)
    if leaks:
        for path, token in leaks:
            print(f"LEAK {path}: {token}", file=sys.stderr)
        print(f"failed closed: {len(leaks)} private identifier(s) survived", file=sys.stderr)
        return 2
    print(f"sanitized {len(written)} file(s) into {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
