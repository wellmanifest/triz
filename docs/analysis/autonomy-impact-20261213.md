<!-- metafile: {"id": "triz-autonomy-impact-20261213", "kind": "analysis", "version": "0.5.0", "updated": "2026-12-13", "owner": "wellmanifest/triz", "authority": "ADVISORY"} -->

# Wpływ praktyczny `wellmanifest/triz` na realizację zadań w autonomii (`2026-12-13`)

**Authority:** `ADVISORY` (`wellmanifest/triz` ukierunkowuje diagnozę, refaktoryzację i dobór pasów naprawczych — nigdy nie nadaje uprawnień wykonania ani merge'u).

## Streszczenie wykonawcze

Praktyczne testy wdrożenia `wellmanifest/triz` (`v0.5.0`) na trzech niezależnych warstwach dowodowych pokazują **gdzie Most TRIZ przynosi największy mierzalny zysk, a gdzie wprowadza zbędny narzut**:

1. **Warstwa operacyjna (pilotaże LIVE `triz-04`..`triz-08`):** największy skok przepustowości autonomii — odblokowanie pętli kwalifikacji `maskservice/domains` (`0 -> 6/6 passed` + automatyczny re-use bez kosztu ponownego uruchamiania testów), usunięcie `1 149` osieroconych lease'ów bez błędów repo, spadek `registry-reconcile` z `85 -> 1`, redukcja `autonomy.sqlite` o `92.7%` wierszy (`739 -> 54`) oraz `0` aktywnych operacyjnych usług systemd w stanie `failed`.
2. **Warstwa klasyfikacji strumienia zdarzeń (`audit-sqlite` na żywym `willman-observation-autonomy`):** testy praktyczne na bazie produkcyjnej `autonomy.sqlite` natychmiast wykryły lukę w `v0.4.0` — pokrycie wynosiło **`0 / 54` (`0.0%`)** przez brakujące kody z `willmux`, `monag-*`, `fixos` i `uncrash`. Po dodaniu aliasów i 12 kanonicznych reguł w `v0.5.0` pokrycie wzrosło do **`54 / 54` (`100.0%`)**, przypisując każdy otwarty incydent do jednoznacznej sprzeczności, pasa naprawczego i czołowych zasad patentowych.
3. **Warstwa wykonania kodu (kontrolowany benchmark A/B 3-ramienny, `9` przebiegów na `maskservice/c2004` i `semcod/koru`):**
   - `triz_with_hotspots` (Most TRIZ + konkretne hotspoty AST/radon) osiągnął **najniższą średnią złożoność końcową (`7.33` vs `9.00` w baseline, `-1.67 CC`)**, **najniższy łączny koszt tokenów (`$0.026768` vs `$0.028892`, `-7.4%`)** oraz **najmniej tokenów rozumowania (`11 329` vs `14 966`)** przy `3/3` rozwiązanych zadań i `0` przemyconych helperów (`> 15`).
   - Samo dołączenie zasad TRIZ *bez* twardych faktów AST (`triz_principles_only`) zmniejszyło churn (`129.0` vs `150.0` linii, `-14.0%`), ale zwiększyło zużycie tokenów wejściowych (`143 451` vs `105 756`) i koszt (`+16.5%`), ponieważ model eksplorował pliki na własną rękę.
   - Przy prostych zadaniach tuż nad progiem (`koru-skip-conditions`, `CC=18 -> 15`) dodatkowe instrukcje TRIZ wydłużyły czas zegarowy z `37.16 s` do `73.36–74.89 s` (`+45.5%` średnio dla całego zestawu), nie poprawiając odsetka napraw (wszystkie ramiona osiągnęły `100%`).

---

## 1. Warstwa operacyjna: mierzony wpływ na działającą autonomię

| Pilotaż / Sygnał | Przed wdrożeniem TRIZ | Zastosowana zasada TRIZ | Po wykonaniu LIVE (`2026-12-13`) |
|---|---|---|---|
| `triz-04` (`maskservice/domains`) | Błąd `product_revision_changed`, niespójny stan SDK | `#35` profil `2c173cb`, `#13` promocja `2e0f8d60-pr236`, `#24` brama TellMesh `dec_3765f0aaf5bcc448` | **`6 passed in 0.46s`**, `76` plików SDK; kolejny cykl timera użył cache (`reused_from`) bez regresji |
| `triz-05` (`coding-agent` + `uritask`) | `TimeoutExpired` >30 s przy sekwencyjnym skanie; setki wygasłych lease'ów | `#1` podział per repo, `#35` `ThreadPoolExecutor(12)`, `#10` pre-filtr (`dec_e6d492817b3bc934`) | **`476 + 673 = 1 149` wygasłych lease'ów zamkniętych**, `0` błędów repo, `375` worktree zachowanych |
| `triz-06` (`tellmesh/tellmesh-com`) | `Failed to fetch` + niespójne tabele UI pod ścisłym CSP | `#17` Single-Active-Panel, `#27` bezpieczny DOM, `#8` przeniesienie ciężaru na moduły (`PR #214`) | **`testwins` 0.4.2: `0` potwierdzonych błędów** pod produkcyjnym CSP |
| `triz-07` (`subactor/coding-agent`) | `registry-reconcile` widział `85` zmerge'owanych kandydatów w worktree | `#26` izolowane worktree `ticket-403`, `#24` `_filter_for_target_checkout`, `#28` predykcja względem `--root` | **`85 -> 1`** rekordów w `subactor-coding-agent-registry-reconcile.service`, `PR #461` zmerge'owany |
| `triz-08` (`heyasa/willman`) | `739` wierszy w `autonomy.sqlite`, z czego `685 >7d` szumu (`awaiting_rule`/`pending`) | `#11` backup pod `cycle.lock`, `#27` okno `7d`, `#34` archiwum JSONL + `VACUUM` (`dec_a7dc62df06f53e79`) | **`739 -> 54` wiersze (`-92.7%`)**, **`581 632 -> 49 152 B` (`-91.5%`)**, `stale_gt_7d: 0` |
| Zdrowie usług (`systemd --user`) | Awaria `subactor-host-doctor.service` i `subactor-autonom-user.service` | Pośrednik wydań + pełne SHA / PR #768 w `subactor/platform` | **`subactor-host-doctor` `problems: []`**, **`0` aktywnych operacyjnych usług failed** |

### Bezpośredni efekt diagnostyczny po `triz-08`
Po odcięciu `685` historycznych wierszy w `autonomy.sqlite` na powierzchni zostały wyłącznie **`54` bieżące obserwacje** (z ostatnich 7 dni), z których natychmiast widać prawdziwe wąskie gardło:
- **`WMX-WINDOW-LOAD-FAILED` (`23` wiersze / `42.6%`)** — niestabilność ładowania okien `willmux` (`33:27`),
- **`AUTONOMY_UNIT_FAILED` (`8` wierszy / `14.8%`)** + **`LIM-RESOURCE-006` (`7` wierszy / `13.0%`: `FIXOS-CPU/MEMORY/SWAP`, `HOST_LOAD_SATURATION`, `HOST_UNREAPED_CHILDREN`)**,
- **`OBSERVATION-SOURCE-STALE` (`5` wierszy / `9.3%`)**.

Dodatkowo odczyt logów `subactor-coding-agent.service` ujawnił stan **`executed: false, reason: "queue_empty"`** (`74` tickety w `project_path_deferrals.json`, a `admitted: 16`, `denied: 884` w `fleet_admission` przez `already_claimed` i `verification_gate_missing`) — dokładnie zmapowane w `failure_bridge.json` jako `AUTONOMY_ELIGIBLE_PROJECTS_ZERO` i `LIM-GOVERNANCE-009`.

---

## 2. Warstwa strumienia sygnałów: luka w `v0.4.0` i naprawa w `v0.5.0`

| Wersja `wellmanifest/triz` | Rekordy w `autonomy.sqlite` | Zmapowane | Niezmapowane | Pokrycie | Rozkład po pasach naprawczych |
|---|---:|---:|---:|---:|---|
| `0.4.0` (przed testem LIVE) | 54 | 0 | 54 | **`0.0%`** | Brak obsługi prefiksów vendorowych (`FIXOS-*`, `WMX-*`, `MONAG`/`UNCRASH`) |
| `0.5.0` (po dodaniu aliasów i 12 reguł) | 54 | 54 | 0 | **`100.0%`** | `code_repair: 25` (`46.3%`), `deterministic_repair: 24` (`44.4%`), `autonomy_gate: 3` (`5.6%`), `human_gate_tellmesh: 2` (`3.7%`) |

Najważniejszy wniosek inżynierski z testu LIVE: **słownik TRIZ nie może zakładać czystych akademickich kodów** — w praktyce operacyjnej te same sprzeczności przychodzą jako dziesiątki nazw specyficznych dla narzędzi (`FIXOS-DISK`, `FIXOS-CPU`, `LEASE-EXPIRED`, `HOST_LOAD_SATURATION`, `GOV-WORK-START-001`). Zamiast duplikować reguły (co psułoby zasadę DRY), `v0.5.0` normalizuje aliasy na poziomie `bridge_signal()`.

---

## 3. Warstwa wykonania kodu: kontrolowany benchmark A/B (`ab-20261213-triz-autonomy`)

Przetestowano **3 rzeczywiste, wcześniej nieużywane w innych benchmarkach zadania o wysokim CC** na modelu `openrouter/deepseek/deepseek-v4.1-flash-1017` w izolowanych worktree (`maskservice/c2004` i `semcod/koru`):
1. `c2004-stacknet-audit` (`scripts/check_stacknet_addressing.py::audit`, `CC 40 -> <=15`, `42` testy pytest),
2. `c2004-fleet-addresses` (`scripts/resolve-fleet-node-addresses.py::_role_addresses`, `CC 35 -> <=15`, `26` testów pytest),
3. `koru-skip-conditions` (`src/koru/autonomy/cycle/cycle_skip_conditions.py::_check_autopilot_skip_conditions`, `CC 18 -> <=15`, `3` testy pytest).

| Ramię | Naprawione | Śr. końcowe CC | Przemyt CC > 15 | Śr. czas (s) | Tokeny `in` / `reason` | Śr. koszt USD | Suma USD | Śr. churn |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| `baseline` | `3/3 (100%)` | `9.00` | `0` | **`31.74`** | `105 756` / `14 966` | `$0.009631` | `$0.028892` | `150.0` |
| `triz_principles_only` | `3/3 (100%)` | `8.00` (`-1.00`) | `0` | `41.39` (`+30.4%`) | `143 451` / `12 236` | `$0.011222` (`+16.5%`) | `$0.033666` | **`129.0` (`-14.0%`)** |
| `triz_with_hotspots` | `3/3 (100%)` | **`7.33` (`-1.67`)** | `0` | `46.18` (`+45.5%`) | **`102 188` / `11 329`** | **`$0.008923` (`-7.4%`)** | **`$0.026768`** | `141.7` (`-5.5%`) |

Szczegółowa tabela per przebieg znajduje się w [`ab-20261213-triz-autonomy/REPORT.md`](ab-20261213-triz-autonomy/REPORT.md).

### Uczciwa interpretacja wyników A/B
1. **Sama proza TRIZ nie zastępuje faktów ze struktury kodu:** w `triz_principles_only` model zużył o `35.6%` więcej tokenów wejściowych (`143 451` vs `105 756`), bo sam szukał granic funkcji. Gdy do mostu TRIZ dodano zerokosztowy zrzut `radon` (`triz_with_hotspots`), koszt spadł poniżej baseline (`-7.4%`), liczba tokenów rozumowania spadła o `24.3%`, a wynikowe `CC` było najniższe w każdym z dużych zadań (`40 -> 7` i `35 -> 2`, średnio `7.33` vs `9.00`).
2. **Koszt czasowy przy zadaniach prostych:** na `koru-skip-conditions` (`CC=18 -> 15`) oba ramiona TRIZ działały dłużej (~`73–75 s` vs `37 s`), mimo że `triz_with_hotspots` był tańszy tokenowo (`$0.008277` vs `$0.010480`). Natomiast na najtrudniejszych funkcjach `c2004` (`CC=40` i `CC=35`) `triz_principles_only` był szybszy od baseline (`26.25 s` vs `30.69 s` i `24.56 s` vs `27.36 s`), a `triz_with_hotspots` uzyskał `CC 35 -> 2`.
3. **Wniosek architektoniczny dla `coding-agent` / `uritask` (warunkowe wstrzykiwanie `render-brief`, zasada `#35`):**
   - **TAK (`always`):** dla incydentów systemowych (`audit-sqlite` + `bridge-signal`), blokad procesowych i dużych refaktoryzacji (`CC >= 25` lub powtarzalne niepowodzenia w `circuit_breaker >= 1`) z obowiązkowym dołączeniem hotspotów AST.
   - **NIE (pomijać):** dla trywialnych lokalnych poprawek (`CC <= 20` z czystym testem), gdzie sam zwięzły fakt z parsera wystarcza i jest szybszy.
