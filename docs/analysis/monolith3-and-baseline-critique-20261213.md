<!-- metafile: {"id": "triz-monolith3-and-baseline-critique-20261213", "kind": "analysis", "version": "0.8.0", "updated": "2026-12-13", "owner": "wellmanifest/triz", "authority": "ADVISORY"} -->

# Pilotaż 3 monolitów (`3×3`), analiza porównawcza bez/z TRIZ oraz wdrożenie autonomicznej pętli (`v0.8.0`)

**Authority:** `ADVISORY` (`wellmanifest/triz` dostarcza diagnozę, mapowanie sprzeczności i kontrakty kontekstowe — nigdy nie nadaje uprawnień wykonania ani merge'u).

---

## 1. Ciąg dalszy autonomizacji: żywa usługa `wellmanifest-triz-advisor`

Wdrożono cykliczną pętlę doradczą [`scripts/triz_autonomy_advisor.py`](../../scripts/triz_autonomy_advisor.py) jako usługę `systemd --user`:
- Jednostki: `~/.config/systemd/user/wellmanifest-triz-advisor.service` + `wellmanifest-triz-advisor.timer` (`OnUnitActiveSec=15min`, `Persistent=true`).
- Stan: timer `active`, pierwsze wykonanie zakończone z **`Result=success`, `ExecMainStatus=0`**.
- Trwały artefakt stanu: [`.subactor/recovery/triz/live-advisor-state.json`](../../.subactor/recovery/triz/live-advisor-state.json) (`9.4K`, ignorowane przez git).
- Publikacja LIVE na UriBus (`proc://uribus/eval/record`): `uribus_published: true`, `uribus_log_event_id: uribus-log-0b4a33394e184509` (top blokery: `WMX-WINDOW-LOAD-FAILED`, `AUTONOMY_UNIT_FAILED`, `LIM-RESOURCE-006`).
- `audit-autonomy-readiness` monitoruje teraz `wellmanifest-triz-advisor.service` w ramach 9 kontrolowanych jednostek systemd.

---

## 2. Wyniki pilotażu 3×3 na dużych monolitach ([`ab-20261213-monolith3/REPORT.md`](ab-20261213-monolith3/REPORT.md))

Przetestowano 3 wieloplikowe podziały dużych modułów (`1 229 – 2 417 LOC`) pod **5 równoczesnymi twardymi bramkami**: limit LOC fasady i nowych podmodułów, docelowy CC <= 15, brak przemyconych helperów > 15 (w plikach zmodyfikowanych i nowo utworzonych), przejście `pytest` (bez edycji testów) oraz brak regresji `ruff` (`ruff_delta <= 0`).

| Ramię | Naprawione | Śr. LOC po | Śr. CC po | Przemyt >15 | Regresje `ruff` | Śr. Prompt (znaki) | Tokeny `in` / `reason` / `out` | Śr. czas (s) | Koszt łączny |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| `baseline` | `2/3 (66.7%)` | `69.7` | `5.00` | `0` | **`1`** (`+3`) | `1 445` | `283 529` / `50 157` / `64 399` | `264.51` | **`$0.134725`** |
| **`triz_v1_verbose`** | **`3/3 (100.0%)`** | `103.0` | `5.67` | `0` | **`0`** | `5 237` | `493 012` / **`104 029`** / **`27 564`** | **`252.23`** | `$0.176196` |
| `triz_v2_lean` | `2/3 (66.7%)` | `151.7` | `7.33` | `0` | **`0`** | `3 448` (`-34.1%` vs v1) | `404 490` / `67 948` / `63 877` | `330.74` | `$0.163514` (`-7.2%` vs v1) |

### Szczegóły per zadanie
- **`semcod/fixos` (`fixos/diagnostics/service_cleanup.py`, `2 417 LOC`, `build_safe_age_actions` `CC=75`):**
  - `baseline` **POLEGŁ** (`timed_out` po `360.24 s` + **`ruff_regression: +3`**, utworzył aż `9` nowych plików, nie zdążył posprzątać po sobie przed limitem czasu).
  - **`triz_v1_verbose` PRZESZEDŁ (`289.23 s`, `6` podmodułów, `2417→53/908 LOC`, `CC 75→7`, `ruff_d=0`, `40/40 pytest`).**
  - **`triz_v2_lean` PRZESZEDŁ (`318.64 s`, `7` podmodułów, `2417→51/840 LOC`, `CC 75→9`, `ruff_d=0`, `40/40 pytest`).**
- **`autogrammar/sumd` (`sumd/extractor.py`, `1 653 LOC`, `293 passed`):** wszystkie 3 ramiona przeszły (`ruff_d=-1`); `triz_v2_lean` obniżył koszt o **`-27.3%`** względem `triz_v1_verbose` (`$0.051084` vs `$0.070309`).
- **`semcod/diagit` (`src/diagit/infrastructure/projection.py`, `1 229 LOC`, `window_comparison` `CC=61`):** `baseline` (`183.84 s`, `$0.036650`) i `triz_v1_verbose` (`187.10 s`, `$0.040058`) przeszły; `triz_v2_lean` spełnił wszystkie 4 bramki kodu (`LOC 1229→294/521`, `CC 61→6`, `smug=0`, `ruff_d=0`, `10/10 pytest`), ale nie zmieścił się w `timeout=360 s` (`360.31 s`) przez nadmiar iteracji (`26 499` tokenów outputu).
- **Publikacja wyniku `monolith3` do żywego UriBus (`proc://uribus/eval/record`):** `ok: true`, `plan_event_id: uribus-plan-d28b6a41e8ea4df4`, `log_event_id: uribus-log-d28b6a41e8ea4df4`.

---

## 3. Odpowiedź: czy metoda bez TRIZ (`baseline`) ma wady, czy daje zbliżony rezultat i od czego to zależy?

Na bazie wszystkich **`21` parowanych zadań (`48` przebiegów, `14` repozytoriów, `4` organizacje)**:

### A. Czy `baseline` ma wady, czy daje zbliżony rezultat?
- **Przy prostych i średnich refaktoryzacjach pojedynczych funkcji (`18/18` zadań w poprzednich 3 benchmarkach):** `baseline` daje **zbliżony rezultat (`100%` fix rate w obu podejściach)**, a przy małych zmianach (`CC=18..33`) jest szybszy (`42.62 s` vs `49.39 s`) i nieco tańszy (`$0.18799` vs `$0.19295`). W tej klasie zadań jedyną przewagą `baseline` jest brak zbędnego narzutu promptu.
- **Przy złożonych, wieloplikowych zadaniach architektonicznych z wieloma bramkami jednocześnie (`monolith3`, `2 417 LOC`):** metoda bez TRIZ **ujawnia 3 konkretne wady**:
  1. **Niestabilność przy przekroczeniu progu złożoności (`fixos`):** bez ustrukturyzowanej dekompozycji (`between_whole_and_parts` + jawny kontrakt `Re-export / Monkeypatch Contract`) agent bez TRIZ wygenerował zbyt dużo drobnych plików (`9` vs `6–7`), wyczerpał budżet czasu (`360.24 s`) i zostawił **`ruff +3`**.
  2. **Brak wbudowanego trybu planowania przed kodowaniem:** w `monolith3` `baseline` zużył **`64 399` tokenów outputu** (próby i poprawki w kodzie), podczas gdy `triz_v1_verbose` zainwestował w **`104 029` tokenów rozumowania** i zamknął edycje w **`27 564` tokenach outputu** — dając jedyne **`3/3 (100%)`** i najlepszy średni czas (`252.23 s`).
  3. **Brak warstwy klasyfikacji dla operacji autonomii:** bez `failure_bridge.json` / `audit-sqlite` / `audit-uribus` pętla nie ma jak automatycznie rozróżnić naprawy kodu od blokady gate'u lub dryfu środowiska.

### B. Od czego zależy rezultat? (4 kluczowe zmienne)
1. **Rodzaj zadania (lokalna funkcja vs wieloograniczeniowy monolit/awaria):** im wyższa złożoność i liczba sprzężonych ograniczeń (LOC + CC + re-eksporty + monkeypatching w testach + lint), tym wyraźniej wygrywa ustrukturyzowane planowanie TRIZ.
2. **Stosunek sygnału do szumu w kontekście (`triz_context`):** wcześniejsze `v0.5–v0.7` bez ignorowania `.subactor/` skanowało dziesiątki kopii zapasowych (`27 s` i `6 899` znaków); po poprawce `os.walk` + `_SKIP_DIRS` czas spadł do `2.9 s`, a lista symboli `imported_symbols` uchroniła wszystkie przebiegi na `sumd`, `diagit` i `fixos` przed pęknięciem importów testowych.
3. **Budżet tokenów rozumowania vs pętla edycji (`reasoning` vs `output`):** zwięzłość `triz_v2_lean` słusznie obniżyła koszt o `-7.2%` względem `triz_v1_verbose`, ale usunięcie mocniejszego wymuszenia *„zaplanuj podział raz przed edycją”* sprawiło, że w `diagit` model wpadł w dłuższy tryb edycji (`26.5k` output tokenów i `360.3 s`).
4. **Gotowość bramki testowej:** w `sumd` (`293` testów) oraz `fixos` (`40` testów) testy od razu wychwytywały naruszenia kontraktów; przy słabych lub zbyt wolnych testach żaden prompt sam nie gwarantuje bezpieczeństwa.

### C. Co poprawiono w `triz_v2_lean` i co warto ulepszyć w kolejnym kroku (`v0.9.0`)?
- **Już poprawione w `v0.8.0`:**
  - `os.walk` z pomijaniem `.subactor/.governance/.planfile` (**`9.2x`** przyspieszenie zbierania kontekstu),
  - ekstraktor `imported_symbols` (kontrakt re-eksportu i monkeypatchy z całego repozytorium),
  - angielskie dyrektywy domenowe (`_CODE_PRINCIPLE_DIRECTIVES`), zmniejszające długość promptu o `-34%` i koszt w `monolith3` o `-7.2%` względem `v1`.
- **Co warto dopracować dalej:**
  1. **Jednoliniowy nakaz „Plan-Once” w `triz_v2_lean`:** połączyć lekkość `triz_v2_lean` (`-34%` promptu) z jednoetapowym krokiem „wypisz mapę modułów i symboli zanim zaczniesz tworzyć pliki”, który dał `triz_v1_verbose` `3/3 (100%)` i `27.5k` outputu zamiast `63.9k`.
  2. **Automatyczny *single-shot* `ruff --fix` / AST-check po stronie narzędzia**, zanim agent skończy budżet czasu na ręczne poprawki importów.
  3. **Bezpośredni hook w `uribus_trigger.py` i `subactor-coding-agent`:** wstrzykujący `render_rich_agent_brief(..., style="lean")` przy `CC >= 25`, monolitach `LOC >= 1000` lub powtórzonych awariach `circuit_breaker >= 1`.
