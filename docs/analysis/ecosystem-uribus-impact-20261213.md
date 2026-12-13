<!-- metafile: {"id": "triz-ecosystem-uribus-impact-20261213", "kind": "analysis", "version": "0.6.0", "updated": "2026-12-13", "owner": "wellmanifest/triz", "authority": "ADVISORY"} -->

# Integracja UriBus, kontekst wielonarzędziowy i benchmark międzyekosystemowy (`2026-12-13`)

**Authority:** `ADVISORY` (`wellmanifest/triz` dostarcza diagnozę, mapowanie sygnałów i ustrukturyzowany kontekst zero-LLM; nigdy nie nadaje uprawnień wykonania ani merge'u).

## 1. Integracja na żywo z UriBus (`127.0.0.1:18799`)

Moduł [triz_standard.py](../../src/triz_standard.py) komunikuje się wyłącznie po loopbacku (`_validate_loopback_base`) z `uritime/urtlog` REST (`/v1/uribus/status` i `/v1/uribus/call`), a [failure_bridge.json](../../data/failure_bridge.json) (`v0.6.0`) obejmuje **37 reguł kanonicznych** wraz z aliasami oraz automatycznym odcinaniem prefiksu `pr-\d+:`.

### Wynik audytu żywych blokerów UriBus (`triz_standard audit-uribus`)
- **Węzeł:** `http://127.0.0.1:18799` (`75` handlerów), okno `86 400 s`, **`total_failed: 400`** w **`16`** repozytoriach, `plan_to_log.conversion_rate: 0.999` (`999` planów, mediana `12.065 ms`).
- **Klasy awarii (`failure_class_audit`):** **`369 / 400` (`92.25%`)** zmapowane do Mostu TRIZ:
  - `TRANSIENT_INFRA_FAILURE` (`27:25`, `in_time`, `deterministic_repair`): `337` (`transient_infra`),
  - `LIM-DEPENDENCY-005` (`35:27`, `upon_condition`, `deterministic_repair`): `22` (`env_drift`),
  - `LEASE_EXPIRED_FLOOD` (`39:27`, `in_space`, `human_gate_tellmesh`): `10` (`state_corruption`),
  - pozostałe `31`: jawnie niezmapowane `unknown`.
- **Kody przyczyn (`reason_code_audit`):** **`23 / 31` (`74.19%`)** zmapowane (`100%` właściwych kodów diagnostycznych, w tym `shs_sensor_failed`, `pr-558:MISSING_IDLE_TAKEOVER_CONTROLLER`, `pr-8:ONEDEV_FAILED`, `pr-8:BLOCKED_CODE_CONFLICT`, `CODING-ALLOCATOR-ADMISSION-REQUIRED`, `CODING-EXECUTION-FAILED`), podczas gdy wpisy bez kodu (`<no reason_code>`), `owner_approved_remediation` oraz surowe URI ticketów (`proc://planfile/tickets/...`) pozostają uczciwie w `unmapped_codes`.
- **Publikacja wyniku benchmarku na żywo (`proc://uribus/eval/record`):**
  - `ok: true`, `status: "succeeded"`, `plan_event_id: "uribus-plan-43cb722c555241c8"`, `log_event_id: "uribus-log-43cb722c555241c8"`, `event_id: "eval-d1456529d2c61b76aab8ef912a01d4b1"`, `score: 95`, `next_action: "complete"`.

---

## 2. Kontekst wielonarzędziowy zero-LLM ([triz_context.py](../../src/triz_context.py))

Nowy moduł `triz_context` (`$0` tokenów, stdlib-only) wzbogaca brief agenta o sześć źródeł kontekstu lokalnego:
1. **Analiza AST funkcji i wywołań:** dokładny zakres linii celu + lista bezpośrednich `callees` wewnątrz refaktoryzowanej funkcji.
2. **Wywołujący (`external_callers`) i mapa pokrycia testami:** rozróżnienie `direct_symbol_tests` od `module_level_tests` oraz jawne `evidence_gaps`.
3. **Ewolucja pliku w `git log -n 5 --oneline`:** widoczne ostatnie poprawki i kontrakty historyczne.
4. **Pamięć negatywna UriBus (`circuit_breaker` + `repo_failures_24h`):** sprawdzenie, czy cel nie ma już serii zerowego postępu w pętli autonomii.
5. **Detektor kontraktów ekosystemu (`semcod/*` & `autogrammar/*`):** wykrywanie `.governance/manifest.json`, `project/analysis.toon.yaml` (`code2llm`), `.testless.yml`, `*.doql`, `*.testql` / `testtoon`, `wellmanifest.dsl`.
6. **Warunkowy selektor trybu (`select_guidance_mode` — zasada TRIZ `#35` `upon_condition`):** pełny brief `triz_rich_context` włączany jest przy `CC >= 25`, `cb_streak >= 1` lub zadaniach operacyjnych; trywialne zadania `CC <= 24` otrzymują sam zwięzły tryb `facts_only`.

---

## 3. Wyniki benchmarku międzyekosystemowego (`ab-20261213-ecosystem`)

Przetestowano **5 nowych repozytoriów (`CC >= 25`)** z organizacji `semcod/*`, `autogrammar/*` i `uritime/*` w tymczasowych izolowanych worktree (`baseline` vs `triz_rich_context`, model `openrouter/deepseek/deepseek-v4.1-flash-1017`, `10/10` ukończonych):

| Repo / Funkcja | Ramię | Naprawione | CC (przed→po) | Przemyt >15 | Pytest | Czas (s) | Koszt USD | Churn |
|---|---|---|---:|---:|---|---:|---:|---:|
| `semcod/bottlenecks` (`analyze_metrics`) | `baseline` | yes | 26→1 | 0 | PASS (50) | 48.53 | $0.007451 | 49 |
| `semcod/bottlenecks` (`analyze_metrics`) | `triz_rich_context` | yes | 26→2 | 0 | PASS (50) | **42.85** | $0.008061 | **43** |
| `semcod/archpat` (`build_uritime_plan`) | `baseline` | yes | 33→7 | 0 | PASS (4) | 62.27 | $0.010824 | 154 |
| `semcod/archpat` (`build_uritime_plan`) | `triz_rich_context` | yes | 33→12 | 0 | PASS (4) | 63.75 | **$0.008045** | 177 |
| `autogrammar/doql` (`project_self_view`) | `baseline` | yes | 25→4 | 0 | PASS (6) | 41.35 | $0.006855 | 57 |
| `autogrammar/doql` (`project_self_view`) | `triz_rich_context` | yes | **25→1** | 0 | PASS (6) | 49.44 | $0.010291 | 134 |
| `autogrammar/testql` (`_expand_flow`) | `baseline` | yes | 28→2 | 0 | PASS (38) | 45.13 | $0.009461 | 105 |
| `autogrammar/testql` (`_expand_flow`) | `triz_rich_context` | yes | 28→3 | 0 | PASS (38) | **35.63** | **$0.005973** | **89** |
| `uritime/urtlog` (`grants_from_approved_decisions`) | `baseline` | yes | 56→10 | 0 | PASS (21) | 61.98 | $0.012103 | 192 |
| `uritime/urtlog` (`grants_from_approved_decisions`) | `triz_rich_context` | yes | 56→13 | 0 | PASS (21) | **49.04** | $0.013183 | 198 |

### Zestawienie łączne wszystkich `8` parowanych zadań (`7` repozytoriów, `4` organizacje)

Łącząc [ab-20261213-triz-autonomy](ab-20261213-triz-autonomy/REPORT.md) (`maskservice/c2004`, `semcod/koru`) oraz [ab-20261213-ecosystem](ab-20261213-ecosystem/REPORT.md) (`semcod/bottlenecks`, `semcod/archpat`, `autogrammar/doql`, `autogrammar/testql`, `uritime/urtlog`):

| Zestaw | Porównanie | Naprawione | Śr. CC po | Czas śr. | Tokeny `in` / `reason` | Suma USD | Śr. churn |
|---|---|---:|---:|---:|---|---:|---:|
| **5 ciężkich repo (`CC >= 25`)** | `triz_rich_context` vs `baseline` | `5/5` vs `5/5` | `6.20` vs `4.80` (`+1.40`) | **`48.14s` vs `51.85s` (`-7.2%`)** | **`180 847`** vs `187 117` | **`$0.045553` vs `$0.046694` (`-2.4%`)** | `128.2` vs `111.4` (`+15.1%`) |
| **Wszystkie 8 zadań (7 repozytoriów)** | `triz_with_hotspots` / `triz_rich` vs `baseline` | `8/8` vs `8/8` | `6.62` vs `6.38` (`+0.24`) | `47.41s` vs `44.31s` (`+7.0%`) | **`283 035` / `25 456`** vs `292 873` / `27 792` | **`$0.072321` vs `$0.075586` (`-4.3%`)** | `133.2` vs `125.9` (`+5.8%`) |

### Kluczowe wnioski empiryczne
1. **Walidacja hipotezy `CC >= 25` z `v0.5.0`:** na zestawie 5 ciężkich funkcji (`CC=25..56`) `triz_rich_context` był zarówno **szybszy (`-7.2%`)**, jak i **tańszy (`-2.4%`)** od `baseline` — na `autogrammar/testql` skrócił czas o `21.1%` i koszt o `36.9%`, a na `uritime/urtlog` (`CC=56`) skrócił czas o `20.9%` (`49.04 s` vs `61.98 s`).
2. **Spadek tokenów wejściowych i rozumowania w całej próbie:** w 8 parach we wszystkich 4 organizacjach kontekst wielonarzędziowy zmniejszył zużycie tokenów wejściowych o **`-3.4%`**, tokenów rozumowania o **`-8.4%`** oraz łączny koszt USD o **`-4.3%`** przy **`0`** przemyconych helperów (`> 15`).
3. **Uczciwe ograniczenie:** w 5 nowych repozytoriach oba ramiona rozwiązały `100%` zadań poniżej limitu `15`, ale `baseline` zszedł średnio nieco niżej z końcowym CC (`4.80` vs `6.20`) oraz niższym churnem (`111.4` vs `128.2`), bo model bez dodatkowych sekcji dzielił funkcje bardziej minimalistycznie. Prawdziwa przewaga `wellmanifest/triz` ujawnia się więc najmocniej przy **drogich/złożonych plikach z wieloma zależnościami i w klasyfikacji/rozwikływaniu blokad operacyjnych UriBus/autonomii**.
