<!-- metafile: {"id": "triz-pilot-analysis", "kind": "analysis", "version": "0.1.0", "updated": "2026-12-13", "owner": "wellmanifest/triz", "authority": "ADVISORY"} -->

# Analiza pilotażowa TRIZ w projektach `maskservice/*` oraz bieżącej pętli autonomii

## 1. Cel i podstawa dowodowa

Niniejsza analiza weryfikuje praktyczną użyteczność `wellmanifest/triz` na **8 rzeczywistych przypadkach inżynierskich** (oraz 1 przypadku referencyjnym ze stolikiem) obserwowanych w lokalnych repozytoriach `maskservice/*` i w bieżącej operacji autonomicznej (`2026-12-13`):
- **6 przypadków zweryfikowanych historycznie/operacyjnie (`verified`)** — rozwiązania już zmerge'owane lub wykonane z zamkniętym read-backiem, zmapowane wstecz przez Most TRIZ w celu kalibracji wzorców.
- **2 przypadki otwarte o wysokim priorytecie (`proposed`)** — gotowe do bezpośredniego wdrożenia jako kolejne pilotaże TRIZ na podstawie aktualnych blokad na hoście.

Wszystkie 9 kart przypadków znajduje się w [`examples/pilot-catalog.json`](../../examples/pilot-catalog.json) i przechodzi walidację `triz_standard validate-catalog` z wynikiem `0` błędów.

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
| **`triz-08`** | `heyasa/willman` (`autonomy.sqlite`, `685 >7d`) | `+38 Automatyzacja` vs `-27 Niezawodność` (`upon_condition`) | `#11` backup SQLite pod `cycle.lock`, `#27` okno 7d w bazie roboczej, `#32` czytelność 24h w `cycle.json`, `#34` archiwizacja JSONL + `VACUUM` (`dec_a7dc62df06f53e79`) | **Zakolejkowany pilotaż #2 (`observe: 685 >7d`, czeka w TellMesh `dec_a7dc62df06f53e79`)** |

### Wnioski dla pętli autonomicznej
1. **Zasada `#1` + `#38` (`ThreadPoolExecutor`) vs twardy limit 30 s CoTutorial:** w `triz-05` bezpośrednie zastosowanie mostu TRIZ zamieniło `TimeoutExpired` na bezbłędne zakończenie (`1 149` wygaszonych lease'ów przy `0` błędów repo i `375` zachowanych worktree).
2. **Zasada `#24` (Pośrednik) jako rdzeń bezpieczeństwa:** niemal każda udana naprawa w stosie autonomicznym nie łamie twardych bramek (CSP, `change_lease_check.py`, `Validator`), lecz wprowadza wyspecjalizowanego pośrednika (`_filter_for_target_checkout`, `CoTutorial + TellMesh`, `evidence_root()`).
3. **Pilotaż #2 zakolejkowany (`triz-08` w `heyasa/willman`):** z `739` wierszy w `autonomy.sqlite` aż `685` to nieaktywne zapisy starsze niż 7 dni (sięgające `2026-10-15`). Zgodnie z zasadą `#34` i `#11` skrypt `archive-stale-observation-incidents.sh` pod blokadą `cycle.lock` wykonuje online backup + eksport JSONL, usuwa wyłącznie zarchiwizowane rekordy `>7d` i kompaktuje bazę przez `VACUUM` po zgodzie `dec_a7dc62df06f53e79`.
