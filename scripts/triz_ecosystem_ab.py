#!/usr/bin/env python3
"""Cross-ecosystem 2-arm paired A/B benchmark for wellmanifest/triz v0.6.0.

Tests `baseline` vs `triz_rich_context` (Most TRIZ + AST hotspots + cross-repo
callers/callees + test map + git log -n 5 + live UriBus telemetry + ecosystem markers)
across 5 repositories spanning semcod/*, autogrammar/*, and uritime/*.

All artifacts remain purely analytical (`ADVISORY`). Temporary detached
worktrees follow wellmanifest/worktrees v5 (`<repo>/.worktrees/triz-eco-*`)
and are always removed cleanly in `finally:`.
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

import triz_context  # noqa: E402
import triz_standard  # noqa: E402

PYENV_PY = "/home/tom/.pyenv/versions/3.12.0/bin/python3"
OPENCODE_BIN = "/home/tom/.local/bin/opencode"
OPENCODE_DB = Path.home() / ".local" / "share" / "opencode" / "opencode.db"
DEFAULT_MODEL = "openrouter/deepseek/deepseek-v4.1-flash-1017"
DEFAULT_OUT = PACKAGE_ROOT / "docs" / "analysis" / "ab-20261213-ecosystem"
ARMS = ("baseline", "triz_rich_context")


@dataclass(frozen=True)
class EcoTask:
    task_id: str
    org: str
    repository: str
    repo_path: Path
    ticket: str
    rel_file: str
    function: str
    max_cc: int
    pytest_bin: str
    pytest_extra: tuple[str, ...]
    test_files: tuple[str, ...]
    pythonpath: str
    description: str


TASKS: tuple[EcoTask, ...] = (
    EcoTask(
        task_id="semcod-bottlenecks",
        org="semcod",
        repository="semcod/bottlenecks",
        repo_path=Path("/home/tom/github/semcod/bottlenecks"),
        ticket="ECO-BOTTLENECKS-CC",
        rel_file="src/bottlenecks/system.py",
        function="analyze_metrics",
        max_cc=15,
        pytest_bin="/home/tom/github/semcod/bottlenecks/.venv/bin/python",
        pytest_extra=(),
        test_files=("tests/test_architecture.py", "tests/test_bottlenecks.py"),
        pythonpath="src",
        description=(
            "Reduce cyclomatic complexity of `analyze_metrics` in `src/bottlenecks/system.py` "
            "from CC=26 to at most 15 by extracting cohesive helper functions. "
            "Preserve exact Report fields, bottleneck types, severity thresholds, and CLI/architecture tests."
        ),
    ),
    EcoTask(
        task_id="semcod-archpat",
        org="semcod",
        repository="semcod/archpat",
        repo_path=Path("/home/tom/github/semcod/archpat"),
        ticket="ECO-ARCHPAT-CC",
        rel_file="src/archpat/temporal_adapter.py",
        function="build_uritime_plan",
        max_cc=15,
        pytest_bin=PYENV_PY,
        pytest_extra=(),
        test_files=("tests/test_etap3_adapters.py",),
        pythonpath="src",
        description=(
            "Reduce cyclomatic complexity of `build_uritime_plan` in `src/archpat/temporal_adapter.py` "
            "from CC=33 to at most 15 by extracting cohesive helpers while preserving exact returned plan schema and adapter tests."
        ),
    ),
    EcoTask(
        task_id="autogrammar-doql",
        org="autogrammar",
        repository="autogrammar/doql",
        repo_path=Path("/home/tom/github/autogrammar/doql"),
        ticket="ECO-DOQL-CC",
        rel_file="doql/digital_twin.py",
        function="project_self_view",
        max_cc=15,
        pytest_bin=PYENV_PY,
        pytest_extra=(),
        test_files=("tests/test_digital_twin.py",),
        pythonpath="src:.",
        description=(
            "Reduce cyclomatic complexity of `project_self_view` in `doql/digital_twin.py` "
            "from CC=25 to at most 15 by extracting cohesive helper functions without changing digital twin projection outputs."
        ),
    ),
    EcoTask(
        task_id="autogrammar-testql",
        org="autogrammar",
        repository="autogrammar/testql",
        repo_path=Path("/home/tom/github/autogrammar/testql"),
        ticket="ECO-TESTQL-CC",
        rel_file="testql/interpreter/_testtoon_parser.py",
        function="_expand_flow",
        max_cc=15,
        pytest_bin=PYENV_PY,
        pytest_extra=("--no-cov",),
        test_files=("tests/test_include_testtoon.py", "tests/test_testtoon_adapter.py"),
        pythonpath=".",
        description=(
            "Reduce cyclomatic complexity of `_expand_flow` in `testql/interpreter/_testtoon_parser.py` "
            "from CC=28 to at most 15 by extracting cohesive helpers while preserving exact testtoon flow expansion semantics."
        ),
    ),
    EcoTask(
        task_id="uritime-urtlog",
        org="uritime",
        repository="uritime/urtlog",
        repo_path=Path("/home/tom/github/uritime/urtlog"),
        ticket="ECO-URTLOG-CC",
        rel_file="src/urtlog/tellmesh_decisions.py",
        function="grants_from_approved_decisions",
        max_cc=15,
        pytest_bin="/home/tom/github/uritime/urtlog/.venv/bin/python",
        pytest_extra=(),
        test_files=("tests/test_tellmesh_decisions.py", "tests/test_tellmesh_resources.py"),
        pythonpath="src",
        description=(
            "Reduce cyclomatic complexity of `grants_from_approved_decisions` in `src/urtlog/tellmesh_decisions.py` "
            "from CC=56 to at most 15 by extracting cohesive helper functions without altering TellMesh grant validation or decision contracts."
        ),
    ),
)


def _scan_cc(file_path: Path) -> dict[str, Any]:
    src = file_path.read_text(encoding="utf-8")
    loc = len(src.splitlines())
    items = [
        {
            "name": b.name,
            "lineno": int(b.lineno),
            "endline": int(getattr(b, "endline", b.lineno)),
            "complexity": int(b.complexity),
        }
        for b in cc_visit(src)
    ]
    items.sort(key=lambda x: (-x["complexity"], x["lineno"]))
    return {"loc": loc, "functions": items}


def _changed_new_line_numbers(worktree: Path, rel_file: str) -> set[int]:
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


def _verify_tests(worktree: Path, task: EcoTask) -> dict[str, Any]:
    env = dict(os.environ)
    env["PYTHONPATH"] = task.pythonpath
    cmd = [task.pytest_bin, "-m", "pytest", *task.pytest_extra, "-p", "no:wellmanifest_governance", *task.test_files, "-q"]
    t0 = time.monotonic()
    res = subprocess.run(cmd, cwd=worktree, env=env, capture_output=True, text=True, timeout=180, check=False)
    dur = round(time.monotonic() - t0, 3)
    out = (res.stdout + "\n" + res.stderr).strip()
    m = re.search(r"(\d+)\s+passed", out)
    return {
        "returncode": res.returncode,
        "passed": res.returncode == 0,
        "passed_tests": int(m.group(1)) if m else 0,
        "duration_s": dur,
        "tail": out[-600:],
    }


def _usage_from_opencode(worktree: Path, since_ms: int, until_ms: int) -> dict[str, Any]:
    if not OPENCODE_DB.is_file():
        return {"available": False}
    q = (
        "SELECT id, cost, tokens_input, tokens_output, tokens_reasoning, "
        "tokens_cache_read, tokens_cache_write FROM session "
        "WHERE directory = ? AND time_created >= ? AND time_created <= ?"
    )
    with sqlite3.connect(f"file:{OPENCODE_DB}?mode=ro", uri=True, timeout=5.0) as conn:
        rows = conn.execute(q, (str(worktree), since_ms, until_ms)).fetchall()
    if not rows:
        return {"available": True, "sessions": 0, "cost_usd": 0.0, "tokens": {"input": 0, "output": 0, "reasoning": 0, "cache_read": 0}}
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
        },
    }


def _git_churn(worktree: Path) -> dict[str, Any]:
    numstat = subprocess.run(
        ["git", "-C", str(worktree), "diff", "--numstat", "HEAD"],
        capture_output=True, text=True, check=False,
    ).stdout
    files: list[str] = []
    ins = dels = 0
    for line in numstat.splitlines():
        parts = line.split("\t")
        if len(parts) == 3:
            a, b, f = parts
            files.append(f)
            if a.isdigit():
                ins += int(a)
            if b.isdigit():
                dels += int(b)
    patch = subprocess.run(["git", "-C", str(worktree), "diff", "HEAD"], capture_output=True, text=True, check=False).stdout
    return {"files": files, "insertions": ins, "deletions": dels, "churn": ins + dels, "patch": patch}


def _build_prompt(task: EcoTask, arm: str, worktree: Path, pre_scan: dict[str, Any]) -> str:
    extra = (" ".join(task.pytest_extra) + " ") if task.pytest_extra else ""
    verify_cmd = (
        f"PYTHONPATH={task.pythonpath} {task.pytest_bin} -m pytest {extra}"
        f"-p no:wellmanifest_governance {' '.join(task.test_files)} -q"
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

    ctx = triz_context.collect_code_context(
        worktree,
        task.rel_file,
        task.function,
        repository=task.repository,
        include_uribus=True,
    )
    hotspots = [
        f"`{task.rel_file}` (LOC={pre_scan['loc']}, over_limit={sum(1 for f in pre_scan['functions'] if f['complexity'] > task.max_cc)}): "
        + ", ".join(f"`{f['name']}` L{f['lineno']}-L{f['endline']}: CC={f['complexity']}" for f in pre_scan["functions"][:8])
    ]
    invariants = [
        f"Keep `{task.function}` and EVERY newly added or modified helper at CC <= {task.max_cc} (no complexity smuggling).",
        "Do NOT refactor untouched pre-existing functions or alter test files.",
        f"Verify exact suite preservation with: `{verify_cmd}`.",
    ]
    rich_brief = triz_context.render_rich_agent_brief(
        "CODE_COMPLEXITY_OVER_LIMIT",
        ctx,
        hotspots=hotspots,
        invariants=invariants,
        force_triz=True,
    )
    return base_prompt + "\n\n" + rich_brief


def _evaluate_run(
    task: EcoTask,
    arm: str,
    worktree: Path,
    pre_scan: dict[str, Any],
    duration_s: float,
    agent_rc: int,
    timed_out: bool,
    usage: dict[str, Any],
) -> dict[str, Any]:
    post_scan = _scan_cc(worktree / task.rel_file)
    touched_lines = _changed_new_line_numbers(worktree, task.rel_file)
    pre_by_name = {f["name"]: f for f in pre_scan["functions"]}
    post_by_name = {f["name"]: f for f in post_scan["functions"]}

    target_pre = pre_by_name[task.function]["complexity"]
    target_post = post_by_name[task.function]["complexity"] if task.function in post_by_name else 999
    file_max_post = max((f["complexity"] for f in post_scan["functions"]), default=0)

    smuggled = []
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
    fixed = not timed_out and target_post <= task.max_cc and pytest_res["passed"] and not smuggled and not touched_tests

    return {
        "task_id": task.task_id,
        "org": task.org,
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


def _run_one(task: EcoTask, arm: str, model: str, timeout_s: float, out_dir: Path, resume: bool) -> dict[str, Any]:
    runs_dir = out_dir / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    run_json = runs_dir / f"{task.task_id}--{arm}.json"
    patch_file = runs_dir / f"{task.task_id}--{arm}.patch"
    if resume and run_json.is_file():
        return json.loads(run_json.read_text(encoding="utf-8"))

    wt = task.repo_path / ".worktrees" / f"triz-eco-{task.task_id}-{arm}"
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

        prompt = _build_prompt(task, arm, wt, pre_scan)
        (runs_dir / f"{task.task_id}--{arm}.prompt.txt").write_text(prompt, encoding="utf-8")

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
        patch_file.write_text(record.pop("patch", ""), encoding="utf-8")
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
        tot_in = sum((r.get("usage") or {}).get("tokens", {}).get("input", 0) for r in grp)
        tot_reason = sum((r.get("usage") or {}).get("tokens", {}).get("reasoning", 0) for r in grp)
        arms_summary[arm] = {
            "runs": n,
            "fixed": fixed_n,
            "fix_rate_pct": round(100.0 * fixed_n / n, 1) if n else 0.0,
            "smuggled_total": smuggled_n,
            "avg_target_cc_after": avg_cc,
            "avg_duration_s": avg_dur,
            "avg_cost_usd": avg_cost,
            "total_cost_usd": tot_cost,
            "total_input_tokens": tot_in,
            "total_reasoning_tokens": tot_reason,
            "avg_churn": avg_churn,
        }

    b = arms_summary["baseline"]
    t = arms_summary["triz_rich_context"]
    deltas = {
        "delta_fixed": t["fixed"] - b["fixed"],
        "delta_smuggled": t["smuggled_total"] - b["smuggled_total"],
        "delta_avg_cc": round(t["avg_target_cc_after"] - b["avg_target_cc_after"], 2),
        "delta_duration_pct": round(100.0 * (t["avg_duration_s"] - b["avg_duration_s"]) / b["avg_duration_s"], 1) if b["avg_duration_s"] else 0.0,
        "delta_cost_pct": round(100.0 * (t["avg_cost_usd"] - b["avg_cost_usd"]) / b["avg_cost_usd"], 1) if b["avg_cost_usd"] else 0.0,
        "delta_churn_pct": round(100.0 * (t["avg_churn"] - b["avg_churn"]) / b["avg_churn"], 1) if b["avg_churn"] else 0.0,
    }
    return {
        "schema": "wellmanifest.triz/ecosystem-ab/v1",
        "authority": "ADVISORY",
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "model": model,
        "tasks": [t_spec.task_id for t_spec in TASKS],
        "arms": arms_summary,
        "delta_triz_vs_baseline": deltas,
        "records": records,
    }


def _render_report(summary: dict[str, Any]) -> str:
    d = summary["delta_triz_vs_baseline"]
    lines = [
        "# Cross-Ecosystem Paired A/B Benchmark (`ab-20261213-ecosystem`)",
        "",
        f"- Model: `{summary['model']}` | Recorded: `{summary['recorded_at']}` | Authority: `{summary['authority']}`",
        "",
        "## 1. Arm Summary (5 repos across `semcod/*`, `autogrammar/*`, `uritime/*`)",
        "",
        "| Arm | Fixed | Avg Target CC | Smuggled | Avg Agent (s) | Input Tokens | Reasoning Tokens | Avg Cost USD | Total Cost | Avg Churn |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for arm, s in summary["arms"].items():
        lines.append(
            f"| `{arm}` | {s['fixed']}/{s['runs']} ({s['fix_rate_pct']}%) | {s['avg_target_cc_after']:.2f} | "
            f"{s['smuggled_total']} | {s['avg_duration_s']:.2f} | {s['total_input_tokens']} | "
            f"{s['total_reasoning_tokens']} | ${s['avg_cost_usd']:.6f} | ${s['total_cost_usd']:.6f} | {s['avg_churn']:.1f} |"
        )
    lines.extend([
        "",
        f"**Paired Delta (`triz_rich_context` vs `baseline`):** "
        f"ΔFixed={d['delta_fixed']:+d}, ΔSmuggled={d['delta_smuggled']:+d}, ΔAvgCC={d['delta_avg_cc']:+.2f}, "
        f"ΔDuration={d['delta_duration_pct']:+.1f}%, ΔCost={d['delta_cost_pct']:+.1f}%, ΔChurn={d['delta_churn_pct']:+.1f}%",
        "",
        "## 2. Per-Run Breakdown",
        "",
        "| Repo / Task | Arm | Fixed | CC (before→after) | Smuggled | Pytest | Agent (s) | Cost USD | Churn |",
        "|---|---|---|---|---:|---|---:|---:|---:|",
    ])
    for r in summary["records"]:
        u = r.get("usage") or {}
        py = r["pytest"]
        py_s = f"{'PASS' if py['passed'] else 'FAIL'} ({py['passed_tests']})"
        lines.append(
            f"| `{r['repository']}` (`{r['function']}`) | `{r['arm']}` | {'yes' if r['fixed'] else 'no'} | "
            f"{r['target_cc_before']}→{r['target_cc_after']} | {r['smuggled_count']} | {py_s} | "
            f"{r['duration_s']:.2f} | ${u.get('cost_usd', 0.0):.6f} | {r['churn']} |"
        )
    if summary.get("uribus_publish"):
        pub = summary["uribus_publish"].get("uribus") or {}
        lines.extend([
            "",
            "## 3. Live UriBus Publication",
            "",
            f"- `proc://uribus/eval/record`: ok=`{pub.get('ok')}` status=`{pub.get('status')}` "
            f"plan_event_id=`{pub.get('plan_event_id')}` log_event_id=`{pub.get('log_event_id')}`",
        ])
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run cross-ecosystem 2-arm TRIZ A/B benchmark")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--timeout", type=float, default=240.0)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--publish-uribus", action="store_true")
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
    if args.publish_uribus:
        b = summary["arms"]["baseline"]
        t = summary["arms"]["triz_rich_context"]
        d = summary["delta_triz_vs_baseline"]
        pub = triz_standard.publish_uribus_eval(
            "CODE_COMPLEXITY_OVER_LIMIT",
            target_urn="urn:triz:benchmark:ecosystem-ab-20261213",
            repository="wellmanifest/triz",
            outcome="succeeded",
            detail=(
                f"5-repo ecosystem A/B: baseline={b['fixed']}/{b['runs']} avgCC={b['avg_target_cc_after']} "
                f"${b['total_cost_usd']:.4f}; triz_rich={t['fixed']}/{t['runs']} avgCC={t['avg_target_cc_after']} "
                f"${t['total_cost_usd']:.4f} (dCC={d['delta_avg_cc']:+.2f}, dCost={d['delta_cost_pct']:+.1f}%)"
            ),
            duration_ms=sum(r["duration_s"] for r in records) * 1000.0,
            progress_delta=int(t["fixed"]),
            state_clean=True,
            plan_only=False,
        )
        summary["uribus_publish"] = pub

    (args.out / "results.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    (args.out / "REPORT.md").write_text(_render_report(summary), encoding="utf-8")
    print(f"\nWrote {args.out / 'REPORT.md'}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
