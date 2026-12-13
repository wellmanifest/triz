# AGENTS.md — `wellmanifest/triz`

- Repository: `wellmanifest/triz` (`wellmanifest.triz/*`, `0.1.0`)
- Local governance manifest: [`.governance/manifest.json`](.governance/manifest.json)
- Docs adoption record: [`.governance/docs.json`](.governance/docs.json)

## Rules
1. Preserve patent-frequency ordering in `data/contradiction_matrix.json`; never sort cells numerically.
2. `authority` on every TRIZ case and catalog is strictly `"ADVISORY"`: TRIZ never grants execution, lease, or merge approval.
3. Keep `src/triz_standard.py` stdlib-only and verify changes with:
   - `PYTHONPATH=src python3 -m pytest -q tests/test_triz_standard.py`
   - `PYTHONPATH=src python3 -m triz_standard validate-catalog examples/pilot-catalog.json`
   - `wellman check`
4. Place new information docs under `docs/information/` and pilot analyses under `docs/analysis/`, indexed in `docs/README.md` per `wellmanifest/docs`.
