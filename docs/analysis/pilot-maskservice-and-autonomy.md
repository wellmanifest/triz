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
| **`triz-04`** | `maskservice/domains` (`2c173cb` vs `profile.head=8d68b247`, `urtlog 2e0f8d60-pr236`) | `+35 Adaptacja` vs `-27 Niezawodność` (`between_whole_and_parts`) | `#35` aktualizacja profilu `2c173cb` (`6 passed`), `#13` promocja Validator-approved `urtlog@2e0f8d60-pr236` bez osłabiania `BOT_kgDOEk048Q`, `#24` brama CoTutorial + TellMesh (`dec_3765f0aaf5bcc448`) | **Zakolejkowany pilotaż #1 (`observe: 6 passed`, czeka w TellMesh `dec_3765f0aaf5bcc448`)** |

### Wnioski dla `maskservice/*`
1. **Dominuje rozdzielenie względem warunku (`upon_condition`) oraz czasu (`in_time`):** zarówno w firmware ESP32 (`stacknet`), jak i w kalibracji (`c2004`) czy flashowaniu (`deployment`), ten sam mechanizm cache/backup/redraw jest szkodliwy w jednym trybie, a niezbędny w drugim. Próby znalezienia „jednego ustawienia uniwersalnego” zawsze prowadzą do regresji.
2. **Pilotaż #1 w realizacji (`triz-04` w `maskservice/domains`):** obecny błąd `product_revision_changed` wynika z przypięcia `8d68b247` (`4` testy vs aktualne `2c173cbb` z `6` przechodzącymi testami), a działające SDK `c6de59c` było z `manual-owner-override` PR #235 (stąd `verify_suite.py` odrzucałoby je na braku `BOT_kgDOEk048Q`). Zgodnie z zasadą `#13` i `#24` bez osłabiania kryptograficznych reguł `verify_suite.py` przygotowano skrypt `refresh-domains-qualification-2c173cb.sh` (promuje Validator-approved `uritime/urtlog` PR #236 `2e0f8d60` zachowujący `GET /` i przechodzi `6 passed`), który po kliknięciu zgody `dec_3765f0aaf5bcc448` wykona się przez `uritask-tellmesh-auto-resume.timer`.

---

## 3. Pilotaż w bieżącej pętli autonomicznej (CoTutorial, TellMesh, UriBus, Coding Agent, Willman)

| Przypadek | Repo / Operacja | Sprzeczność | Zastosowane zasady TRIZ | Efekt / Stan |
| --- | --- | --- | --- | --- |
| **`triz-05`** | `subactor/coding-agent` + `uri-pot/uritask` (`dec_e6d492817b3bc934`) | `+39 Produktywność` vs `-27 Niezawodność` (`in_space`) | `#1` podział per repo, `#35` `ThreadPoolExecutor(max_workers=12)`, `#10` pre-filtr repozytoriów, `#38` rozliczanie odrzuceń checkera | **Zweryfikowany na żywo: `476 + 673 = 1 149` wygasłych lease'ów, `0` błędów repo, `tellmesh_consume.ok: true`** |
| **`triz-06`** | `tellmesh/tellmesh-com` (`PR #214`, `0e4ed73` + `testwins` 0.4.2) | `+33 Łatwość obsługi` vs `-27 Niezawodność CSP` (`in_space`) | `#17` Single-Active-Panel + `TellmeshDataView`, `#27` bezpieczny DOM bez `innerHTML`, `#8` przeniesienie ciężaru na współdzielone moduły/`testwins`, `#40` kompozyt weryfikacji | **Zweryfikowany LIVE (`testwins` 0.4.2: `0` potwierdzonych błędów)** |
| **`triz-07`** | `subactor/coding-agent` (`PR #461`, `ticket-403`, `9fbd8ab`) | `+28 Dokładność` vs `-36 Złożoność` (`in_space`) | `#26` izolowane worktree, `#24` `_filter_for_target_checkout` + `merged_pull_requests`, `#28` predykcja względem docelowego `--root` | **Zweryfikowany (`85 -> 1` rekordów w `registry-reconcile`)** |
| **`triz-08`** | `heyasa/willman` (`willman-observation-autonomy.service`, `505 awaiting_rule`) | `+38 Automatyzacja` vs `-27 Niezawodność` (`upon_condition`) | `#11` brak auto-execu dla nieznanych kodów, `#27` deduplikowane propozycje reguł per `(source, code)`, `#32` czytelna kategoryzacja 5 dominujących klas w TellMesh | **Proponowany pilotaż #2 (odblokuje `ticket_attempts: 0` przy `343` z `505` incydentów w top 5 kodach)** |

### Wnioski dla pętli autonomicznej
1. **Zasada `#1` + `#38` (`ThreadPoolExecutor`) vs twardy limit 30 s CoTutorial:** w `triz-05` bezpośrednie zastosowanie mostu TRIZ zamieniło `TimeoutExpired` na bezbłędne zakończenie (`1 149` wygaszonych lease'ów przy `0` błędów repo i `375` zachowanych worktree).
2. **Zasada `#24` (Pośrednik) jako rdzeń bezpieczeństwa:** niemal każda udana naprawa w stosie autonomicznym nie łamie twardych bramek (CSP, `change_lease_check.py`, `Validator`), lecz wprowadza wyspecjalizowanego pośrednika (`_filter_for_target_checkout`, `CoTutorial + TellMesh`, `evidence_root()`).
3. **Kolejne dwa pilotaże TRIZ o największym ROI:**
   - **Pilotaż #1 (`triz-04`):** uzdrowienie ostatniej stale czerwonej usługi produktowej `maskservice-domains-telemetry-test.service` przez rozdzielenie powierzchni funkcjonalnej od metadanych governance + plan re-kwalifikacji CoTutorial dla aktywnego SDK `urtlog` `c6de59c`.
   - **Pilotaż #2 (`triz-08`):** redukcja `505` zatorów `awaiting_rule` w `willman-observation-autonomy.service` bez naruszania integralności przypiętej polityki (grupowanie `(source, code)` -> TellMesh batch approval dla 5 najczęstszych klas `willmux`/`reflex`).
