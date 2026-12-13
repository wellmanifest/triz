# 3-Task x 3-Arm Architectural Monolith Pilot (`ab-20261213-monolith3`)

- Model: `openrouter/deepseek/deepseek-v4.1-flash-1017` | Recorded: `2026-12-13T21:05:41.572148+00:00` | Authority: `ADVISORY`

## 1. Arm Summary (`baseline` vs `triz_v1_verbose` vs `triz_v2_lean`)

| Arm | Fixed | Avg LOC After | Avg CC After | Smuggled | Ruff Reg | Avg Prompt Chars | Avg Agent (s) | Total Cost |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `baseline` | 2/3 (66.7%) | 69.7 | 5.00 | 0 | 1 | 1445 | 264.51 | $0.134725 |
| `triz_v1_verbose` | 3/3 (100.0%) | 103.0 | 5.67 | 0 | 0 | 5237 | 252.23 | $0.176196 |
| `triz_v2_lean` | 2/3 (66.7%) | 151.7 | 7.33 | 0 | 0 | 3448 | 330.74 | $0.163514 |

## 2. Paired Deltas vs `baseline`

| Arm | ΔFixed | ΔSmuggled | ΔAvgCC | ΔPrompt | ΔDuration | ΔCost |
|---|---:|---:|---:|---:|---:|---:|
| `triz_v1_verbose` | +1 | +0 | +0.67 | +262.4% | -4.6% | +30.8% |
| `triz_v2_lean` | +0 | +0 | +2.33 | +138.6% | +25.0% | +21.4% |

## 3. Per-Run Breakdown

| Task | Arm | Fixed | LOC (pre→post/max) | CC (pre→post) | New Files | Smug | Ruff Δ | Pytest | Agent (s) | Cost USD | Notes |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|
| `sumd-extractor-split` | `baseline` | yes | 1653→127/494 | 26→7 | 6 | 0 | -1 | PASS (293) | 249.44 | $0.043147 | ok |
| `sumd-extractor-split` | `triz_v1_verbose` | yes | 1653→136/494 | 26→6 | 6 | 0 | -1 | PASS (293) | 280.37 | $0.070309 | ok |
| `sumd-extractor-split` | `triz_v2_lean` | yes | 1653→110/494 | 26→7 | 6 | 0 | -1 | PASS (293) | 313.28 | $0.051084 | ok |
| `diagit-projection-split` | `baseline` | yes | 1229→19/436 | 61→7 | 5 | 0 | +0 | PASS (10) | 183.84 | $0.036650 | ok |
| `diagit-projection-split` | `triz_v1_verbose` | yes | 1229→120/444 | 61→4 | 5 | 0 | +0 | PASS (10) | 187.10 | $0.040058 | ok |
| `diagit-projection-split` | `triz_v2_lean` | no | 1229→294/521 | 61→6 | 5 | 0 | +0 | PASS (10) | 360.31 | $0.040482 | timed_out |
| `fixos-cleanup-split` | `baseline` | no | 2417→63/519 | 75→1 | 9 | 0 | +3 | PASS (40) | 360.24 | $0.054928 | timed_out, ruff_regression:+3 |
| `fixos-cleanup-split` | `triz_v1_verbose` | yes | 2417→53/908 | 75→7 | 6 | 0 | +0 | PASS (40) | 289.23 | $0.065829 | ok |
| `fixos-cleanup-split` | `triz_v2_lean` | yes | 2417→51/840 | 75→9 | 7 | 0 | +0 | PASS (40) | 318.64 | $0.071948 | ok |

## 4. Live UriBus Publication

- `proc://uribus/eval/record`: ok=`True` status=`succeeded` plan_event_id=`uribus-plan-d28b6a41e8ea4df4` log_event_id=`uribus-log-d28b6a41e8ea4df4`
