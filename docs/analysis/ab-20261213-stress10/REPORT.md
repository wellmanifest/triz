# 10-Task Cross-Ecosystem Stress Benchmark (`ab-20261213-stress10`)

- Model: `openrouter/deepseek/deepseek-v4.1-flash-1017` | Recorded: `2026-12-13T20:37:54.312905+00:00` | Authority: `ADVISORY`

## 1. Overall Arm Summary (10 repositories, 20 runs, CC=22..101)

| Arm | Fixed | Avg CC After | Smuggled | Timeouts | Avg Agent (s) | Input Tokens | Reasoning Tokens | Total Cost | Avg Churn |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `baseline` | 10/10 (100.0%) | 7.50 | 0 | 0 | 41.27 | 417382 | 46526 | $0.112404 | 231.1 |
| `triz_rich_context` | 10/10 (100.0%) | 6.70 | 0 | 0 | 50.98 | 426385 | 53456 | $0.120630 | 228.4 |

**Paired Delta (`triz_rich_context` vs `baseline`):** ΔFixed=+0, ΔSmuggled=+0, ΔAvgCC=-0.80, ΔDuration=+23.5%, ΔCost=+7.3%, ΔChurn=-1.2%

## 2. Stratified by Complexity Tier (`mid_22_33` vs `monolith_ge55`)

| Tier | Arm | Fixed | Avg CC After | Smuggled | Avg Agent (s) | Total Cost |
|---|---|---:|---:|---:|---:|---:|
| `mid_22_33` | `baseline` | 6/6 (100.0%) | 7.17 | 0 | 31.89 | $0.047753 |
| `mid_22_33` | `triz_rich_context` | 6/6 (100.0%) | 4.67 | 0 | 40.41 | $0.051198 |
| `monolith_ge55` | `baseline` | 4/4 (100.0%) | 8.00 | 0 | 55.35 | $0.064651 |
| `monolith_ge55` | `triz_rich_context` | 4/4 (100.0%) | 9.75 | 0 | 66.82 | $0.069432 |

## 3. Per-Run Breakdown

| Repo / Function | Tier | Arm | Fixed | CC (before→after) | Smuggled | Pytest | Agent (s) | Cost USD | Churn | Notes |
|---|---|---|---|---:|---:|---|---:|---:|---:|---|
| `semcod/fixos` (`route_nl_to_uri`) | `monolith_ge55` | `baseline` | yes | 55→13 | 0 | PASS (4) | 79.94 | $0.021018 | 604 | ok |
| `semcod/fixos` (`route_nl_to_uri`) | `monolith_ge55` | `triz_rich_context` | yes | 55→13 | 0 | PASS (4) | 74.17 | $0.018993 | 539 | ok |
| `semcod/search` (`_call_tool`) | `monolith_ge55` | `baseline` | yes | 100→3 | 0 | PASS (7) | 32.89 | $0.013881 | 403 | ok |
| `semcod/search` (`_call_tool`) | `monolith_ge55` | `triz_rich_context` | yes | 100→3 | 0 | PASS (7) | 57.17 | $0.013946 | 400 | ok |
| `semcod/diagit` (`window_comparison`) | `monolith_ge55` | `baseline` | yes | 61→9 | 0 | PASS (10) | 57.17 | $0.016242 | 439 | ok |
| `semcod/diagit` (`window_comparison`) | `monolith_ge55` | `triz_rich_context` | yes | 61→9 | 0 | PASS (10) | 78.57 | $0.018579 | 504 | ok |
| `semcod/flowguard` (`_execute_dag`) | `mid_22_33` | `baseline` | yes | 25→8 | 0 | PASS (3) | 27.73 | $0.010794 | 148 | ok |
| `semcod/flowguard` (`_execute_dag`) | `mid_22_33` | `triz_rich_context` | yes | 25→6 | 0 | PASS (3) | 27.37 | $0.009421 | 158 | ok |
| `semcod/repo2brief` (`render_markdown`) | `mid_22_33` | `baseline` | yes | 28→3 | 0 | PASS (19) | 27.50 | $0.006453 | 181 | ok |
| `semcod/repo2brief` (`render_markdown`) | `mid_22_33` | `triz_rich_context` | yes | 28→2 | 0 | PASS (19) | 42.18 | $0.009205 | 71 | ok |
| `autogrammar/doql` (`_render_partial`) | `mid_22_33` | `baseline` | yes | 33→9 | 0 | PASS (5) | 25.46 | $0.006026 | 67 | ok |
| `autogrammar/doql` (`_render_partial`) | `mid_22_33` | `triz_rich_context` | yes | 33→8 | 0 | PASS (5) | 31.87 | $0.007352 | 72 | ok |
| `autogrammar/sumd` (`_path_matches_pattern_cached`) | `mid_22_33` | `baseline` | yes | 26→5 | 0 | PASS (37) | 45.22 | $0.010005 | 83 | ok |
| `autogrammar/sumd` (`_path_matches_pattern_cached`) | `mid_22_33` | `triz_rich_context` | yes | 26→6 | 0 | PASS (37) | 59.97 | $0.009055 | 80 | ok |
| `autogrammar/testql` (`parse_assertion_suite`) | `mid_22_33` | `baseline` | yes | 22→9 | 0 | PASS (7) | 37.21 | $0.008037 | 159 | ok |
| `autogrammar/testql` (`parse_assertion_suite`) | `mid_22_33` | `triz_rich_context` | yes | 22→1 | 0 | PASS (7) | 47.49 | $0.008086 | 167 | ok |
| `uritime/urtlog` (`_adapt_single_evops_entry`) | `monolith_ge55` | `baseline` | yes | 101→7 | 0 | PASS (8) | 51.39 | $0.013510 | 154 | ok |
| `uritime/urtlog` (`_adapt_single_evops_entry`) | `monolith_ge55` | `triz_rich_context` | yes | 101→14 | 0 | PASS (8) | 57.39 | $0.017914 | 197 | ok |
| `maskservice/displaynet` (`poll`) | `mid_22_33` | `baseline` | yes | 30→9 | 0 | PASS (9) | 28.21 | $0.006438 | 73 | ok |
| `maskservice/displaynet` (`poll`) | `mid_22_33` | `triz_rich_context` | yes | 30→5 | 0 | PASS (9) | 33.56 | $0.008079 | 96 | ok |

## 4. Live UriBus Publication

- `proc://uribus/eval/record`: ok=`True` status=`succeeded` plan_event_id=`uribus-plan-ef67afed29bd4d91` log_event_id=`uribus-log-ef67afed29bd4d91`
