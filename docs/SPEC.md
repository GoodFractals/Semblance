# Semblance Specification

Semblance is the whole system: you, the Assistant, your Workstation, the Home System, and your firmware workflow — a dependable home server and NAS by default, with an agentic layer on top. This records the settled design. Vocabulary lives in `../GLOSSARY.md`; binding decisions live in `adr/`.

## Topology

| Role | Machine | Purpose |
| --- | --- | --- |
| Workstation | Dell Optiplex Micro 7060 (i7-8700T, 32 GB DDR4, 1 TB 970 EVO Plus) | Where you work; hosts the Agent. Interactive builds stay here. |
| Worker | Dell m4800 (16 GB DDR3) | Always-on machine for unattended verification and ops Jobs. |
| Storage Target | Raspberry Pi 400 with SSD/HDD | NAS and on-site backup copy. |
| Offsite | S3-compatible object store with versioning | The "1 offsite"; provider deliberately undecided. |

**3-2-1:** three copies — Workstation primary, Storage Target on-site, cloud offsite; two media — local disks and object storage; one offsite. The Worker runs verification Jobs and is not counted as a backup copy. A safety-deposit disk is an optional later second offsite leg.

## Foundation first

The server and NAS must stand on their own before any agency is added. The Agentic Layer automates a working Foundation; it does not replace it.

## Agentic Layer

The Agent orchestrates Jobs across the Home System over Links. Guardrails are fixed: typed tools only, read-only by default, explicit approval before anything deletes, overwrites, or changes network/storage configuration, and no free-form shell. The Agent owns the full ticket loop, including closing Tickets with evidence attached.

## Workflow

Phantom Link-esque in rigor, not in components: ticket → close → validate → regression test → CMake/Ninja build → evidence. The Workstation is not CPU-bound, so the goal is an unattended, repeatable, accountable loop — not faster builds.

## Jobs

Authorized from the start: nightly regression, backup and offsite checks, long soak/reliability runs, serial or HIL target connections, and artifact promotion. Triggers are nightly and on-demand. Interactive builds stay on the Workstation.

## Links and credentials

See `adr/0001-link-authentication.md`. Human-present Links use a single touch-required YubiKey FIDO2/ssh-sk key; unattended Worker Jobs use a separate scoped, non-touch key in private config. A lost or stolen key is revoked immediately and replaced in-store, with no shipping delay. Printed GitHub and cloud recovery codes are the offline break-glass artifact that makes revocation possible without the key.

## Evidence and trust

Every Ticket carries its own Evidence — build ID, logs, regression results — and a daily Digest collects what Semblance did for review on the Workstation. A failed Job gets exactly one automatic re-run, then opens a Ticket with its Evidence and stops: fixes are proposed, never applied without approval.

## Public boundary

See `adr/0002-public-repo-is-a-teaching-artifact.md`. The Reference Build — code, docs, and synthetic examples — is what goes to GitHub and the LinkedIn post. No real hostnames, IPs, credentials, mount paths, Ticket IDs, Evidence, Digests, or logs ever leave private storage.

## Current state

Only the Workstation (main PC) is available. The Worker, Storage Target and target boards are designed but not provisioned, so their tickets carry the `blocked-hardware` label. Software-only tooling is being built locally: the claims gate, Reference Build sanitizer, hash-chained log, and provenance bundle. Cross-machine attestation and HIL work wait for the hardware.

## Deliberately deferred

- Cloud object-store provider and cost decision.
- Physical offsite disk in a safety-deposit box.
- Workstation repaste to restore overclocking.
- Concrete HIL target hardware for the first firmware loop.
