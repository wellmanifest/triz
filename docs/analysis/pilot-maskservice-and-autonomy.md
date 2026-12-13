<!-- metafile: {"id": "triz-pilot-analysis", "kind": "analysis", "version": "0.4.0", "updated": "2026-12-13", "owner": "wellmanifest/triz", "authority": "ADVISORY"} -->

# Analiza pilotażowa TRIZ w projektach `maskservice/*` oraz bieżącej pętli autonomii

## 1. Cel i podstawa dowodowa

Niniejsza analiza weryfikuje praktyczną użyteczność `wellmanifest/triz` na **9 rzeczywistych przypadkach inżynierskich** (oraz 1 przypadku referencyjnym ze stolikiem) obserwowanych w lokalnych repozytoriach `maskservice/*` i w bieżącej operacji autonomicznej (`2026-12-13`):
- **8 przypadków zweryfikowanych historycznie/operacyjnie (`verified`)** — rozwiązania zmerge'owane lub wykonane na żywo przez bramkę CoTutorial + TellMesh z potwierdzonym stanem końcowym.
- **1 otwarty przypadek projektowy (`proposed`, `triz-09`)** — gotowa specyfikacja advisory dla retencji osieroconych katalogów `willman-project-jobs/` w `subactor/platform`.

Wszystkie 10 kart przypadków znajduje się w [`examples/pilot-catalog.json`](../../examples/pilot-catalog.json) i przechodzi walidację `triz_standard validate-catalog` z wynikiem `0` błędów.

---

## 2. Pilotaż w ekosystemie `maskservice/*` (hardware, firmware, kalibracja, kwalifikacja)

| Przypadek | Repo / Rewizja | Sprzeczność | Zastosowane zasady TRIZ | Efekt / Stan |
| --- | --- | --- | --- | --- |
| **`triz-01`** | `maskservice/stacknet` (`56cc2f7`, `2f18db7`, `57c50ec`) | `+9 Prędkość` vs `-27 Niezawodność` (`in_time`) | `#11` I2C backoff, `#35` `-O2` + `pahub_adc_json.c`, `#27` coalesced logs, `#19` brak ślepych redrawów 10 Hz LVGL, `#10` prealokacja OQL/WS | **Zweryfikowany (`PR #273-#275`)** |
| **`triz-02`** | `maskservice/c2004` (`008652f68`, `1864e9100`) | `+28 Dokładność` vs `-25 Strata czasu` (`upon_condition`) | `#34` bypass przestarzałego `sensor_batch`, `#28` timing impulsu w `oqlos`, `#24` adapter `connect-scenario` | **Zweryfikowany (`PR #1158, #1160`, `c2004-planfile-drift` = `0`)** |
| **`triz-03`** | `maskservice/{stacknet,displaynet,fleet}` (`deployment@904fb392`) | `+39 Produktywność` vs `-27 Niezawodność` (`upon_condition`) | `#1` podział `dev/prod`, `#35` warunek w SSOT, `#10` pre-check odzysku w prod, `#38` bezpośredni `make flash` w dev | **Zweryfikowany (polityka aktywna na hoście)** |
| **`triz-04`** | `maskservice/domains` (`2c173cb`, `urtlog 2e0f8d60-pr236`) | `+35 Adaptacja` vs `-27 Niezawodność` (`between_whole_and_parts`) | `#35` odświeżenie profilu `2c173cb` (`6 passed`), `#13` promocja Validator-approved `urtlog@2e0f8d60-pr236` bez osłabiania `BOT_kgDOEk048Q`, `#24` brama CoTutorial + TellMesh (`dec_3765f0aaf5bcc448`) | **Zweryfikowany LIVE (`6 passed in 0.46s`, `sdk_pr: 236`, `76` plików SDK)** |

### Wnioski dla `maskservice/*`
1. **Dominuje rozdzielenie względem warunku (`upon_condition`) oraz czasu (`in_time`):** zarówno w firmware ESP32 (`stacknet`), jak i w kalibracji (`c2004`) czy flashowaniu (`deployment`), ten sam mechanizm cache/backup/redraw jest szkodliwy w jednym trybie, a niezbędny w drugim. Próby znalezienia „jednego ustawienia uniwersalnego” zawsze prowadzą do regresji.
2. **Pilotaż #1 zakończony na żywo (`triz-04` w `maskservice/domains`):** błąd `product_revision_changed` wynikał z przypięcia `8d68b247` (`4` testy vs aktualne `2c173cbb` z `6` przechodzącymi testami) oraz SDK `c6de59c` z `manual-owner-override` PR #235. Po zatwierdzeniu `dec_3765f0aaf5bcc448` auto-resume wykonał `refresh-domains-qualification-2c173cb.sh` (`receipt-c5f5017fa3a5.json`), a `maskservice-domains-telemetry-test.service` zakończył się statusem `succeeded` (`ms-domains-check-59986e0576754156bab5dcd530b7b443`, `6 passed in 0.46s`).

---

## 3. Pilotaż w bieżącej pętli autonomicznej (CoTutorial, TellMesh, UriBus, Coding Agent, Willman)

| Przypadek | Repo / Operacja | Sprzeczność | Zastosowane zasady TRIZ | Efekt / Stan |
| --- | --- | --- | --- | --- |
| **`triz-05`** | `subactor/coding-agent` + `uri-pot/uritask` (`dec_e6d492817b3bc934`) | `+39 Produktywność` vs `-27 Niezawodność` (`in_space`) | `#1` podział per repo, `#35` `ThreadPoolExecutor(max_workers=12)`, `#10` pre-filtr repozytoriów, `#38` rozliczanie odrzuceń checkera | **Zweryfikowany na żywo: `476 + 673 = 1 149` wygasłych lease'ów, `0` błędów repo, `tellmesh_consume.ok: true`** |
| **`triz-06`** | `tellmesh/tellmesh-com` (`PR #214`, `0e4ed73` + `testwins` 0.4.2) | `+33 Łatwość obsługi` vs `-27 Niezawodność CSP` (`in_space`) | `#17` Single-Active-Panel + `TellmeshDataView`, `#27` bezpieczny DOM bez `innerHTML`, `#8` przeniesienie ciężaru na współdzielone moduły/`testwins`, `#40` kompozyt weryfikacji | **Zweryfikowany LIVE (`testwins` 0.4.2: `0` potwierdzonych błędów)** |
| **`triz-07`** | `subactor/coding-agent` (`PR #461`, `ticket-403`, `9fbd8ab`) | `+28 Dokładność` vs `-36 Złożoność` (`in_space`) | `#26` izolowane worktree, `#24` `_filter_for_target_checkout` + `merged_pull_requests`, `#28` predykcja względem docelowego `--root` | **Zweryfikowany (`85 -> 1` rekordów w `registry-reconcile`)** |
| **`triz-08`** | `heyasa/willman` (`autonomy.sqlite`, `dec_a7dc62df06f53e79`) | `+38 Automatyzacja` vs `-27 Niezawodność` (`upon_condition`) | `#11` backup SQLite pod `cycle.lock` (`568K`), `#27` okno 7d w bazie roboczej, `#32` czytelność 24h w `cycle.json`, `#34` archiwizacja JSONL (`614K`) + `VACUUM` | **Zweryfikowany LIVE (`739 -> 54` wiersze, `581632 -> 49152 B`, `stale_gt_7d: 0`, `receipt-58dcdc606953.json`)** |
| **`triz-09`** | `subactor/platform` (`willman-project-jobs`) | `+39 Produktywność` vs `-27 Niezawodność` (`upon_condition`) | `#1` klasyfikacja `intake_only` / `empty` / `active_worker`, `#35` TTL progu klasyfikacji, `#10` pre-oznaczanie, `#34` retencja osieroconych intake | **Otwarty pilotaż #3 (`4 433 / 4 823` katalogów bez workera = `91.9%`, status `proposed`)** |

### Wnioski dla pętli autonomicznej
1. **Zasada `#1` + `#38` (`ThreadPoolExecutor`) vs twardy limit 30 s CoTutorial:** w `triz-05` bezpośrednie zastosowanie mostu TRIZ zamieniło `TimeoutExpired` na bezbłędne zakończenie (`1 149` wygaszonych lease'ów przy `0` błędów repo i `375` zachowanych worktree).
2. **Zasada `#24` (Pośrednik) jako rdzeń bezpieczeństwa:** niemal każda udana naprawa w stosie autonomicznym nie łamie twardych bramek (CSP, `change_lease_check.py`, `Validator`), lecz wprowadza wyspecjalizowanego pośrednika (`_filter_for_target_checkout`, `CoTutorial + TellMesh`, `evidence_root()`).
3. **Pilotaż #2 zweryfikowany na żywo (`triz-08` w `heyasa/willman`):** po zatwierdzeniu `dec_a7dc62df06f53e79` usługa `uritask-tellmesh-auto-resume.service` wykonała `archive-stale-observation-incidents.sh apply-and-verify` (`receipt-58dcdc606953.json`), archiwizując `685` rekordów `>7d` do JSONL i kompaktując bazę `autonomy.sqlite` z `739` wierszy (`581 632 B`) do `54` aktywnych wierszy (`49 152 B`, `stale_gt_7d = 0`).
4. **Pilotaż #3 przygotowany jako advisory (`triz-09` w `subactor/platform`):** audyt `willman-project-jobs/` ujawnił `4 070` katalogów posiadających wyłącznie `intake/` oraz `363` całkowicie pustych z `4 823` łącznych katalogów (`91.9%`). Oddzielenie klasy `intake_only` od uszkodzonego `request.json` eliminuje szum `allocation_metadata_unreadable`.

---

## 4. Most `bridge-signal`: `wellmanifest/nolimits` + `UriBus` + `maskservice/*`

Moduł `data/failure_bridge.json` oraz polecenie `triz_standard bridge-signal --code <CODE>` łączą:
- wszystkie **10 limitów `wellmanifest/nolimits`** (`LIM-STORAGE-001`..`LIM-COST-010`),
- **5 sygnałów operacyjnych autonomii/UriBus** (`URIBUS_AUTO_RESUME_BLOCKED`, `LEASE_EXPIRED_FLOOD`, `STALE_OBSERVATION_BACKLOG`, `CSP_VIOLATION`, `ORPHAN_PROJECT_JOBS`),
- **4 objawy sprzętowo-wdrożeniowe `maskservice/*`** (`I2C_SPI_CONTENTION`, `STALE_SENSOR_CACHE`, `FLASH_DEV_VS_PROD`, `QUALIFICATION_DRIFT`).

Każdy kod jest mapowany deterministycznie na parę `(improving_parameter, worsening_parameter)` w macierzy TRIZ, wymiar rozdzielenia fizycznego oraz zalecany pas naprawczy (`deterministic_repair`, `code_repair`, `autonomy_gate`, `human_gate_tellmesh`), zachowując status wyłącznie doradczy (`authority: "ADVISORY"`).
