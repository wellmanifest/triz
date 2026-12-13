# TRIZ Autonomy 3-Arm A/B Benchmark (`ab-20261213-triz-autonomy`)

- Model: `openrouter/deepseek/deepseek-v4.1-flash-1017` | Recorded: `2026-12-13T19:46:37.140323+00:00` | Authority: `ADVISORY`

## 1. Arm Summary

| Arm | Fixed | Avg Target CC | Smuggled Helpers (>15) | Avg Agent (s) | Avg Cost (USD) | Total Cost | Avg Churn | Avg Prompt Chars |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `baseline` | 3/3 (100.0%) | 9.00 | 0 | 31.74 | $0.009631 | $0.028892 | 150.0 | 1153 |
| `triz_principles_only` | 3/3 (100.0%) | 8.00 | 0 | 41.39 | $0.011222 | $0.033666 | 129.0 | 2626 |
| `triz_with_hotspots` | 3/3 (100.0%) | 7.33 | 0 | 46.18 | $0.008923 | $0.026768 | 141.7 | 3436 |

## 2. Paired Deltas vs `baseline`

| Arm | ΔFixed | ΔSmuggled | ΔAvgCC | ΔDuration | ΔCost | ΔChurn |
|---|---:|---:|---:|---:|---:|---:|
| `triz_principles_only` | +0 | +0 | -1.00 | +30.4% | +16.5% | -14.0% |
| `triz_with_hotspots` | +0 | +0 | -1.67 | +45.5% | -7.4% | -5.5% |

## 3. Per-Run Breakdown

| Task | Arm | Fixed | CC (before→after) | Smuggled | Pytest | Agent (s) | Cost USD | Churn |
|---|---|---|---|---:|---|---:|---:|---:|
| `c2004-stacknet-audit` | `baseline` | yes | 40→9 | 0 | PASS (42) | 30.69 | $0.010667 | 140 |
| `c2004-stacknet-audit` | `triz_principles_only` | yes | 40→5 | 0 | PASS (42) | 26.25 | $0.009838 | 167 |
| `c2004-stacknet-audit` | `triz_with_hotspots` | yes | 40→7 | 0 | PASS (42) | 29.41 | $0.010554 | 146 |
| `c2004-fleet-addresses` | `baseline` | yes | 35→6 | 0 | PASS (26) | 27.36 | $0.007745 | 110 |
| `c2004-fleet-addresses` | `triz_principles_only` | yes | 35→8 | 0 | PASS (26) | 24.56 | $0.007189 | 91 |
| `c2004-fleet-addresses` | `triz_with_hotspots` | yes | 35→2 | 0 | PASS (26) | 34.23 | $0.007937 | 94 |
| `koru-skip-conditions` | `baseline` | yes | 18→12 | 0 | PASS (3) | 37.16 | $0.010480 | 200 |
| `koru-skip-conditions` | `triz_principles_only` | yes | 18→11 | 0 | PASS (3) | 73.36 | $0.016639 | 129 |
| `koru-skip-conditions` | `triz_with_hotspots` | yes | 18→13 | 0 | PASS (3) | 74.89 | $0.008277 | 185 |
