# Ticket 006: Enforce internal network membership, no extra egress networks, and no cap_add (r6.4)

- **ID**: ticket-006
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION

## Goal and scope

Close the exact `r6.4` review findings on `wellmanifest/atlas-agent` `#3/#4`: `standard/sandbox_compose_check.py` previously accepted missing `atlas_internal` membership, extra non-internal networks, and `cap_add`.

`SESSION_EXECUTION_AUTHORIZATION`: Authorized continuation (`"kontynuuj"`) executing `Scope-Ecosystem-Atlas-r6.4` hardening. Protected publication only.

## Acceptance criteria

- [x] AC-01: Every service must explicitly join `atlas_internal`; only `atlas-ui` may additionally join `atlas_loopback`; unexpected non-internal networks are rejected (`ATAG-SBX-003`).
- [x] AC-02: Any non-empty `cap_add` on any service is rejected (`ATAG-SBX-005`).
- [x] AC-03: Negative tests verify all three cases, `python3 -m unittest discover -s tests -v` passes (including live `docker compose config`), and `./project/governance-check.sh` passes.

## Evidence

- Base SHA: `3b246ab` (`ticket-005`, PR `#5`).
- Source finding: `Scope-Ecosystem-Atlas-r6.4-full/development/walidacja/r64-update.md`.
