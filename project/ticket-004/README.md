# Ticket 004: Add offline validator and tests for atag-01 Compose sandbox

- **ID**: ticket-004
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION

## Goal and scope

Add permanent offline validation (`standard/sandbox_compose_check.py`) and unit/negative-fixture tests (`tests/test_sandbox_compose.py`) for the restricted-network Docker Compose sandbox merged in `#3` (`2abe236`).

`SESSION_EXECUTION_AUTHORIZATION`: Authorized continuation (`"kontynuuuj"`) executing unblocked `Scope-Ecosystem-Atlas-r6.2` work. Protected publication only.

## Acceptance criteria

- [x] AC-01: `standard/sandbox_compose_check.py` checks rendered Compose JSON against `infra/sandbox-contract.json` (`ATAG-SBX-001..006`).
- [x] AC-02: `tests/test_sandbox_compose.py` verifies both the live `compose.yaml` (when `docker` is installed) and negative fixtures (public bind, non-internal network, mutable image, privileged, `docker.sock`, host network, MFA bypass, secret forwarding, `executionAuthorized=true`).
- [x] AC-03: `python3 -m unittest discover -s tests -v` and `./project/governance-check.sh` pass.

## Evidence

- Base SHA: `2abe236` (`ticket-003`, PR `#3`).
