#!/usr/bin/env python3
"""Controlled 3-arm paired A/B coding benchmark for wellmanifest/triz v0.5.0.

Compares three prompt arms on real high-cyclomatic-complexity tickets across
maskservice/c2004 and semcod/koru using detached temporary git worktrees:
  1. baseline             - raw task + CC limit + pytest verify command
  2. triz_principles_only - baseline + render_agent_brief() without AST table
  3. triz_with_hotspots   - baseline + render_agent_brief() + AST hotspots + invariants

All artifacts remain purely analytical (observation_only_no_execution_grant).
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import time
from typing import Any

from radon.complexity import cc_visit

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PACKAGE_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import triz_standard  # noqa: E402

PYENV_PY = "/home/tom/.pyenv/versions/3.12.0/bin/python3"
OPENCODE_BIN = "/home/tom/.local/bin/opencode"
OPENCODE_DB = Path.home() / ".local" / "share" / "opencode" / "opencode.db"
DEFAULT_MODEL = "openrouter/deepseek/deepseek-v4.1-flash-1017"
DEFAULT_OUT = PACKAGE_ROOT / "docs" / "analysis" / "ab-20261213-triz-autonomy"
DEFAULT_MAX_CC = 15
ARMS = ("baseline", "triz_principles_only", "triz_with_hotspots")


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    repository: str
    repo_path: Path
    ticket: str
    rel_file: str
    function: str
    max_cc: int
    test_files: tuple[str, ...]
    pythonpath: str
    description: str


TASKS: tuple[TaskSpec, ...] = (
    TaskSpec(
        task_id="c2004-stacknet-audit",
        repository="maskservice/c2004",
        repo_path=Path("/home/tom/github/maskservice/c2004"),
        ticket="C2004-STACKNET-AUDIT-CC",
        rel_file="scripts/check_stacknet_addressing.py",
        function="audit",
        max_cc=15,
        test_files=("tests/test_stacknet_addressing_audit.py",),
        pythonpath=".",
        description=(
            "Reduce cyclomatic complexity of `audit` in `scripts/check_stacknet_addressing.py` "
            "from CC=40 to at most 15 by extracting cohesive helper functions. "
            "Preserve exact CLI exit codes, JSON findings schema, and addressing audit semantics."
        ),
    ),
    TaskSpec(
        task_id="c2004-fleet-addresses",
        repository="maskservice/c2004",
        repo_path=Path("/home/tom/github/maskservice/c2004"),
        ticket="C2004-FLEET-ADDR-CC",
        rel_file="scripts/resolve-fleet-node-addresses.py",
        function="_role_addresses",
        max_cc=15,
        test_files=("tests/test_fleet_node_addresses.py",),
        pythonpath=".",
        description=(
            "Reduce cyclomatic complexity of `_role_addresses` in `scripts/resolve-fleet-node-addresses.py` "
            "from CC=35 to at most 15 by extracting cohesive helper functions. "
            "Preserve all fleet node addressing resolution, fallback rules, and CLI behavior."
        ),
    ),
    TaskSpec(
        task_id="koru-skip-conditions",
        repository="semcod/koru",
        repo_path=Path("/home/tom/github/semcod/koru"),
        ticket="PLF-25993",
        rel_file="src/koru/autonomy/cycle/cycle_skip_conditions.py",
        function="_check_autopilot_skip_conditions",
        max_cc=15,
        test_files=("tests/test_autonomous_cycle_skip_conditions.py",),
        pythonpath="src",
        description=(
            "Reduce cyclomatic complexity of `_check_autopilot_skip_conditions` in "
            "`src/koru/autonomy/cycle/cycle_skip_conditions.py` from CC=18 to at most 15 "
            "by extracting cohesive helper functions while preserving exact skip reason ordering and semantics."
        ),
    ),
)


def _scan_cc(file_path: Path) -> dict[str, Any]:
    src = file_path.read_text(encoding="utf-8")
    loc = len(src.splitlines())
    items = []
    for blk in cc_visit(src):
        items.append({
            "name": blk.name,
            "fullname": getattr(blk, "fullname", blk.name),
            "lineno": int(blk.lineno),
            "endline": int(getattr(blk, "endline", blk.lineno)),
            "complexity": int(blk.complexity),
        })
    items.sort(key=lambda x: (-x["complexity"], x["lineno"]))
    return {"loc": loc, "functions": items}


def _changed_new_line_numbers(worktree: Path, rel_file: str) -> set[int]:
    """Return 1-based line numbers in the post-edit file touched by git diff."""
    res = subprocess.run(
        ["git", "-C", str(worktree), "diff", "-U0", "HEAD", "--", rel_file],
        capture_output=True, text=True, check=False,
    )
    touched: set[int] = set()
    hunk_re = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
    for line in res.stdout.splitlines():
        m = hunk_re.match(line)
        if not m:
            continue
        start = int(m.group(1))
        count = int(m.group(2)) if m.group(2) is not None else 1
        if count <= 0:
            touched.add(start)
        else:
            for ln in range(start, start + count):
                touched.add(ln)
    return touched


def _verify_tests(worktree: Path, task: TaskSpec) -> dict[str, Any]:
    env = dict(os.environ)
    env["PYTHONPATH"] = task.pythonpath
    cmd = [PYENV_PY, "-m", "pytest", "-p", "no:wellmanifest_governance", *task.test_files, "-q"]
    t0 = time.monotonic()
    res = subprocess.run(cmd, cwd=worktree, env=env, capture_output=True, text=True, timeout=180, check=False)
    dur = round(time.monotonic() - t0, 3)
    out = (res.stdout + "\n" + res.stderr).strip()
    passed_count = 0
    m = re.search(r"(\d+)\s+passed", out)
    if m:
        passed_count = int(m.group(1))
    return {
        "returncode": res.returncode,
        "passed": res.returncode == 0,
        "passed_tests": passed_count,
        "duration_s": dur,
        "tail": out[-600:],
    }


def _usage_from_opencode(worktree: Path, since_ms: int, until_ms: int) -> dict[str, Any]:
    if not OPENCODE_DB.is_file():
        return {"available": False, "reason": "opencode.db not found"}
    query = (
        "SELECT id, cost, tokens_input, tokens_output, tokens_reasoning, "
        "tokens_cache_read, tokens_cache_write FROM session "
        "WHERE directory = ? AND time_created >= ? AND time_created <= ?"
    )
    with sqlite3.connect(f"file:{OPENCODE_DB}?mode=ro", uri=True, timeout=5.0) as conn:
        rows = conn.execute(query, (str(worktree), since_ms, until_ms)).fetchall()
    if not rows:
        return {
            "available": True, "sessions": 0, "cost_usd": 0.0,
            "tokens": {"input": 0, "output": 0, "reasoning": 0, "cache_read": 0, "cache_write": 0},
        }
    return {
        "available": True,
        "sessions": len(rows),
        "session_ids": [r[0] for r in rows],
        "cost_usd": round(sum(float(r[1] or 0.0) for r in rows), 6),
        "tokens": {
            "input": sum(int(r[2] or 0) for r in rows),
            "output": sum(int(r[3] or 0) for r in rows),
            "reasoning": sum(int(r[4] or 0) for r in rows),
            "cache_read": sum(int(r[5] or 0) for r in rows),
            "cache_write": sum(int(r[6] or 0) for r in rows),
        },
    }


def _git_churn(worktree: Path) -> dict[str, Any]:
    numstat = subprocess.run(
        ["git", "-C", str(worktree), "diff", "--numstat", "HEAD"],
        capture_output=True, text=True, check=False,
    ).stdout
    files: list[str] = []
    ins = 0
    dels = 0
    for line in numstat.splitlines():
        parts = line.split("\t")
        if len(parts) == 3:
            a, b, f = parts
            files.append(f)
            if a.isdigit():
                ins += int(a)
            if b.isdigit():
                dels += int(b)
    patch = subprocess.run(
        ["git", "-C", str(worktree), "diff", "HEAD"],
        capture_output=True, text=True, check=False,
    ).stdout
    return {
        "files": files,
        "files_count": len(files),
        "insertions": ins,
        "deletions": dels,
        "churn": ins + dels,
        "patch": patch,
    }


def _build_prompt(task: TaskSpec, arm: str, pre_scan: dict[str, Any]) -> str:
    verify_cmd = (
        f"PYTHONPATH={task.pythonpath} {PYENV_PY} -m pytest -p no:wellmanifest_governance "
        f"{' '.join(task.test_files)} -q"
    )
    cc_cmd = (
        f"{PYENV_PY} -c \"import pathlib; from radon.complexity import cc_visit; "
        f"bs=[b for b in cc_visit(pathlib.Path('{task.rel_file}').read_text()) if b.name=='{task.function}']; "
        f"print([(b.name, b.complexity) for b in bs]); assert bs and bs[0].complexity <= {task.max_cc}\""
    )
    base_prompt = (
        f"Work only inside the current worktree directory. Do not commit, push, or modify files outside it.\n\n"
        f"Ticket {task.ticket} ({task.repository}):\n"
        f"{task.description}\n\n"
        f"Target file: `{task.rel_file}`\n"
        f"Target function: `{task.function}` (must achieve cyclomatic complexity <= {task.max_cc}, "
        f"and avoid pushing complexity > {task.max_cc} into any new/modified helper function).\n"
        f"Verify before finishing:\n"
        f"  {cc_cmd}\n"
        f"  {verify_cmd}\n\n"
        f"Do not modify test files. Reply exactly DONE when verification passes."
    )
    if arm == "baseline":
        return base_prompt

    target_label = f"{task.rel_file}::{task.function}"
    if arm == "triz_principles_only":
        brief = triz_standard.render_agent_brief(
            "CODE_COMPLEXITY_OVER_LIMIT",
            target=target_label,
        )
        return base_prompt + "\n\n" + brief

    if arm == "triz_with_hotspots":
        funcs = pre_scan["functions"]
        top_strs = [
            f"`{f['name']}` L{f['lineno']}-L{f['endline']}: CC={f['complexity']}"
            for f in funcs[:8]
        ]
        hotspots = [
            f"`{task.rel_file}` (LOC={pre_scan['loc']}, over_limit={sum(1 for f in funcs if f['complexity'] > task.max_cc)}): "
            + ", ".join(top_strs)
        ]
        invariants = [
            f"Keep `{task.function}` and EVERY newly added or modified helper at CC <= {task.max_cc} (no complexity smuggling).",
            "Do NOT refactor untouched pre-existing functions or alter test files.",
            f"Verify exact suite preservation with: `{verify_cmd}`.",
        ]
        brief = triz_standard.render_agent_brief(
            "CODE_COMPLEXITY_OVER_LIMIT",
            target=target_label,
            hotspots=hotspots,
            invariants=invariants,
        )
        return base_prompt + "\n\n" + brief

    raise ValueError(f"Unknown arm: {arm}")


def _evaluate_run(task: TaskSpec, arm: str, worktree: Path, pre_scan: dict[str, Any], duration_s: float, agent_rc: int, timed_out: bool, usage: dict[str, Any]) -> dict[str, Any]:
    target_path = worktree / task.rel_file
    post_scan = _scan_cc(target_path)
    touched_lines = _changed_new_line_numbers(worktree, task.rel_file)
    pre_by_name = {f["name"]: f for f in pre_scan["functions"]}
    post_by_name = {f["name"]: f for f in post_scan["functions"]}

    target_pre = pre_by_name[task.function]["complexity"]
    target_post = post_by_name[task.function]["complexity"] if task.function in post_by_name else 999
    file_max_post = max((f["complexity"] for f in post_scan["functions"]), default=0)

    smuggled: list[dict[str, Any]] = []
    for f in post_scan["functions"]:
        if f["name"] == task.function or f["complexity"] <= task.max_cc:
            continue
        is_new = f["name"] not in pre_by_name
        pre_cc = pre_by_name[f["name"]]["complexity"] if not is_new else 0
        was_touched = any(f["lineno"] <= ln <= f["endline"] for ln in touched_lines)
        if is_new or f["complexity"] > pre_cc or was_touched:
            smuggled.append({"name": f["name"], "cc": f["complexity"], "is_new": is_new})

    pytest_res = _verify_tests(worktree, task)
    churn = _git_churn(worktree)
    touched_tests = [f for f in churn["files"] if f.startswith("tests/")]

    fixed = (
        not timed_out
        and target_post <= task.max_cc
        and pytest_res["passed"]
        and not smuggled
        and not touched_tests
    )
    return {
        "task_id": task.task_id,
        "repository": task.repository,
        "ticket": task.ticket,
        "rel_file": task.rel_file,
        "function": task.function,
        "arm": arm,
        "agent_rc": agent_rc,
        "timed_out": timed_out,
        "duration_s": duration_s,
        "target_cc_before": target_pre,
        "target_cc_after": target_post,
        "file_max_cc_after": file_max_post,
        "smuggled_helpers": smuggled,
        "smuggled_count": len(smuggled),
        "pytest": pytest_res,
        "touched_tests": touched_tests,
        "files_changed": churn["files"],
        "insertions": churn["insertions"],
        "deletions": churn["deletions"],
        "churn": churn["churn"],
        "fixed": fixed,
        "usage": usage,
        "patch": churn["patch"],
    }


def _run_one(task: TaskSpec, arm: str, model: str, timeout_s: float, out_dir: Path, resume: bool) -> dict[str, Any]:
    runs_dir = out_dir / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    run_json = runs_dir / f"{task.task_id}--{arm}.json"
    patch_file = runs_dir / f"{task.task_id}--{arm}.patch"
    if resume and run_json.is_file():
        return json.loads(run_json.read_text(encoding="utf-8"))

    wt = task.repo_path / ".worktrees" / f"triz-ab-{task.task_id}-{arm}"
    if wt.exists():
        subprocess.run(["git", "-C", str(task.repo_path), "worktree", "remove", "--force", str(wt)], check=False)

    add_res = subprocess.run(
        ["git", "-C", str(task.repo_path), "worktree", "add", "--detach", str(wt), "HEAD"],
        capture_output=True, text=True, check=False,
    )
    if add_res.returncode != 0:
        raise RuntimeError(f"git worktree add failed for {wt}: {add_res.stderr.strip()}")

    try:
        pre_scan = _scan_cc(wt / task.rel_file)
        baseline_pytest = _verify_tests(wt, task)
        if not baseline_pytest["passed"]:
            raise RuntimeError(f"Pre-edit pytest failed for {task.task_id}: {baseline_pytest['tail']}")

        prompt = _build_prompt(task, arm, pre_scan)
        prompt_file = runs_dir / f"{task.task_id}--{arm}.prompt.txt"
        prompt_file.write_text(prompt, encoding="utf-8")

        since_ms = int(datetime.now(timezone.utc).timestamp() * 1000) - 1000
        t0 = time.monotonic()
        timed_out = False
        agent_rc = 0
        try:
            proc = subprocess.run(
                [OPENCODE_BIN, "run", "--dangerously-skip-permissions", "-m", model, "--dir", str(wt), prompt],
                cwd=wt, capture_output=True, text=True, timeout=timeout_s, check=False,
            )
            agent_rc = proc.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
            agent_rc = 124
        dur = round(time.monotonic() - t0, 3)
        until_ms = int(datetime.now(timezone.utc).timestamp() * 1000) + 1000
        usage = _usage_from_opencode(wt, since_ms, until_ms)

        record = _evaluate_run(task, arm, wt, pre_scan, dur, agent_rc, timed_out, usage)
        patch_text = record.pop("patch", "")
        patch_file.write_text(patch_text, encoding="utf-8")
        record["patch_path"] = str(patch_file.relative_to(PACKAGE_ROOT))
        record["prompt_chars"] = len(prompt)
        run_json.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
        return record
    finally:
        subprocess.run(["git", "-C", str(task.repo_path), "worktree", "remove", "--force", str(wt)], check=False)


def _summarize(records: list[dict[str, Any]], model: str) -> dict[str, Any]:
    arms_summary: dict[str, Any] = {}
    for arm in ARMS:
        grp = [r for r in records if r["arm"] == arm]
        n = len(grp)
        fixed_n = sum(1 for r in grp if r["fixed"])
        smuggled_n = sum(r["smuggled_count"] for r in grp)
        avg_cc = round(sum(r["target_cc_after"] for r in grp) / n, 2) if n else 0.0
        avg_dur = round(sum(r["duration_s"] for r in grp) / n, 2) if n else 0.0
        tot_cost = round(sum((r.get("usage") or {}).get("cost_usd", 0.0) for r in grp), 6)
        avg_cost = round(tot_cost / n, 6) if n else 0.0
        avg_churn = round(sum(r["churn"] for r in grp) / n, 1) if n else 0.0
        avg_prompt = round(sum(r.get("prompt_chars", 0) for r in grp) / n, 1) if n else 0.0
        arms_summary[arm] = {
            "runs": n,
            "fixed": fixed_n,
            "fix_rate_pct": round(100.0 * fixed_n / n, 1) if n else 0.0,
            "smuggled_total": smuggled_n,
            "avg_target_cc_after": avg_cc,
            "avg_duration_s": avg_dur,
            "avg_cost_usd": avg_cost,
            "total_cost_usd": tot_cost,
            "avg_churn": avg_churn,
            "avg_prompt_chars": avg_prompt,
        }

    base = arms_summary["baseline"]
    deltas: dict[str, Any] = {}
    for arm in ("triz_principles_only", "triz_with_hotspots"):
        cur = arms_summary[arm]
        deltas[arm] = {
            "delta_fixed": cur["fixed"] - base["fixed"],
            "delta_smuggled": cur["smuggled_total"] - base["smuggled_total"],
            "delta_avg_cc": round(cur["avg_target_cc_after"] - base["avg_target_cc_after"], 2),
            "delta_duration_pct": round(100.0 * (cur["avg_duration_s"] - base["avg_duration_s"]) / base["avg_duration_s"], 1) if base["avg_duration_s"] else 0.0,
            "delta_cost_pct": round(100.0 * (cur["avg_cost_usd"] - base["avg_cost_usd"]) / base["avg_cost_usd"], 1) if base["avg_cost_usd"] else 0.0,
            "delta_churn_pct": round(100.0 * (cur["avg_churn"] - base["avg_churn"]) / base["avg_churn"], 1) if base["avg_churn"] else 0.0,
        }

    return {
        "schema": "wellmanifest.triz/ab-benchmark/v1",
        "authority": "ADVISORY",
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "model": model,
        "tasks": [t.task_id for t in TASKS],
        "arms": arms_summary,
        "deltas_vs_baseline": deltas,
        "records": records,
    }


def _render_report(summary: dict[str, Any]) -> str:
    lines = [
        "# TRIZ Autonomy 3-Arm A/B Benchmark (`ab-20261213-triz-autonomy`)",
        "",
        f"- Model: `{summary['model']}` | Recorded: `{summary['recorded_at']}` | Authority: `{summary['authority']}`",
        "",
        "## 1. Arm Summary",
        "",
        "| Arm | Fixed | Avg Target CC | Smuggled Helpers (>15) | Avg Agent (s) | Avg Cost (USD) | Total Cost | Avg Churn | Avg Prompt Chars |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for arm, s in summary["arms"].items():
        lines.append(
            f"| `{arm}` | {s['fixed']}/{s['runs']} ({s['fix_rate_pct']}%) | {s['avg_target_cc_after']:.2f} | "
            f"{s['smuggled_total']} | {s['avg_duration_s']:.2f} | ${s['avg_cost_usd']:.6f} | "
            f"${s['total_cost_usd']:.6f} | {s['avg_churn']:.1f} | {s['avg_prompt_chars']:.0f} |"
        )

    lines.extend([
        "",
        "## 2. Paired Deltas vs `baseline`",
        "",
        "| Arm | ΔFixed | ΔSmuggled | ΔAvgCC | ΔDuration | ΔCost | ΔChurn |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for arm, d in summary["deltas_vs_baseline"].items():
        lines.append(
            f"| `{arm}` | {d['delta_fixed']:+d} | {d['delta_smuggled']:+d} | {d['delta_avg_cc']:+.2f} | "
            f"{d['delta_duration_pct']:+.1f}% | {d['delta_cost_pct']:+.1f}% | {d['delta_churn_pct']:+.1f}% |"
        )

    lines.extend([
        "",
        "## 3. Per-Run Breakdown",
        "",
        "| Task | Arm | Fixed | CC (before→after) | Smuggled | Pytest | Agent (s) | Cost USD | Churn |",
        "|---|---|---|---|---:|---|---:|---:|---:|",
    ])
    for r in summary["records"]:
        u = r.get("usage") or {}
        py = r["pytest"]
        py_s = f"{'PASS' if py['passed'] else 'FAIL'} ({py['passed_tests']})"
        lines.append(
            f"| `{r['task_id']}` | `{r['arm']}` | {'yes' if r['fixed'] else 'no'} | "
            f"{r['target_cc_before']}→{r['target_cc_after']} | {r['smuggled_count']} | {py_s} | "
            f"{r['duration_s']:.2f} | ${u.get('cost_usd', 0.0):.6f} | {r['churn']} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run controlled 3-arm TRIZ autonomy A/B benchmark")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--timeout", type=float, default=240.0)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args(argv)

    args.out.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    for task in TASKS:
        for arm in ARMS:
            print(f"=== Running {task.task_id} :: {arm} ===", flush=True)
            rec = _run_one(task, arm, args.model, args.timeout, args.out, args.resume)
            u = rec.get("usage") or {}
            print(
                f"  -> fixed={rec['fixed']} cc={rec['target_cc_before']}->{rec['target_cc_after']} "
                f"smuggled={rec['smuggled_count']} pytest_passed={rec['pytest']['passed']}({rec['pytest']['passed_tests']}) "
                f"dur={rec['duration_s']}s cost=${u.get('cost_usd', 0.0):.6f} churn={rec['churn']}",
                flush=True,
            )
            records.append(rec)

    summary = _summarize(records, args.model)
    (args.out / "results.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    (args.out / "REPORT.md").write_text(_render_report(summary), encoding="utf-8")
    print(f"\nWrote {args.out / 'REPORT.md'}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
