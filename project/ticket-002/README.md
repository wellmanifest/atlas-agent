# Ticket 002: Add S1 visible meeting participant schema, validator, and tests (at-02)

- **ID**: ticket-002
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-25

## Goal and scope

Scope task `wellmanifest/atlas-agent/at-02`. Add S1 visible meeting participant
contract (`schemas/atlas-agent-session.schema.json`), validator (`standard/atlas_agent_check.py`),
fixture (`examples/valid-session.json`), and tests (`tests/test_atlas_agent.py`).

## Acceptance criteria

- [x] AC-01: LiveKit/WebRTC and officially supported adapters only; unsupported/unofficial adapters require `no_fit`/`human_gate` and an `urgGapId`.
- [x] AC-02: Explicit separate `audio`/`screen`/`storage` consents; `captureActive` fails closed without `audio` or `screen` consent.
- [x] AC-03: Visible agent disclosure, lobby wait, no MFA bypass, no raw access code fields, and secret/code leak scanning in logs.
- [x] AC-04: Schema check, `unittest`, and `./project/governance-check.sh --actor agent` pass.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 72/100 |
| Complexity | L |
| Estimated effort | 80 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
