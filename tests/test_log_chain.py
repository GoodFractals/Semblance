import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "log_chain.py"


def run(*args):
    return subprocess.run(
        [sys.executable, str(TOOL), *[str(a) for a in args]],
        capture_output=True, text=True,
    )


class LogChainTests(unittest.TestCase):
    def test_chain_verifies_and_head_is_last_hash(self):
        with tempfile.TemporaryDirectory() as td:
            log = Path(td) / "serial.jsonl"
            for line in ("boot", "link up", "message delivered"):
                self.assertEqual(run("append", "--log", log, "--data", line).returncode, 0)
            verified = run("verify", "--log", log)
            self.assertEqual(verified.returncode, 0, verified.stdout + verified.stderr)
            self.assertIn("verified 3 record(s)", verified.stdout)
            head = run("head", "--log", log).stdout.strip()
            last = json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
            self.assertEqual(head, last["hash"])

    def test_tampered_history_is_detected(self):
        with tempfile.TemporaryDirectory() as td:
            log = Path(td) / "serial.jsonl"
            for line in ("boot", "link up", "message delivered"):
                run("append", "--log", log, "--data", line)
            lines = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()]
            lines[1]["data"] = "tampered"
            log.write_text("\n".join(json.dumps(x) for x in lines) + "\n", encoding="utf-8")
            result = run("verify", "--log", log)
            self.assertEqual(result.returncode, 1)
            self.assertIn("seq 2", result.stderr)


if __name__ == "__main__":
    unittest.main()
