import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "tools" / "adversarial_review.py"
NEGATIVE = ROOT / "tools" / "negative_results.py"


def run(tool, *args):
    return subprocess.run([sys.executable, str(tool), *[str(a) for a in args]],
                          capture_output=True, text=True)


class ReviewerTests(unittest.TestCase):
    def test_unsupported_claim_and_overclaim_are_ticketed_read_only(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            evidence = base / "proof.txt"
            evidence.write_text("synthetic proof", encoding="utf-8")
            digest = hashlib.sha256(evidence.read_bytes()).hexdigest()
            ledger = base / "ledger.json"
            data = {"claims": [
                {"id": "C001", "statement": "A measured capability",
                 "evidence": "proof.txt", "sha256": digest},
                {"id": "C002", "statement": "An unsupported capability",
                 "evidence": "missing.txt", "sha256": digest},
                {"id": "C003", "statement": "This is guaranteed in all cases",
                 "evidence": "proof.txt", "sha256": digest},
            ]}
            ledger.write_text(json.dumps(data), encoding="utf-8")
            before = ledger.read_bytes()
            tickets = base / "tickets.jsonl"
            result = run(REVIEW, "--ledger", ledger, "--root", base, "--tickets", tickets)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            records = [json.loads(line) for line in tickets.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(records), 2)
            self.assertEqual({r["category"] for r in records}, {"unsupported", "untested-boundary"})
            self.assertIn("C002", [r["claim"] for r in records])
            self.assertTrue(all(not r["closed"] for r in records))
            self.assertEqual(ledger.read_bytes(), before)


class NegativeResultTests(unittest.TestCase):
    def make_record(self, base, **updates):
        evidence = base / "failed.txt"
        evidence.write_text("synthetic failure log", encoding="utf-8")
        record = {
            "experiment": "Synthetic cold-boot retry",
            "approach": "rebuild without a pinned source list",
            "result": "failed",
            "reason": "irreproducible artifact hash across two synthetic runs",
            "evidence": str(evidence),
            "sha256": hashlib.sha256(evidence.read_bytes()).hexdigest(),
        }
        record.update(updates)
        return record

    def test_failed_experiment_is_published_with_reason_and_chained(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            record_file = base / "record.json"
            record_file.write_text(json.dumps(self.make_record(base)), encoding="utf-8")
            archive = base / "archive.jsonl"
            run(NEGATIVE, "--record", record_file, "--archive", archive, "--publish")
            run(NEGATIVE, "--record", record_file, "--archive", archive, "--publish")
            records = [json.loads(line) for line in archive.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(records), 2)
            self.assertTrue(records[0]["published"])
            self.assertTrue(records[0]["reason"])
            self.assertEqual(records[0]["sha256"], hashlib.sha256((base / "failed.txt").read_bytes()).hexdigest())
            self.assertEqual(records[0]["prev"], "0" * 64)
            self.assertEqual(records[1]["prev"], records[0]["record_hash"])

    def test_success_missing_ack_and_private_detail_are_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            archive = base / "archive.jsonl"
            record_file = base / "record.json"
            good = self.make_record(base)
            record_file.write_text(json.dumps(good), encoding="utf-8")
            blocked = run(NEGATIVE, "--record", record_file, "--archive", archive)
            self.assertEqual(blocked.returncode, 1)
            self.assertIn("--publish", blocked.stderr)

            for updates in ({"result": "passed"},
                            {"reason": "leaked address 192.168.1.10"}):
                record_file.write_text(json.dumps(self.make_record(base, **updates)), encoding="utf-8")
                result = run(NEGATIVE, "--record", record_file, "--archive", archive, "--publish")
                self.assertEqual(result.returncode, 1)
            self.assertFalse(archive.exists())


if __name__ == "__main__":
    unittest.main()
