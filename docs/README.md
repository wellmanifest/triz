# Indeks dokumentacji `wellmanifest/triz`

| ID | Kategoria | Dokument | Wersja | Zakres |
| --- | --- | --- | --- | --- |
| `triz-spec` | information | [`docs/information/SPEC.md`](information/SPEC.md) | `0.1.0` | Kontrakt `wellmanifest.triz/*`, reguły walidacji `TRIZ-*`, 39 parametrów, 40 zasad, Most TRIZ |
| `triz-adoption` | information | [`docs/information/ADOPTION_GUIDE.md`](information/ADOPTION_GUIDE.md) | `0.1.0` | Jak osadzać TRIZ w `maskservice/*`, ticketach Planfile, `UriBus` i `CoTutorial + TellMesh` |
| `triz-pilot-analysis` | analysis | [`docs/analysis/pilot-maskservice-and-autonomy.md`](analysis/pilot-maskservice-and-autonomy.md) | `0.4.0` | Analiza pilotażowa przypadków `maskservice/*` i bieżącej pętli autonomii |
| `triz-autonomy-impact-20261213` | analysis | [`docs/analysis/autonomy-impact-20261213.md`](analysis/autonomy-impact-20261213.md) | `0.5.0` | Empiryczny raport wpływu na autonomię (pilotaże LIVE, `audit-sqlite` `0% -> 100%`, benchmark A/B `c2004` + `koru`) |
| `triz-ab-20261213` | analysis | [`docs/analysis/ab-20261213-triz-autonomy/REPORT.md`](analysis/ab-20261213-triz-autonomy/REPORT.md) | `0.5.0` | Surowy raport 3-ramiennego benchmarku A/B (`baseline` vs `triz_principles_only` vs `triz_with_hotspots`) |
| `triz-ecosystem-uribus-impact-20261213` | analysis | [`docs/analysis/ecosystem-uribus-impact-20261213.md`](analysis/ecosystem-uribus-impact-20261213.md) | `0.6.0` | Integracja na żywo z UriBus (`127.0.0.1:18799`), wielonarzędziowy kontekst `$0` oraz podsumowanie 8 zadań z 7 repo i 4 organizacji |
| `triz-ecosystem-ab-20261213` | analysis | [`docs/analysis/ab-20261213-ecosystem/REPORT.md`](analysis/ab-20261213-ecosystem/REPORT.md) | `0.6.0` | Benchmark A/B w 5 repo z `semcod/*`, `autogrammar/*` i `uritime/*` |
| `triz-autonomy-readiness-20261213` | analysis | [`docs/analysis/autonomy-readiness-and-stress10-20261213.md`](analysis/autonomy-readiness-and-stress10-20261213.md) | `0.7.0` | 6-etapowy audyt gotowości autonomicznej, lista luk oraz synteza 18 zadań (`36` przebiegów, `14` repo, `4` org.) |
| `triz-stress10-ab-20261213` | analysis | [`docs/analysis/ab-20261213-stress10/REPORT.md`](analysis/ab-20261213-stress10/REPORT.md) | `0.7.0` | Stress-benchmark 10 zadań (`20` przebiegów, `CC=22..101`) w `semcod/*`, `autogrammar/*`, `uritime/*` i `maskservice/*` |
| `triz-monolith3-critique-20261213` | analysis | [`docs/analysis/monolith3-and-baseline-critique-20261213.md`](analysis/monolith3-and-baseline-critique-20261213.md) | `0.8.0` | Pilotaż 3 monolitów (`3×3`), wady metody bez TRIZ, wpływ `triz_v2_lean` oraz usługa `wellmanifest-triz-advisor` |
| `triz-monolith3-ab-20261213` | analysis | [`docs/analysis/ab-20261213-monolith3/REPORT.md`](analysis/ab-20261213-monolith3/REPORT.md) | `0.8.0` | Surowe wyniki pilotażu `3×3` (`sumd`, `diagit`, `fixos`) z bramkami LOC/CC/pytest/ruff |
