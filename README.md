# wellmanifest/triz

**Normatywny standard i silnik „Mostu TRIZ” (Teoria Rozwiązywania Innowacyjnych Zadań) dla ekosystemu `wellmanifest/*`, projektów sprzętowo-programowych `maskservice/*` oraz pętli autonomicznych.**

Status: `0.8.0` · Authority: **`ADVISORY`** (TRIZ systematyzuje i ukierunkowuje analizę sprzeczności; nigdy nie nadaje uprawnień wykonania ani merge'u).

## HOME vs ADOPT (macierz granic)

| Zakres | HOME | Uwagi |
| --- | --- | --- |
| **39 parametrów inżynierskich, 40 zasad wynalazczych, Macierz Sprzeczności (kolejność patentowa), 4 reguły rozdzielenia fizycznego i walidator `wellmanifest.triz/case/v1`** | **ten pakiet** | Bez zależności zewnętrznych (`stdlib only`), fail-closed |
| Remediations środowiskowe (ENOSPC, dependency drift, CI lock) | `wellmanifest/nolimits` | TRIZ pomaga przeprojektować architekturę, `nolimits` klasyfikuje limit |
| Planfile / tickety i izolacja worktree | `wellmanifest/new-project`, `wellmanifest/worktrees` | Karta `triz-case` może linkować do ticketa Planfile, nie zastępuje lease'a |
| Zgody człowieka i wykonywanie operacji uprzywilejowanych | `tellmesh`, `cotutorial`, `wellmanifest/authority-lifecycle` | Rozwiązanie TRIZ wymagające uprawnień przechodzi przez CoTutorial + TellMesh |
| Sygnały i ocena po wykonaniu | `wellmanifest/uribus` | UriBus dostarcza powtarzalne sprzeczności operacyjne do analizy TRIZ |

---

## Jak działa „Most TRIZ” w praktyce

```mermaid
flowchart LR
    P["1. Problem konkretny (np. lekki, a mocny stolik / wolne I2C)"] --> C["2. Uogólnienie: Sprzeczność techniczna (+#14 vs -#1)"]
    C --> M["3. Macierz TRIZ (kolejność wg statystyki patentów: 1, 8, 40, 15)"]
    M --> E["4. Ocena WSZYSTKICH wskazanych zasad (zastosuj / adaptuj / odrzuć)"]
    E --> S["5. Konkretne rozwiązanie + weryfikacja (testy / metryki)"]
```

Dlaczego kolejność w macierzy to `[1, 8, 40, 15]`, a nie `[1, 8, 15, 40]`?  
Bo Altshuller uporządkował zasady według **częstości występowania w patentach** dla danej pary sprzeczności — najpierw otrzymujesz wskazówki statystycznie najsilniejsze. Zasady niepasujące (np. `#8 Przeciwwaga` dla zwykłego stolika przenośnego) odrzucasz **jawnie z uzasadnieniem**, zamiast wybiórczo zgadywać.

---

## Szybki start CLI (`stdlib only`)

```bash
cd /home/tom/github/wellmanifest/triz

# 1. Klasyczny przypadek stolika (#14 Wytrzymałość vs #1 Masa obiektu ruchomego)
PYTHONPATH=src python3 -m triz_standard lookup --improve 14 --worsen 1

# 2. Rozdzielenie sprzeczności fizycznej (np. tryb dev vs prod)
PYTHONPATH=src python3 -m triz_standard separate --dimension upon_condition

# 3. Walidacja wszystkich 10 przypadków pilotażowych (textbook + maskservice + autonomia)
PYTHONPATH=src python3 -m triz_standard validate-catalog examples/pilot-catalog.json

# 4. Wygenerowanie raportu Markdown + Mermaid z jednego przypadku
PYTHONPATH=src python3 -m triz_standard render-markdown examples/case-01-maskservice-stacknet-ui-latency.json

# 5. Wygenerowanie szkicu ticketa Planfile (advisory argv + opis Mostu TRIZ)
PYTHONPATH=src python3 -m triz_standard export-planfile-draft examples/case-04-maskservice-domains-qualification-drift.json

# 6. Mostowanie limitu NoLimits / sygnału UriBus / objawu Maskservice na Most TRIZ
PYTHONPATH=src python3 -m triz_standard bridge-signal --code LIM-WORKTREE-004
PYTHONPATH=src python3 -m triz_standard list-signals --category nolimits

# 7. Zwięzły brief Mostu TRIZ dla agenta kodującego + audyt żywej bazy SQLite autonomii
PYTHONPATH=src python3 -m triz_standard render-brief --code CODE_COMPLEXITY_OVER_LIMIT --target scripts/check_stacknet_addressing.py::audit
PYTHONPATH=src python3 -m triz_standard audit-sqlite ~/.local/state/subactor/willman-observation-autonomy/controller/autonomy.sqlite

# 8. Integracja UriBus + kontekst wielonarzędziowy (`lean`/`verbose`) + audyt 6-etapowej gotowości autonomii
PYTHONPATH=src python3 -m triz_standard audit-uribus
PYTHONPATH=src python3 -m triz_standard enrich-context --repo /home/tom/github/semcod/fixos --file fixos/diagnostics/service_cleanup.py --function build_safe_age_actions --style lean
PYTHONPATH=src python3 -m triz_standard audit-autonomy-readiness
```

---

## Pilotaż: 10 zwalidowanych przypadków (`examples/pilot-catalog.json`)

| ID | Domena / Repo | Sprzeczność (`+ : -`) | Wskazania macierzy | Status |
| --- | --- | --- | --- | --- |
| `triz-00-portable-table` | textbook (`wellmanifest/triz`) | `14:1` Wytrzymałość vs Masa ruchoma | `[1, 8, 40, 15]` (odrzucone `#8`) | `reference` |
| `triz-01-maskservice-stacknet-ui-latency` | `maskservice/stacknet` (`PR #273-#275`) | `9:27` Prędkość vs Niezawodność | `[11, 35, 27, 28]` + `in_time` | `verified` |
| `triz-02-maskservice-c2004-lp-calibration-cache` | `maskservice/c2004` (`PR #1158, #1160`) | `28:25` Dokładność pomiaru vs Strata czasu | `[24, 34, 28, 32]` + `upon_condition` | `verified` |
| `triz-03-maskservice-firmware-flash-dev-vs-prod` | `maskservice/{stacknet,displaynet,fleet}` | `39:27` Produktywność vs Niezawodność | `[1, 35, 10, 38]` + `upon_condition` | `verified` |
| `triz-04-maskservice-domains-qualification-drift` | `maskservice/domains` (`telemetry-test`) | `35:27` Adaptacja vs Niezawodność | `[35, 13, 8, 24]` + `between_whole_and_parts` | `verified` |
| `triz-05-autonomy-fleet-stale-leases-timeout` | `subactor/coding-agent`, `uri-pot/uritask` | `39:27` Produktywność vs Niezawodność (`<30 s`) | `[1, 35, 10, 38]` + `in_space` | `verified` |
| `triz-06-autonomy-tellmesh-strict-csp-vs-interactive-ui` | `tellmesh/tellmesh-com` (`PR #214`) | `33:27` Łatwość obsługi vs Niezawodność CSP | `[17, 27, 8, 40]` + `in_space` | `verified` |
| `triz-07-autonomy-coding-agent-reconciler-worktree-blindness` | `subactor/coding-agent` (`PR #461`) | `28:36` Dokładność vs Złożoność | `[26, 24, 32, 28]` + `in_space` | `verified` |
| `triz-08-autonomy-willman-observation-awaiting-rule-backlog` | `heyasa/willman` (`dec_a7dc62df06f53e79`) | `38:27` Automatyzacja vs Niezawodność | `[11, 27, 32]` + `upon_condition` | `verified` |
| `triz-09-autonomy-coding-agent-orphan-project-jobs` | `subactor/platform` (`willman-project-jobs`) | `39:27` Produktywność vs Niezawodność | `[1, 35, 10, 38]` + `upon_condition` | `proposed` |

---

## Dokumentacja (`wellmanifest/docs`)

- [Indeks dokumentacji](docs/README.md)
- [Specyfikacja normatywna (`SPEC.md`)](docs/information/SPEC.md)
- [Przewodnik wdrożeniowy (`ADOPTION_GUIDE.md`)](docs/information/ADOPTION_GUIDE.md)
- [Analiza pilotażowa `maskservice/*` i autonomii (`pilot-maskservice-and-autonomy.md`)](docs/analysis/pilot-maskservice-and-autonomy.md)
- [Wpływ praktyczny na autonomię i wyniki A/B (`autonomy-impact-20261213.md`)](docs/analysis/autonomy-impact-20261213.md)
- [Integracja UriBus, `triz_context` i benchmark 5 repo (`ecosystem-uribus-impact-20261213.md`)](docs/analysis/ecosystem-uribus-impact-20261213.md)
- [Gotowość do pracy autonomicznej + stress-benchmark 10 zadań (`autonomy-readiness-and-stress10-20261213.md`)](docs/analysis/autonomy-readiness-and-stress10-20261213.md)
- [Pilotaż 3 monolitów (`3×3`), analiza bez/z TRIZ i pętla doradcza (`monolith3-and-baseline-critique-20261213.md`)](docs/analysis/monolith3-and-baseline-critique-20261213.md)
- [Benchmark A/B 3-ramienny na `c2004` i `koru` (`ab-20261213-triz-autonomy/REPORT.md`)](docs/analysis/ab-20261213-triz-autonomy/REPORT.md)
- [Benchmark A/B międzyekosystemowy na 5 repo (`ab-20261213-ecosystem/REPORT.md`)](docs/analysis/ab-20261213-ecosystem/REPORT.md)
- [Stress-benchmark 10 zadań `CC=22..101` (`ab-20261213-stress10/REPORT.md`)](docs/analysis/ab-20261213-stress10/REPORT.md)
- [Pilotaż 3 monolitów `1229–2417 LOC` (`ab-20261213-monolith3/REPORT.md`)](docs/analysis/ab-20261213-monolith3/REPORT.md)
