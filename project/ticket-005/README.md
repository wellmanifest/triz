# Ticket 005: Add read-only DockURI catalog manifest and live invocation tests for TRIZ

- **ID**: ticket-005
- **Owner**: antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29
- **Authorization**: `SESSION_EXECUTION_AUTHORIZATION` (Atlas r6.55 `kontynuuj, wykorzystuj cotutorial do dzialan operacyjnych`)

## Goal and scope

Add a closed, catalog-only, zero-authority DockURI v1 manifest
(`operations/dockuri.json`) declaring 6 globally unique pure operations over
`src/triz_standard.py`, and zero-skip live invocation tests
(`operations/test_dockuri_manifest.py`) exercising all 6/6 operations.

## Acceptance criteria

- [ ] AC-01: `operations/dockuri.json` parses strictly, declares 6 globally unique `proc://wellmanifest-triz/*/v1` pure operations with closed `inputSchema` and `grants_execution_authority: false`.
- [ ] AC-02: `operations/test_dockuri_manifest.py` verifies secret-freedom, parameter-name parity, and 6/6 live synthetic/read-only invocations with zero skips and zero `ruff` errors.
- [ ] AC-03: `./project/governance-check.sh` reports `GOV-PASS` and native `wellman cotutorial run fleet-check` produces a verified read-only receipt.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
