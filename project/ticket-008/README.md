# Ticket 008: Make the reference sandbox startable

- **ID**: ticket-008
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-27

## Goal and scope

Atlas task atag-01 (`PLF-002`) asks for a real run of the reference Compose file. A real run on 2026-12-27 stopped at once:
LiveKit wrote `stat /run/secrets/livekit_keys: no such file or directory`. The file named two secrets and gave none. The page
also had a network with a way to the internet.

## Acceptance criteria

- [x] AC-01: The services get the secret files that their settings name, readable for one given user.
- [x] AC-02: The network of the page does not masquerade, so no service reaches the internet.
- [x] AC-03: The existing tests pass.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 48/100 |
| Complexity | M |
| Estimated effort | 47 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
