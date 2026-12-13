# Changelog

## 0.2.0 - 2026-12-13

- Added `export_planfile_draft()` and CLI `export-planfile-draft <case.json>` (`wellmanifest.triz/planfile-draft/v1`, fail-closed on invalid cases, strictly `ADVISORY`).
- Wired live TRIZ Pilot #1 (`triz-04`): `maskservice/domains@2c173cbb` (`6 passed`) + Validator-approved `uritime/urtlog` PR #236 (`2e0f8d60-pr236`, descendant of `c6de59c`) queued via CoTutorial + TellMesh (`dec_3765f0aaf5bcc448`).

## 0.1.0 - 2026-12-13

- Bootstrap `wellmanifest/triz` standards pack (`wellmanifest.triz/*`).
- Added canonical 39 Altshuller engineering parameters (`data/parameters_39.json`), 40 inventive principles (`data/principles_40.json`), and verified patent-frequency-ordered contradiction matrix subset + physical contradiction separations (`data/contradiction_matrix.json`).
- Added Draft 2020-12 JSON Schemas (`schemas/triz-case.schema.json`, `schemas/triz-catalog.schema.json`, `schemas/triz-matrix.schema.json`) and stdlib-only validator/CLI (`src/triz_standard.py`).
- Added 9 validated pilot cases (`examples/case-00..08`, `examples/pilot-catalog.json`): classic portable table, 4 `maskservice/*` cases, and 4 active autonomy-stack cases.
- Added normative docs (`README.md`, `docs/README.md`, `docs/information/SPEC.md`, `docs/information/ADOPTION_GUIDE.md`, `docs/analysis/pilot-maskservice-and-autonomy.md`) and pytest suite (`tests/test_triz_standard.py`).
