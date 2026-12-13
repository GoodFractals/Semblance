import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "bisect_job.py"


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *[str(a) for a in args]],
                          capture_output=True, text=True)


class BisectTests(unittest.TestCase):
    def test_first_bad_commit_and_reproducer_are_ticketed(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            commits = [{"id": f"c{i}", "test": "pass" if i < 5 else "fail"} for i in range(8)]
            history = base / "history.json"
            history.write_text(json.dumps({"commits": commits, "reproducer": "pytest -k boundary"}),
                               encoding="utf-8")
            before = history.read_bytes()
            ticket = base / "tickets.jsonl"
            result = run("--history", history, "--ticket", ticket, "--id", "BISECT-TEST")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            records = [json.loads(line) for line in ticket.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(records), 1)
            record = records[0]
            self.assertEqual(record["first_bad"], "c5")
            self.assertEqual(record["reproducer"], "pytest -k boundary")
            self.assertIn("pytest -k boundary", record["body"])
            self.assertEqual(record["evidence_sha256"], __import__("hashlib").sha256(before).hexdigest())
            self.assertFalse(record["fix_applied"])
            self.assertLess(record["probes"], 8)
            self.assertEqual(history.read_bytes(), before)

    def test_no_good_baseline_blocks(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            history = base / "history.json"
            history.write_text(json.dumps({"commits": [{"id": "c0", "test": "fail"}]}), encoding="utf-8")
            result = run("--history", history, "--ticket", base / "tickets.jsonl")
            self.assertEqual(result.returncode, 1)
            self.assertIn("no known-good baseline", result.stderr)


if __name__ == "__main__":
    unittest.main()
