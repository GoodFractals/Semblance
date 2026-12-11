import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SANITIZER = ROOT / "tools" / "sanitize_reference.py"
CLAIMS = ROOT / "tools" / "check_claims.py"


class SanitizerTests(unittest.TestCase):
    def test_sanitizes_and_fails_closed_on_inventory_match(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            source = base / "private"
            source.mkdir()
            (source / "config.env").write_text(
                "SEMBLANCE_HOST=m4800.internal\n"
                "SEMBLANCE_API_TOKEN=supersecret\n"
                "BACKUP_IP=10.0.0.5\n",
                encoding="utf-8",
            )
            (source / "notes.md").write_text(
                "Mount is /mnt/home-system on C:\\Users\\Windows 10\\OneDrive. "
                "Peer is pi400.lan.\n",
                encoding="utf-8",
            )
            inventory = base / "inventory.txt"
            inventory.write_text(
                "m4800.internal\npi400.lan\n10.0.0.5\nsupersecret\n"
                "C:\\Users\\Windows 10\n/mnt/home-system\n",
                encoding="utf-8",
            )
            out = base / "public"
            result = subprocess.run(
                [sys.executable, str(SANITIZER), "--source", str(source),
                 "--out", str(out), "--inventory", str(inventory)],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            sanitized = "\n".join(
                p.read_text(encoding="utf-8")
                for p in sorted(out.rglob("*")) if p.is_file()
            )
            for token in inventory.read_text(encoding="utf-8").splitlines():
                self.assertNotIn(token, sanitized)
            self.assertIn("192.0.2.1", sanitized)
            self.assertIn("REDACTED", sanitized)
            self.assertIn("node-a.example.invalid", sanitized)

    def test_unlisted_private_string_still_blocks(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            source = base / "private"
            source.mkdir()
            (source / "notes.md").write_text(
                "Internal codename: UNIQUE_PRIVATE_STRING\n", encoding="utf-8"
            )
            inventory = base / "inventory.txt"
            inventory.write_text("UNIQUE_PRIVATE_STRING\n", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(SANITIZER), "--source", str(source),
                 "--out", str(base / "public"), "--inventory", str(inventory)],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("LEAK", result.stderr)


class ClaimsTests(unittest.TestCase):
    def test_unsupported_claim_blocks_publishing(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            evidence = base / "c001.txt"
            evidence.write_text("experiment result", encoding="utf-8")
            digest = hashlib.sha256(evidence.read_bytes()).hexdigest()
            ledger = base / "claims.json"
            ledger.write_text(json.dumps({"claims": [
                {"id": "C001", "statement": "Supported claim",
                 "evidence": "c001.txt", "sha256": digest},
                {"id": "C002", "statement": "Unsupported claim",
                 "evidence": "missing.txt", "sha256": "0" * 64},
            ]}), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(CLAIMS), "--ledger", str(ledger),
                 "--root", str(base)],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("C002", result.stdout + result.stderr)

    def test_valid_ledger_passes(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            evidence = base / "c001.txt"
            evidence.write_text("experiment result", encoding="utf-8")
            digest = hashlib.sha256(evidence.read_bytes()).hexdigest()
            ledger = base / "claims.json"
            ledger.write_text(json.dumps({"claims": [
                {"id": "C001", "statement": "Supported claim",
                 "evidence": "c001.txt", "sha256": digest},
            ]}), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(CLAIMS), "--ledger", str(ledger),
                 "--root", str(base)],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
