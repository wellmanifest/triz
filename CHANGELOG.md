# Changelog

## 0.9.0 - 2026-12-13

- Enforced `HOME vs ADOPT` boundary between normative standard and executable tooling: extracted runtime UriBus HTTP client, SQLite incident auditor, zero-LLM code context enricher (`AST/callers/re-exports`), live `systemd` advisor service (`uripot-triz-advisor.{service,timer}`), A/B harnesses, and empirical benchmark archives (`ab-20261213-*`) into [`uri-pot/triz`](../../uri-pot/triz).
- Stripped all HTTP (`urllib`), `sqlite3`, `subprocess`, and host-specific runtime paths from `src/triz_standard.py` (`wellmanifest/triz` now remains strictly offline, pure-stdlib normative lookup, failure-bridge taxonomy, and fail-closed `case/v1` + `pilot-catalog/v1` validation).

## 0.8.0 - 2026-12-13

- Added `MODULE_MONOLITH_SPLIT` (`38` total rules in `data/failure_bridge.json`), domain-grounded `_CODE_PRINCIPLE_DIRECTIVES`, and `style="lean"` support in `render_agent_brief()` / `render_rich_agent_brief()` (`--style lean` CLI flag).
- Added `_scan_imported_symbols()` (`imported_symbols` contract) in `src/triz_context.py` and switched `_iter_repo_files()` to `os.walk()` pruning `.subactor/.governance/.planfile` (`9.2x` speedup on `semcod/fixos`, `-52.8%` brief size reduction).
- Deployed live autonomous host advisor loop ([`scripts/triz_autonomy_advisor.py`](scripts/triz_autonomy_advisor.py) via `systemd --user` `wellmanifest-triz-advisor.{service,timer}`, publishing live to UriBus `uribus-log-0b4a33394e184509`).
- Executed 3-task × 3-arm architectural monolith pilot ([`scripts/triz_monolith3_ab.py`](scripts/triz_monolith3_ab.py): `autogrammar/sumd` `1,653 LOC`, `semcod/diagit` `1,229 LOC`, `semcod/fixos` `2,417 LOC`): `triz_v1_verbose` scored `3/3 (100%)` vs `baseline` `2/3 (66.7%, timed_out + ruff +3 on fixos)` and `triz_v2_lean` `2/3 (-7.2% cost vs v1, timed_out after passing all code gates on diagit)`. Full analysis in `docs/analysis/monolith3-and-baseline-critique-20261213.md`.

## 0.7.0 - 2026-12-13

- Added 6-stage live Autonomous Readiness Auditor (`audit_autonomy_readiness()` in `src/triz_context.py` + CLI `audit-autonomy-readiness` in `src/triz_standard.py`), assessing signal detection (`AUTONOMOUS`), zero-LLM context enrichment (`AUTONOMOUS`), intake/admission (`PARTIAL_BLOCKED`), execution/verification (`AUTONOMOUS`), TellMesh privileged ops (`SEMI_AUTONOMOUS`), and governance/publication (`GOVERNED_EXTERNAL`).
- Executed 10-task cross-ecosystem stress benchmark ([`scripts/triz_stress10_ab.py`](scripts/triz_stress10_ab.py), `20` runs across `10` distinct targets `CC=22..101` in `semcod/*`, `autogrammar/*`, `uritime/*`, `maskservice/*`: `20/20` fixed, `0` smuggled helpers, published live to UriBus `uribus-plan-ef67afed29bd4d91` / `uribus-log-ef67afed29bd4d91`), plus fixed symlinked worktree cost attribution (`semcod/search -> find`, `semcod/repo2brief -> multigit-com/repo2brief`) in `opencode.db`.
- Synthesized combined 18-task (`36` paired runs, `14` repositories, `4` organizations) findings and explicit remaining work/test gaps in `docs/analysis/autonomy-readiness-and-stress10-20261213.md`.

## 0.6.0 - 2026-12-13

- Added loopback-only live UriBus client helpers (`call_uribus`, `fetch_uribus_status`, `query_uribus_circuit_breaker`, `audit_uribus_blockers`, `publish_uribus_eval`) plus CLI `audit-uribus` and `publish-uribus` in `src/triz_standard.py`.
- Expanded `data/failure_bridge.json` to `37` canonical rules and added dynamic `pr-\d+:` prefix stripping for live UriBus blocker reason codes (`SHS_SENSOR_FAILED`, `MISSING_IDLE_TAKEOVER_CONTROLLER`, `BLOCKED_CODE_CONFLICT`, `ONEDEV_FAILED`, `TRANSIENT_INFRA_FAILURE`, `CODING_EXECUTION_FAILED`, plus failure-class aliases `transient_infra`, `env_drift`, `state_corruption`). Audited `400` live UriBus blockers (`92.25%` failure-class coverage, `74.19%` reason-code coverage).
- Added stdlib-only zero-LLM multi-tool enricher `src/triz_context.py` (`collect_code_context`, `select_guidance_mode`, `render_rich_agent_brief`) + CLI `enrich-context` gathering AST callees, external callers, covering tests, `git log -n 5`, ecosystem markers, and live UriBus negative memory.
- Executed cross-ecosystem paired A/B benchmark across 5 repositories (`semcod/bottlenecks`, `semcod/archpat`, `autogrammar/doql`, `autogrammar/testql`, `uritime/urtlog` via `scripts/triz_ecosystem_ab.py`, `10/10` fixed, `0` smuggled helpers) and published the advisory summary live to UriBus (`uribus-plan-43cb722c555241c8` / `uribus-log-43cb722c555241c8`). Full report in `docs/analysis/ecosystem-uribus-impact-20261213.md`.

## 0.5.0 - 2026-12-13

- Audited live `/home/tom/.local/state/subactor/willman-observation-autonomy/controller/autonomy.sqlite` (`54` active rows / `16` raw distinct codes): uncovered `0/54 (0.0%)` baseline mapping in `v0.4.0` and expanded `data/failure_bridge.json` to `31` canonical rules + vendor aliases (`FIXOS-*`, `HOST_*`, `LEASE-EXPIRED`, `GOV-*`, `CC_OVER_LIMIT`), raising live coverage to `54/54 (100.0%)`.
- Added `render_agent_brief()`, `audit_signal_stream()`, and read-only `audit_autonomy_sqlite()` plus CLI commands `render-brief` and `audit-sqlite` to `src/triz_standard.py` (100% stdlib only).
- Executed controlled 3-arm paired coding benchmark ([`scripts/triz_autonomy_ab.py`](scripts/triz_autonomy_ab.py), `3` tasks × `3` arms = `9` runs on `maskservice/c2004` & `semcod/koru`): `triz_with_hotspots` achieved lowest average final CC (`7.33` vs `9.00` baseline) and lowest USD cost (`-7.4%`) with `0` smuggled helpers, while revealing latency overhead on trivial `CC=18->15` refactors (`docs/analysis/autonomy-impact-20261213.md`).

## 0.4.0 - 2026-12-13

- Marked TRIZ Pilot #2 (`triz-08`, `heyasa/willman`) `verified` after live auto-resume execution of TellMesh grant `dec_a7dc62df06f53e79` (`receipt-58dcdc606953.json`): archived `685` stale `>7d` rows, shrinking `autonomy.sqlite` from `739` rows (`581,632` B) to `54` rows (`49,152` B, `stale_gt_7d: 0`).
- Verified `subactor-host-doctor.service` clean (`problems: []`, leaving `0` active operational failed systemd user units).
- Added `data/failure_bridge.json` (`wellmanifest.triz/failure-bridge/v1`), `bridge_signal()` / `list_signals()`, and CLI `bridge-signal` / `list-signals` mapping all 10 `wellmanifest/nolimits` limits (`LIM-STORAGE-001`..`LIM-COST-010`), 5 `UriBus`/autonomy signals, and 4 `maskservice/*` symptoms to Most TRIZ matrix cells and physical separations.
- Added TRIZ Pilot #3 (`triz-09`, `subactor/platform` `proposed`, advisory only): audit of `/home/tom/.local/state/subactor/willman-project-jobs/` (`4,823` directories total, `4,070` `intake/`-only, `363` empty, `4,433` non-worker = `91.9%`).

## 0.3.0 - 2026-12-13

- Marked TRIZ Pilot #1 (`triz-04`, `maskservice/domains`) `verified` after live execution of `dec_3765f0aaf5bcc448` (`ms-domains-check-59986e0576754156bab5dcd530b7b443`, `6 passed in 0.46s`, `sdk_pr: 236`, `76` SDK files verified).
- Wired TRIZ Pilot #2 (`triz-08`, `heyasa/willman`) with `observe` verification (`739` rows, `685` stale `>7d`) and TellMesh request `dec_a7dc62df06f53e79` (`proc://heyasa/willman/observation-autonomy/archive-stale-incidents-gt-7d`).
- Pushed `wellmanifest/triz` `main` to GitHub (`https://github.com/wellmanifest/triz`).

## 0.2.0 - 2026-12-13

- Added `export_planfile_draft()` and CLI `export-planfile-draft <case.json>` (`wellmanifest.triz/planfile-draft/v1`, fail-closed on invalid cases, strictly `ADVISORY`).
- Wired live TRIZ Pilot #1 (`triz-04`): `maskservice/domains@2c173cbb` (`6 passed`) + Validator-approved `uritime/urtlog` PR #236 (`2e0f8d60-pr236`, descendant of `c6de59c`) queued via CoTutorial + TellMesh (`dec_3765f0aaf5bcc448`).

## 0.1.0 - 2026-12-13

- Bootstrap `wellmanifest/triz` standards pack (`wellmanifest.triz/*`).
- Added canonical 39 Altshuller engineering parameters (`data/parameters_39.json`), 40 inventive principles (`data/principles_40.json`), and verified patent-frequency-ordered contradiction matrix subset + physical contradiction separations (`data/contradiction_matrix.json`).
- Added Draft 2020-12 JSON Schemas (`schemas/triz-case.schema.json`, `schemas/triz-catalog.schema.json`, `schemas/triz-matrix.schema.json`) and stdlib-only validator/CLI (`src/triz_standard.py`).
- Added 9 validated pilot cases (`examples/case-00..08`, `examples/pilot-catalog.json`): classic portable table, 4 `maskservice/*` cases, and 4 active autonomy-stack cases.
- Added normative docs (`README.md`, `docs/README.md`, `docs/information/SPEC.md`, `docs/information/ADOPTION_GUIDE.md`, `docs/analysis/pilot-maskservice-and-autonomy.md`) and pytest suite (`tests/test_triz_standard.py`).
