<!-- metafile: {"id": "triz-autonomy-readiness-and-stress10-20261213", "kind": "analysis", "version": "0.7.0", "updated": "2026-12-13", "owner": "wellmanifest/triz", "authority": "ADVISORY"} -->

# Gotowość do pracy autonomicznej oraz 10-zadaniowy stress-benchmark (`2026-12-13`)

**Authority:** `ADVISORY` (`wellmanifest/triz` klasyfikuje sygnały, generuje kontekst `$0` i mierzy gotowość — nigdy nie nadaje uprawnień wykonania ani merge'u).

## 1. Co jeszcze zostało do zrobienia i przetestowania

### Luki wdrożeniowe i operacyjne (`audit-autonomy-readiness`)
1. **Brak bezpośredniego wywołania `wellmanifest/triz` w executorach (`uribus_trigger_not_yet_calling_triz_standard`):** `uribus_trigger.py` i `subactor-coding-agent` nie importują jeszcze `triz_standard` / `triz_context` przy ponawianiu nieudanych prób i blokadach `circuit_breaker`.
2. **Zator `awaiting_rule` w `willman-observation-autonomy` (`40` aktywnych wierszy):** po oczyszczeniu `685` starych rekordów głównym realnym blokerem jest **`WMX-WINDOW-LOAD-FAILED` (`24` wiersze / `43.6%`)**, obok `AUTONOMY_UNIT_FAILED` (`8`) i `LIM-RESOURCE-006` (`7`).
3. **Odroczenia kolejki w `subactor-coding-agent` (`74` wpisy w `project_path_deferrals.json`):** pętla kodująca kończy cykle z `queue_empty` i masowymi odrzuceniami `fleet_admission` (`already_claimed`, `verification_gate_missing`, `local_delivery_pending`).
4. **Dryf w `subactor-host-doctor.service` (`ExitCode=1`):** utrzymują się `problems: ["component_checkouts", "pin_drift"]` oraz jednostki w tle `onedev-heyasa-ci-lane.service` i `subactor-autonom-user.service` zgłaszane przez doktora.
5. **Rejestracja standardu i lockfile (`wellmanifest/wellman`):** `triz` i `uribus` nie figurują jeszcze w `wellman/src/wellman/registry.py`, a `wellmanifest/triz` ma `1` ostrzeżenie `GOV-LOCK-MISSING WARNING` (brak `.governance/manifest.lock.json`).
6. **Wdrożenie `triz-09` i zamknięcie otwartych PR-ów:** `willman-project-jobs/` (`4 433 / 4 823` katalogów bez workera = `91.9%`) wymaga poprawki retencji w `subactor/platform`, a 8 wcześniejszych draftów PR czeka na niezależne przejście `OneDev` + `Validator`.

### Czego jeszcze nie przetestowano w benchmarkach
1. **Zadania inne niż refaktoryzacja CC w Pythonie:** wieloplikowe poprawki błędów logicznych, firmware C/ESP32 (`maskservice/stacknet`, `maskservice/displaynet`) oraz zmiany UI/CSP sprawdzane przez `testwins`.
2. **Zamknięta pętla produkcyjna *end-to-end* z TRIZ wewnątrz wykonawcy:** od realnego sygnału `UriBus` -> ticket Planfile wzbogacony o `render-brief` -> patch w worktree -> wynik zwrotny `eval/record`.
3. **Porównanie wielu modeli LLM:** dotychczasowe 18 par przebiegów wykonano na jednym modelu (`openrouter/deepseek/deepseek-v4.1-flash-1017`).

---

## 2. Stress-benchmark na `10` nowych zadaniach (`ab-20261213-stress10`, `CC=22..101`)

Przetestowano **10 niezależnych repozytoriów** w organizacjach `semcod/*`, `autogrammar/*`, `uritime/*` i `maskservice/*` (`20` przebiegów: `baseline` vs `triz_rich_context`, `--workers 2`, `0` pozostałych worktree). Poprawiono przy tym wykryty podczas analizy błąd atrybucji symlinków w `opencode.db` (`semcod/search -> semcod/find`, `semcod/repo2brief -> multigit-com/repo2brief`).

| Zestaw / Warstwa | Ramię | Naprawione | Śr. CC po | Przemyt >15 | Śr. czas (s) | Tokeny `in` / `reason` | Suma USD | Śr. churn |
|---|---|---:|---:|---:|---:|---|---:|---:|
| **Całość (`10` repo, `CC=22..101`)** | `baseline` | `10/10 (100%)` | `7.50` | `0` | **`41.27`** | `417 382` / `46 526` | **`$0.112404`** | `231.1` |
| **Całość (`10` repo, `CC=22..101`)** | `triz_rich_context` | `10/10 (100%)` | **`6.70` (`-0.80`)** | `0` | `50.98` (`+23.5%`) | `426 385` / `53 456` | `$0.120630` (`+7.3%`) | **`228.4` (`-1.2%`)** |
| Warstwa `mid_22_33` (`6` zadań) | `baseline` | `6/6 (100%)` | `7.17` | `0` | **`31.89`** | `199 935` / `16 324` | **`$0.047753`** | `118.5` |
| Warstwa `mid_22_33` (`6` zadań) | `triz_rich_context` | `6/6 (100%)` | **`4.67` (`-2.50`)** | `0` | `40.41` | `208 587` / `18 196` | `$0.051198` | **`107.3`** |
| Warstwa `monolith_ge55` (`4` zadania) | `baseline` | `4/4 (100%)` | **`8.00`** | `0` | **`55.35`** | **`217 447` / `30 202`** | **`$0.064651`** | **`400.0`** |
| Warstwa `monolith_ge55` (`4` zadania) | `triz_rich_context` | `4/4 (100%)` | `9.75` | `0` | `66.82` | `217 798` / `35 260` | `$0.069432` | `410.0` |

### Łączne zestawienie wszystkich `18` zadań (`36` przebiegów parowanych, `14` repo, `4` organizacje)

Łącząc `ab-20261213-triz-autonomy` (`3`), `ab-20261213-ecosystem` (`5`) oraz `ab-20261213-stress10` (`10`):
- **`baseline` (`18/18`, `100%`):** `0` przemytu, śr. CC po = `7.00`, śr. czas = **`42.62 s`**, `710 255` tok. wej., `74 318` tok. rozum., koszt całkowity = **`$0.187990`**, śr. churn = **`184.3`**.
- **`triz_with_hotspots` / `triz_rich_context` (`18/18`, `100%`):** `0` przemytu, śr. CC po = **`6.67` (`-0.33`)**, śr. czas = `49.39 s` (`+15.9%`), **`709 420`** tok. wej. (`-0.1%`), `78 912` tok. rozum., koszt całkowity = `$0.192951` (`+2.6%`), śr. churn = `186.1`.
- Publikacja wyniku `stress10` do żywego UriBus (`proc://uribus/eval/record`): `ok: true`, `plan_event_id: uribus-plan-ef67afed29bd4d91`, `log_event_id: uribus-log-ef67afed29bd4d91`, `score: 90`.

---

## 3. Ocena: na ile możliwa jest dziś autonomiczna praca z `wellmanifest/triz`?

Wynik audytu na żywo (`triz_standard audit-autonomy-readiness`):

| Etap cyklu autonomicznego | Status | Podstawa obserwacyjna na hoście (`2026-12-13`) |
|---|---|---|
| **1. Wykrywanie i klasyfikacja sygnałów** | **`AUTONOMOUS`** | `autonomy.sqlite`: **`55 / 55` (`100.0%`)**; UriBus (`400` awarii): `94.0%` klas i `70.83%` reason codes; `plan_to_log.conversion_rate: 1.0` |
| **2. Wzbogacanie kontekstu zero-LLM (`$0`)** | **`AUTONOMOUS`** | `37` reguł w `failure_bridge.json` + [triz_context.py](../../src/triz_context.py) (AST/callees/callers/testy/`git log`/UriBus) |
| **3. Kolejkowanie i dopuszczenie (`Intake`)** | **`PARTIAL_BLOCKED`** | `uribus_trigger.py` nie wywołuje jeszcze `triz_standard`; `40` `awaiting_rule` w Willman; `74` odroczeń w `subactor-coding-agent` |
| **4. Wykonanie zmian w izolowanym worktree** | **`AUTONOMOUS`** | **`18/18` parowanych zadań** (`100%`) naprawionych poniżej CC<=15 przy `0` przemyconych helperów (`$0.011`/zadanie) |
| **5. Operacje uprzywilejowane (`CoTutorial + TellMesh`)** | **`SEMI_AUTONOMOUS`** | Zgoda człowieka przez `tmrcpt1.`, a wykonanie i read-back w pełni automatyczne (`32` wykonane zgody w `tellmesh-auto-resume`, `0` aktywnych circuit breakerów) |
| **6. Governance, CI i publikacja (`Validator`)** | **`GOVERNED_EXTERNAL`** | Słusznie odseparowane od agenta kodującego (`OneDev` + `Validator` / human owner); wymaga rejestracji `triz` w `wellman`, lockfile i naprawy `subactor-host-doctor` |

### Wniosek końcowy
- **Diagnoza, budowa kontekstu `$0` oraz izolowane wykonywanie refaktoryzacji/poprawek działają już dziś w 100% autonomicznie** (`Stage 1, 2, 4` = `AUTONOMOUS`), a **operacje uprzywilejowane wymagają dokładnie jednej zgody człowieka na bramce TellMesh**, po której reszta cyklu idzie automatycznie (`Stage 5` = `SEMI_AUTONOMOUS`).
- **Główną barierą przed pełnym przepływem bezobsługowym nie jest już jakość kodu generowanego przez agenta (`18/18 = 100%` w A/B)**, lecz warstwa **dopuszczenia i kolejek (`Stage 3`)**: spięcie `uribus_trigger.py` z `triz_standard`, rozładowanie reguł dla `WMX-WINDOW-LOAD-FAILED`, `74` odroczeń w `subactor-coding-agent` oraz domknięcie `subactor-host-doctor` + rejestracji w `wellman`.
