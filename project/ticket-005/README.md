# Ticket 005: Add adapter matrix and join wizard contract with URG fallback (atag-02)

- **ID**: ticket-005
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION

## Goal and scope

Implement the messenger/LLM adapter matrix schema, validator, and join-wizard planner (`atag-02`, `Scope-Ecosystem-Atlas-r6.3`) enforcing verified hosts, official support only, consent/role/lobby/MFA checks, leak-free logs (reusing `LEAK_PATTERNS`), and `no_fit` + `urgGapId` fallback instead of login promises.

`SESSION_EXECUTION_AUTHORIZATION`: Authorized continuation (`"kontynuuj"`) executing unblocked `Scope-Ecosystem-Atlas-r6.3` work. Protected publication only.

## Acceptance criteria

- [x] AC-01: `schemas/adapter-matrix.schema.json` defines closed `wellmanifest.atlas-agent/adapter-matrix/v1`.
- [x] AC-02: `standard/adapter_matrix.py` rejects unofficial supported entries, wildcard/invalid hosts, leaked codes/tokens, MFA bypass, unverified hosts, and unconsented remote LLM; unsupported combinations return `no_fit` + `urgGapId` with `joinPromise: false` and `executionAuthorized: false`.
- [x] AC-03: `python3 -m unittest discover -s tests -v` and `./project/governance-check.sh` pass.

## Evidence

- Base SHA: `5070ac3` (`ticket-004`, PR `#4`).
