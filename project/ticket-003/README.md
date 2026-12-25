# Ticket 003: Add restricted-network Docker Compose reference sandbox (atag-01)

- **ID**: ticket-003
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION

## Goal and scope

Provide the reference restricted-network Docker Compose sandbox (`compose.yaml`, `infra/livekit.yaml`, `infra/sandbox-contract.json`) for `wellmanifest/atlas-agent/atag-01` (`r6.2` P1) while keeping runtime images, live room testing, and secret injection in the owning product repository (`HOME vs ADOPT`).

`SESSION_EXECUTION_AUTHORIZATION`: Authorized continuation (`"kontynuuj"`) executing unblocked `Scope-Ecosystem-Atlas-r6.2` work. Protected publication only.

## Acceptance criteria

- [x] AC-01: `compose.yaml` defines `webrtc`, `llm-fixture`, `atlas-agent`, and `atlas-ui` on an `internal: true` network (`atlas_internal`), binding UI only to `127.0.0.1`, with `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges:true`, no host network, no privileged mode, no `docker.sock`, and no committed secrets.
- [x] AC-02: `atlas-agent` declares visible participant disclosure, lobby wait, `ATLAS_BYPASS_MFA=false`, consent-gated capture stop, synthetic media fixture, persistent `atlas_agent_state` volume with single-instance lock, `no_fit_urg` unsupported-adapter outcome, and `ATLAS_FORWARD_SECRETS_TO_LLM=false`.
- [x] AC-03: `docker compose -f compose.yaml config --quiet` (with synthetic pinned image env vars), JSON validation of `infra/sandbox-contract.json`, existing `tests/`, and `./project/governance-check.sh` pass.

## Evidence

- Base SHA: `2e8419e` (`ticket-002`, PR `#2`).
- `liveRoomVerified: false`, `executionAuthorized: false` (offline reference sandbox specification only; real WebRTC/LLM container images are required at runtime via env vars).
