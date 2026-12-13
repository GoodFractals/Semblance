import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "build_container.py"
IMAGE = "gcc:12.2.0@sha256:1111111111111111111111111111111111111111111111111111111111111111"

SHIM = '''import sys
from pathlib import Path

args = sys.argv[1:]
if args[0] == "container":
    print("Error: No such container", file=sys.stderr)
    raise SystemExit(1)
if args[0] != "run":
    raise SystemExit(2)
cidfile = None
host = None
for i, arg in enumerate(args):
    if arg == "--cidfile":
        cidfile = Path(args[i + 1])
    if arg == "-v":
        host = args[i + 1].rsplit(":", 1)[0]
Path(cidfile).write_text("fake-cid-123", encoding="utf-8")
artifacts = Path(host) / "artifacts"
artifacts.mkdir(exist_ok=True)
(artifacts / "hello.txt").write_text("artifact-v1\\n", encoding="utf-8")
'''


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *[str(a) for a in args]],
                          capture_output=True, text=True)


class EphemeralBuildTests(unittest.TestCase):
    def test_two_builds_are_identical_and_container_is_removed(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            source = base / "source"
            source.mkdir()
            (source / "main.c").write_text("int main(void){return 0;}\\n", encoding="utf-8")
            shim = base / "docker_shim.py"
            shim.write_text(SHIM, encoding="utf-8")
            first, second = base / "a.json", base / "b.json"
            for out in (first, second):
                result = run("build", "--source", source, "--image", IMAGE,
                             "--out", out, "--runner", shim, "--log-head", "abc123")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            a = json.loads(first.read_text(encoding="utf-8"))
            b = json.loads(second.read_text(encoding="utf-8"))
            self.assertEqual(a["artifacts"], b["artifacts"])
            self.assertEqual(a["log_head"], "abc123")
            self.assertIn("main.c", a["inputs"])
            self.assertTrue(a["container_removed"])
            self.assertFalse(Path(a["workdir"]).exists())
            compared = run("compare", "--out", first, "--second", second)
            self.assertEqual(compared.returncode, 0, compared.stdout + compared.stderr)
            self.assertIn("deterministic", compared.stdout)

    def test_unpinned_image_and_hash_mismatch_are_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            source = base / "source"
            source.mkdir()
            (source / "main.c").write_text("int main(void){return 0;}\\n", encoding="utf-8")
            shim = base / "docker_shim.py"
            shim.write_text(SHIM, encoding="utf-8")
            unpinned = run("build", "--source", source, "--image", "gcc:12.2.0",
                           "--out", base / "bad.json", "--runner", shim)
            self.assertEqual(unpinned.returncode, 1)
            self.assertIn("pinned by digest", unpinned.stderr)
            first, second = base / "a.json", base / "b.json"
            for out in (first, second):
                run("build", "--source", source, "--image", IMAGE,
                    "--out", out, "--runner", shim)
            data = json.loads(second.read_text(encoding="utf-8"))
            data["artifacts"]["artifacts/hello.txt"] = "different"
            second.write_text(json.dumps(data), encoding="utf-8")
            compared = run("compare", "--out", first, "--second", second)
            self.assertEqual(compared.returncode, 1)
            self.assertIn("artifact hashes differ", compared.stderr)


if __name__ == "__main__":
    unittest.main()
