# Cross-Ecosystem Paired A/B Benchmark (`ab-20261213-ecosystem`)

- Model: `openrouter/deepseek/deepseek-v4.1-flash-1017` | Recorded: `2026-12-13T20:20:28.410639+00:00` | Authority: `ADVISORY`

## 1. Arm Summary (5 repos across `semcod/*`, `autogrammar/*`, `uritime/*`)

| Arm | Fixed | Avg Target CC | Smuggled | Avg Agent (s) | Input Tokens | Reasoning Tokens | Avg Cost USD | Total Cost | Avg Churn |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `baseline` | 5/5 (100.0%) | 4.80 | 0 | 51.85 | 187117 | 12826 | $0.009339 | $0.046694 | 111.4 |
| `triz_rich_context` | 5/5 (100.0%) | 6.20 | 0 | 48.14 | 180847 | 14127 | $0.009111 | $0.045553 | 128.2 |

**Paired Delta (`triz_rich_context` vs `baseline`):** ΔFixed=+0, ΔSmuggled=+0, ΔAvgCC=+1.40, ΔDuration=-7.2%, ΔCost=-2.4%, ΔChurn=+15.1%

## 2. Per-Run Breakdown

| Repo / Task | Arm | Fixed | CC (before→after) | Smuggled | Pytest | Agent (s) | Cost USD | Churn |
|---|---|---|---|---:|---|---:|---:|---:|
| `semcod/bottlenecks` (`analyze_metrics`) | `baseline` | yes | 26→1 | 0 | PASS (50) | 48.53 | $0.007451 | 49 |
| `semcod/bottlenecks` (`analyze_metrics`) | `triz_rich_context` | yes | 26→2 | 0 | PASS (50) | 42.85 | $0.008061 | 43 |
| `semcod/archpat` (`build_uritime_plan`) | `baseline` | yes | 33→7 | 0 | PASS (4) | 62.27 | $0.010824 | 154 |
| `semcod/archpat` (`build_uritime_plan`) | `triz_rich_context` | yes | 33→12 | 0 | PASS (4) | 63.75 | $0.008045 | 177 |
| `autogrammar/doql` (`project_self_view`) | `baseline` | yes | 25→4 | 0 | PASS (6) | 41.35 | $0.006855 | 57 |
| `autogrammar/doql` (`project_self_view`) | `triz_rich_context` | yes | 25→1 | 0 | PASS (6) | 49.44 | $0.010291 | 134 |
| `autogrammar/testql` (`_expand_flow`) | `baseline` | yes | 28→2 | 0 | PASS (38) | 45.13 | $0.009461 | 105 |
| `autogrammar/testql` (`_expand_flow`) | `triz_rich_context` | yes | 28→3 | 0 | PASS (38) | 35.63 | $0.005973 | 89 |
| `uritime/urtlog` (`grants_from_approved_decisions`) | `baseline` | yes | 56→10 | 0 | PASS (21) | 61.98 | $0.012103 | 192 |
| `uritime/urtlog` (`grants_from_approved_decisions`) | `triz_rich_context` | yes | 56→13 | 0 | PASS (21) | 49.04 | $0.013183 | 198 |

## 3. Live UriBus Publication

- `proc://uribus/eval/record`: ok=`True` status=`succeeded` plan_event_id=`uribus-plan-43cb722c555241c8` log_event_id=`uribus-log-43cb722c555241c8`
