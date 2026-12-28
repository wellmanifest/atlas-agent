# Ticket 009: Run the reference sandbox for real

- **ID**: ticket-009
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-27

## Goal and scope

Atlas task atag-01 (`PLF-002`): start the reference Compose file for real and check its acceptance conditions with invented
parts. The product stays in `prototypowanie/atlas-agent`; the fixture here is only a test. Depends on ticket-008.

## Acceptance criteria

- [x] AC-01: `python3 tests/sandbox/run.py` starts all four services and checks the conditions; the result is in `docs/evidence/atag-01-report.json`.
- [x] AC-02: The offline validator reports a secret file that nobody gives and a page network with a way out.
- [x] AC-03: The final version passed four times in a row on a busy computer.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 60/100 |
| Complexity | L |
| Estimated effort | 61 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
