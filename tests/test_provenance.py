import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "provenance.py"


def run(*args):
    return subprocess.run(
        [sys.executable, str(TOOL), *[str(a) for a in args]],
        capture_output=True, text=True,
    )


class ProvenanceTests(unittest.TestCase):
    def test_bundle_records_inputs_and_verifies(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            (base / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.13)\n", encoding="utf-8")
            src = base / "src"
            src.mkdir()
            (src / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")
            bundle = base / "provenance.json"
            created = run("create", "--root", base, "--bundle", bundle,
                          "--input", "CMakeLists.txt", "--input", "src",
                          "--commit", "test-commit", "--log-head", "abc123")
            self.assertEqual(created.returncode, 0, created.stdout + created.stderr)
            data = json.loads(bundle.read_text(encoding="utf-8"))
            self.assertEqual(data["commit"], "test-commit")
            self.assertEqual(data["log_head"], "abc123")
            self.assertEqual(len(data["inputs"]), 2)
            verified = run("verify", "--bundle", bundle, "--root", base)
            self.assertEqual(verified.returncode, 0, verified.stdout + verified.stderr)

    def test_tampered_input_and_bundle_are_detected(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            pinned = base / "pinned.txt"
            pinned.write_text("original", encoding="utf-8")
            bundle = base / "provenance.json"
            run("create", "--root", base, "--bundle", bundle,
                "--input", "pinned.txt", "--commit", "test-commit")
            pinned.write_text("tampered", encoding="utf-8")
            result = run("verify", "--bundle", bundle, "--root", base)
            self.assertEqual(result.returncode, 1)
            self.assertIn("input hash mismatch", result.stderr)
            bundle.write_text("{}", encoding="utf-8")
            result = run("verify", "--bundle", bundle, "--root", base)
            self.assertEqual(result.returncode, 1)


if __name__ == "__main__":
    unittest.main()
