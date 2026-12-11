# Tools

Small, dependency-free helpers for the Reference Build. Both are intended to be
run as Jobs under the Agent's approval gate; neither edits published text.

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

Exit 1 means at least one claim is unsupported. Run the tests with
`py -3 -m unittest discover -s tests -v`.
