import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "publish_gate.py"


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *[str(a) for a in args]],
                          capture_output=True, text=True)


class PublishGateTests(unittest.TestCase):
    def test_unsupported_claim_blocks_and_records_decision(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            evidence = base / "proof.txt"
            evidence.write_text("synthetic proof", encoding="utf-8")
            digest = hashlib.sha256(evidence.read_bytes()).hexdigest()
            ledger = base / "ledger.json"
            ledger.write_text(json.dumps({"claims": [
                {"id": "C001", "statement": "Supported claim",
                 "evidence": "proof.txt", "sha256": digest},
                {"id": "C002", "statement": "Unsupported claim",
                 "evidence": "missing.txt", "sha256": digest},
            ]}), encoding="utf-8")
            target = base / "README.md"
            target.write_text("synthetic reference build", encoding="utf-8")
            before = target.read_bytes()
            decision = base / "decision.json"
            result = run("--ledger", ledger, "--root", base, "--target", target, "--decision", decision)
            self.assertEqual(result.returncode, 1)
            self.assertIn("UNSUPPORTED C002", result.stderr)
            data = json.loads(decision.read_text(encoding="utf-8"))
            self.assertFalse(data["allowed"])
            self.assertTrue(any("C002" in p for p in data["problems"]))
            self.assertEqual(data["target_sha256"], hashlib.sha256(before).hexdigest())
            self.assertTrue(data["record_hash"])
            self.assertEqual(target.read_bytes(), before)

    def test_supported_claims_allow_publish_without_editing(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            evidence = base / "proof.txt"
            evidence.write_text("synthetic proof", encoding="utf-8")
            ledger = base / "ledger.json"
            ledger.write_text(json.dumps({"claims": [{
                "id": "C001", "statement": "Supported claim",
                "evidence": "proof.txt",
                "sha256": hashlib.sha256(evidence.read_bytes()).hexdigest(),
            }]}), encoding="utf-8")
            target = base / "README.md"
            target.write_text("synthetic reference build", encoding="utf-8")
            before = target.read_bytes()
            decision = base / "decision.json"
            result = run("--ledger", ledger, "--root", base, "--target", target, "--decision", decision)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue(json.loads(decision.read_text(encoding="utf-8"))["allowed"])
            self.assertEqual(target.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
