# Tools

Small, dependency-free helpers for the Reference Build. These are intended to be
run as Jobs under the Agent's approval gate; none edits published text.

## `sanitize_reference.py`

Derives a sanitized tree from a private source tree (ticket #2):

```sh
py -3 tools/sanitize_reference.py --source <private-dir> --out <public-dir> --inventory <private-identifiers.txt>
```

It rewrites IPs, internal hostnames, Windows user paths, mount paths and
`SEMBLANCE_*` secrets. The inventory check fails closed: if any listed
identifier survives, the tool exits 2 and the output must not be published.

## `check_claims.py`

Blocks publishing when a claim has no hash-stamped Evidence (ticket #1):

```sh
py -3 tools/check_claims.py --ledger <claims.json> --root <evidence-root>
```

Ledger format:

```json
{
  "claims": [
    {
      "id": "C001",
      "statement": "A capability claim",
      "evidence": "relative/path/to/evidence.txt",
      "sha256": "<sha256 of that file>"
    }
  ]
}
```

Exit 1 means at least one claim is unsupported.

## `log_chain.py`

Append-only, hash-chained serial log for Worker Evidence (ticket #3):

```sh
py -3 tools/log_chain.py append --log serial.jsonl --data "link up"
py -3 tools/log_chain.py verify --log serial.jsonl
py -3 tools/log_chain.py head --log serial.jsonl
```

`verify` exits 1 and names the first broken sequence if a historical entry was
modified. `head` prints the hash to attach to a Ticket's Evidence bundle.

## `provenance.py`

Records and verifies a pinned build-input bundle (ticket #9):

```sh
py -3 tools/provenance.py create --root . --bundle provenance.json --input CMakeLists.txt --input src --log-head <head>
py -3 tools/provenance.py verify --bundle provenance.json --root .
```

The bundle captures the commit, detected toolchain versions, hashes of pinned
inputs, and the log-chain head. Cross-machine comparison is ticket #4 and waits
for the Worker.

## `build_container.py`

Ephemeral per-build container for deterministic toolchain work (ticket #17):

```sh
py -3 tools/build_container.py build --source <dir> --image <img>@sha256:<digest> --out build.json
py -3 tools/build_container.py compare --out build1.json --second build2.json
```

Inputs are copied into a fresh temporary directory and mounted there; the
Workstation working tree is never mounted. The image must be pinned by digest,
the container is removed after the run, and `compare` exits 1 unless artifact
hashes match, so determinism is measured, not claimed. Requires a running Docker
daemon for real builds; tests use a runner shim instead.

Run all tests with `py -3 -m unittest discover -s tests -v`.
