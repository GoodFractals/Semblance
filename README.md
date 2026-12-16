# Semblance: An Agentic Home Server/NAS [Design Phase]

A modern home server/NAS in 2026 is one that will help work on your firmware *with* you. Semblance is a self-hosted 3-2-1 server and NAS with an agentic layer on top: you, your assistant, your workstation, an always-on worker, and your NAS — orchestrating the same ticket → validate → regression → CMake/Ninja loop you already use.

Semblance is a sound home server and NAS first. The agent is layered on a working Foundation; it does not replace it. There is one operator, no multi-tenancy, and no unrestricted shell.

## Purpose

The existing firmware loop is ticket → close → validate → regression test → CMake/Ninja build. The workstation is not the bottleneck, so the goal is not speed — it is a loop that runs unattended, is repeatable, and leaves evidence on every ticket. Semblance automates the coordination around a workflow that already works, while the server and NAS stand on their own.

## Design Rules

- **Foundation first.** Storage and service must be dependable before any agency is added.
- **Single operator.** Authority flows from one trusted human; nothing must be isolated between tenants.
- **Fixed tool surface.** Typed tools only, read-only by default, explicit approval before anything deletes, overwrites, or changes network/storage configuration, and no free-form shell.
- **Revoke-first recovery.** A lost credential is revoked immediately; buying a replacement is trivial, and recovery never depends on the lost key.
- **Public by design, private by default.** This repo is a Reference Build: code, docs, and synthetic examples only.

## Architecture

| Role | Hardware | Responsibility |
| :--- | :--- | :--- |
| Workstation | Dell Optiplex Micro 7060 (i7-8700T, 32 GB DDR4, 1 TB NVMe) | Where you work; hosts the Agent. Interactive builds stay here. |
| Worker | Dell m4800 (16 GB DDR3) | Always-on machine for unattended verification and ops Jobs. |
| Storage Target | Raspberry Pi 400 with SSD/HDD | NAS and on-site backup copy. |
| Offsite | S3-compatible object store with versioning | The "1 offsite"; provider deliberately undecided. |

**3-2-1:** three copies — Workstation primary, Storage Target on-site, versioned cloud offsite; two media — local disks and object storage; one offsite. The Worker runs verification Jobs and is not counted as a backup copy. A safety-deposit disk is an optional later second offsite leg.

The Agent runs on the Workstation and dispatches Jobs over authenticated, scoped Links to the Worker and Storage Target. Human-present Links require a touch on the YubiKey; unattended Jobs use a separate scoped key held in private config.

## Key Features

- **Unattended verification** — nightly regression, backup and offsite checks, soak runs, serial/HIL target connections, and artifact promotion. Interactive builds stay local.
- **Evidence on every Ticket** — build ID, logs, and regression results attached by the Job that produced them.
- **Daily Digest** — a reviewable report of what Semblance did, read on the Workstation instead of digging through raw files.
- **Scoped Links** — per-machine credentials restricted to the commands each Job may run; no shared tokens or unrestricted shell.
- **Full loop ownership** — Semblance advances and closes Tickets using evidence, with fixes proposed but never applied without approval.
- **Public Reference Build** — everything published is a sanitized walkthrough, never a map of a real home network.

## Tech Stack

- **Hardware:** Optiplex Micro 7060, Dell m4800, Raspberry Pi 400 with SSD/HDD, YubiKey.
- **Firmware toolchain:** CMake and Ninja — the existing workflow, unchanged.
- **Orchestration:** typed tools and Jobs dispatched over authenticated Links.
- **Credentials:** scoped per-machine keys; touch-required FIDO2/ssh-sk on the YubiKey for human-present Links.
- **Storage:** local disks plus a versioned S3-compatible object store for the offsite leg.
- **Docs:** `GLOSSARY.md`, `docs/SPEC.md`, and ADRs in `docs/adr/`.

## Current State

Only the Workstation is available today; the Worker, Storage Target and target boards are designed but not provisioned. Local tooling covers claims, sanitization, serial logs and provenance, with a passing test suite, but there is no engine or agent runtime yet. Build order follows the Roadmap.

## Roadmap

### Foundation — protect the data before automating anything

- [ ] Stand up the NAS on the Storage Target with its SSD/HDD.
- [ ] Run scheduled backups from the Workstation to the Storage Target.
- [ ] Add a versioned offsite copy to an S3-compatible provider.
- [ ] Prove restores work, not just that writes succeeded.

### Links — least privilege between machines

- [ ] Inventory per-machine credentials in private config, never in this repo.
- [ ] Enroll the YubiKey for human-present Links and a separate scoped key for unattended Jobs.
- [ ] Restrict each Link to the commands its Jobs need; no shared shell.
- [ ] Print recovery codes and document revoke-first replacement.

### Agentic Layer — orchestration with guardrails

- [ ] Implement the typed tool surface with read-only default and an approval gate.
- [ ] Dispatch the first Job — nightly regression — to the Worker.
- [ ] Connect the ticket tracker: open, advance, and close Tickets with evidence.
- [ ] Run the full Phantom Link-esque loop against a different firmware component, with the same rigor and creativity but new hardware and use cases.

### Verification — evidence and trust

- [ ] Attach build ID, logs, and regression results to every Ticket.
- [ ] Generate the daily Digest for review on the Workstation.
- [ ] On failure: one automatic re-run, then a Ticket with Evidence; propose fixes, never apply them autonomously.
- [ ] Add soak, serial/HIL, and artifact-promotion Jobs once the first loop proves out.

### Physical readiness — hardware that must be serviced before the loop is real

- [ ] Disassemble the server rack to its lowest common denominator, clean it, then reassemble with the new hardware.
- [ ] Deep-clean and service the Dell m4800 Worker.
- [ ] Replace thermal paste on the OptiPlex Micro CPU.
- [ ] Set up the Pi 400 with the appropriate Linux distro and storage.

### Remaining — deliberately deferred

- [ ] Choose the offsite provider.
- [ ] Add a physical offsite disk in a safety-deposit box.
- [ ] Publish the walkthrough and LinkedIn post from the Reference Build only.

## Gallery

### Before: m4800 opened for deep cleaning and service, board and memory slots exposed.
<img width="3072" height="3072" alt="m4800 before restoration with the board opened" src="docs/evidence/field/m4800-before-board-open.jpg" />


### Before: dried thermal paste on the m4800 CPU, ready for replacement.
<img width="3072" height="3072" alt="m4800 CPU before thermal paste replacement" src="docs/evidence/field/m4800-before-cpu-thermal-paste.jpg" />

## References

- `GLOSSARY.md` — project vocabulary and the terms to avoid.
- `docs/SPEC.md` — the settled end-to-end design.
- `docs/adr/0001-link-authentication.md` — split credentials for Links.
- `docs/adr/0002-public-repo-is-a-teaching-artifact.md` — the public/private boundary.
- `docs/SECURITY.md` — what may be committed, and rotate-then-purge recovery.
- `tickets.md`: local index of the 17 candidate issues.
- `tools/README.md`: usage for the local verification tools.

**Scope note:** Semblance is a Reference Build, not an operational record. Real hostnames, IPs, credentials, mount paths, Ticket IDs, Evidence, Digests, and logs never enter this repo or the accompanying post. The agent automates an existing firmware loop; it does not own code authorship, and nothing destructive happens without approval.
