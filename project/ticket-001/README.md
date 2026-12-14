# Ticket 001: Adopt native governance and manifest.lock.json

- **ID**: ticket-001
- **Owner**: antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-14

## Goal and scope

Adopt `wellmanifest/new-project` (`0.20.175`, `4b1433e841ba7adfed2487517f8231c342dce123`) native governance baseline and `.governance/manifest.lock.json` in `wellmanifest/triz`.

## Acceptance criteria

- [x] AC-01: `.governance/manifest.lock.json` is generated and `wellman check`, `project/governance-check.sh --base origin/main`, and `pytest` pass cleanly.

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
| Estimated effort | 220 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
