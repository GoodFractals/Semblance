# Public repo boundary

This repository is public. The rule is simple: **code and decisions go here; real credentials and real topology do not.**

## Public here

- Architecture, ADRs, glossary, spec, and tickets
- Engine, agent layer, tests, and documentation
- Sanitized example configuration (`.env.example` with empty placeholders)
- Failure reports and evidence, with identifiers redacted

## Private, never here

- Filled `.env` files and any token, password, API key, or SSH key
- Real hostnames, IPs, domains, usernames, mount paths, and device inventory
- Logs and captures that may contain any of the above
- Real data, databases, backups, and state

## How this is enforced

- `.gitignore` excludes `.env`, `.env.*` (except `.env.example`), `secrets/`, `credentials/`, `config/local/`, key files, data/state directories, and logs.
- Before any commit or issue write, assume a value is sensitive until proven otherwise. Redact hostnames and paths in pasted logs, issue bodies, and screenshots.
- If a secret is ever committed, rotate it first, then purge it from history. Do not rely on deletion alone.

## Recommended deployment split

Keep a separate **private** repository (or local-only directory) for your real deployment configuration. The public repo stays a reference implementation that anyone can reproduce with their own values; your private side holds only what is specific to your home network.
