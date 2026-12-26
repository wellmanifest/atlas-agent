# Ticket 007: Check capture per consent, room address and log secrets (at-02)

- **ID**: ticket-007
- **Owner**: agent:claude-code
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2026-12-26

## Goal and scope

Close gaps in the session contract of Scope task `at-02`. The validator accepted capture in the lobby and after the
session had stopped, a room address with a password in it, and most common spellings of a code in a log. Consent to
store could not be checked at all, because the document did not say whether anything was stored.

The document becomes `session/v2`: `captureActive` is replaced by `capture` with audio, screen and storage.
No other repository was found that uses v1.

`SESSION_EXECUTION_AUTHORIZATION`: the user approved finishing `at-02` ("kontynuuj", 2026-12-26). Protected publication only.

## Acceptance criteria

- [x] AC-01: Audio, screen and storage each need the consent of the same name (`ATAG-003`).
- [x] AC-02: Nothing is captured or stored unless the session is `ready` (`ATAG-006`).
- [x] AC-03: A room address with a user, query or fragment is refused, and the message does not repeat it (`ATAG-007`).
- [x] AC-04: Codes in JSON, URLs, plain words and Polish are found in logs (`ATAG-004`); ordinary lines are not.
- [x] AC-05: `python3 -m unittest discover -s tests` and `./project/governance-check.sh` pass.

Not in scope: a participant in a live room. That is task `aa-02` of `prototypowanie/atlas-agent`.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 64/100 |
| Complexity | L |
| Estimated effort | 72 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
