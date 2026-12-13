# Changelog

## 0.1.0 - 2026-12-13

- Bootstrap `wellmanifest/triz` standards pack (`wellmanifest.triz/*`).
- Added canonical 39 Altshuller engineering parameters (`data/parameters_39.json`), 40 inventive principles (`data/principles_40.json`), and verified patent-frequency-ordered contradiction matrix subset + physical contradiction separations (`data/contradiction_matrix.json`).
- Added Draft 2020-12 JSON Schemas (`schemas/triz-case.schema.json`, `schemas/triz-catalog.schema.json`, `schemas/triz-matrix.schema.json`) and stdlib-only validator/CLI (`src/triz_standard.py`).
- Added 9 validated pilot cases (`examples/case-00..08`, `examples/pilot-catalog.json`): classic portable table, 4 `maskservice/*` cases, and 4 active autonomy-stack cases.
- Added normative docs (`README.md`, `docs/README.md`, `docs/information/SPEC.md`, `docs/information/ADOPTION_GUIDE.md`, `docs/analysis/pilot-maskservice-and-autonomy.md`) and pytest suite (`tests/test_triz_standard.py`).
