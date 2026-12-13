import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIGEST = ROOT / "tools" / "digest.py"
VECTORS = ROOT / "tools" / "test_vectors.py"


def run(tool, *args):
    return subprocess.run([sys.executable, str(tool), *[str(a) for a in args]],
                          capture_output=True, text=True)


class DigestAndVectorTests(unittest.TestCase):
    def test_skipped_reason_proposals_and_queued_vectors(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            evidence = base / "boundary.txt"
            evidence.write_text("failure at 5", encoding="utf-8")
            events = base / "events.jsonl"
            records = [
                {"job": "bench-build", "status": "done", "evidence": "b.json"},
                {"job": "HIL nightly run", "status": "skipped", "reason": "target offline"},
                {"job": "boundary regression", "status": "failed", "reason": "failure at boundary 5"},
            ]
            events.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
            events_before = events.read_bytes()

            failure = base / "failure.json"
            failure.write_text(json.dumps({
                "boundary": 5, "observation": "off-by-one at 5", "evidence": str(evidence),
            }), encoding="utf-8")
            queue = base / "vectors.jsonl"
            vectors_result = run(VECTORS, "--failure", failure, "--queue", queue)
            self.assertEqual(vectors_result.returncode, 0, vectors_result.stdout + vectors_result.stderr)
            queued = [json.loads(line) for line in queue.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(queued), 3)
            self.assertEqual(queued[0]["id"], "TV-001")
            self.assertTrue(all(v["approval"] == "pending" and not v["applied"] for v in queued))
            self.assertEqual(queued[0]["evidence_sha256"], hashlib.sha256(evidence.read_bytes()).hexdigest())

            digest = base / "digest.md"
            result = run(DIGEST, "--events", events, "--vectors", queue,
                         "--out", digest, "--date", "2026-12-12")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            text = digest.read_text(encoding="utf-8")
            self.assertIn("## Skipped Jobs", text)
            self.assertIn("HIL nightly run: target offline", text)
            self.assertIn("## Tomorrow's experiments", text)
            self.assertIn("boundary regression", text)
            self.assertIn("TV-001", text)
            self.assertIn("No Job was retried by this Digest", text)
            self.assertEqual(events.read_bytes(), events_before)

    def test_missing_evidence_blocks_vector_proposal(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            failure = base / "failure.json"
            failure.write_text(json.dumps({"boundary": 3, "evidence": str(base / "missing.txt")}),
                               encoding="utf-8")
            result = run(VECTORS, "--failure", failure, "--queue", base / "vectors.jsonl")
            self.assertEqual(result.returncode, 1)
            self.assertIn("Evidence is missing", result.stderr)


if __name__ == "__main__":
    unittest.main()
