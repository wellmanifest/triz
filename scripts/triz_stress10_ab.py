#!/usr/bin/env python3
"""10-task cross-ecosystem stress benchmark (v0.7.0) for wellmanifest/triz.

Tests 10 distinct repositories across semcod/*, autogrammar/*, uritime/*, and
maskservice/* spanning CC=22..101 (`baseline` vs `triz_rich_context`, 20 runs).
Parallelizes across distinct repositories (`--workers 2`) while running arms
sequentially inside each task so no two workers ever touch the same git repo.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import threading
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
DEFAULT_OUT = PACKAGE_ROOT / "docs" / "analysis" / "ab-20261213-stress10"
ARMS = ("baseline", "triz_rich_context")
_PRINT_LOCK = threading.Lock()


@dataclass(frozen=True)
class StressTask:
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


TASKS: tuple[StressTask, ...] = (
    StressTask(
        task_id="semcod-fixos-nl-router",
        org="semcod",
        repository="semcod/fixos",
        repo_path=Path("/home/tom/github/semcod/fixos"),
        ticket="S10-FIXOS-NL",
        rel_file="fixos/nl_router.py",
        function="route_nl_to_uri",
        max_cc=15,
        pytest_bin="/home/tom/github/semcod/fixos/.venv/bin/python",
        pytest_extra=(),
        test_files=("tests/unit/test_nl_router.py",),
        pythonpath=".",
        description=(
            "Reduce cyclomatic complexity of `route_nl_to_uri` in `fixos/nl_router.py` "
            "from CC=55 to at most 15 using cohesive helper functions/tables without changing routing decisions or CLI tests."
        ),
    ),
    StressTask(
        task_id="semcod-search-mcp",
        org="semcod",
        repository="semcod/search",
        repo_path=Path("/home/tom/github/semcod/search"),
        ticket="S10-SEARCH-MCP",
        rel_file="src/subactor_search/mcp_server.py",
        function="_call_tool",
        max_cc=15,
        pytest_bin="/home/tom/github/semcod/search/.venv/bin/python",
        pytest_extra=(),
        test_files=("tests/test_mcp.py",),
        pythonpath="src",
        description=(
            "Reduce cyclomatic complexity of `_call_tool` in `src/subactor_search/mcp_server.py` "
            "from CC=100 to at most 15 by splitting tool handlers into a dispatch table and cohesive helpers while preserving MCP outputs."
        ),
    ),
    StressTask(
        task_id="semcod-diagit-window",
        org="semcod",
        repository="semcod/diagit",
        repo_path=Path("/home/tom/github/semcod/diagit"),
        ticket="S10-DIAGIT-WIN",
        rel_file="src/diagit/infrastructure/projection.py",
        function="window_comparison",
        max_cc=15,
        pytest_bin="/home/tom/github/semcod/diagit/.venv/bin/python",
        pytest_extra=(),
        test_files=("tests/test_projection_migration.py", "tests/test_window_comparison.py"),
        pythonpath="src",
        description=(
            "Reduce cyclomatic complexity of `window_comparison` in `src/diagit/infrastructure/projection.py` "
            "from CC=61 to at most 15 by extracting cohesive helper functions while preserving exact comparison output and tests."
        ),
    ),
    StressTask(
        task_id="semcod-flowguard-dag",
        org="semcod",
        repository="semcod/flowguard",
        repo_path=Path("/home/tom/github/semcod/flowguard"),
        ticket="S10-FLOWGUARD-DAG",
        rel_file="src/flowguard/engine.py",
        function="_execute_dag",
        max_cc=15,
        pytest_bin=PYENV_PY,
        pytest_extra=(),
        test_files=("tests/test_flowguard.py",),
        pythonpath="src",
        description=(
            "Reduce cyclomatic complexity of `_execute_dag` in `src/flowguard/engine.py` "
            "from CC=25 to at most 15 by extracting cohesive helpers while preserving DAG scheduling, retries, and failure propagation."
        ),
    ),
    StressTask(
        task_id="semcod-repo2brief-render",
        org="semcod",
        repository="semcod/repo2brief",
        repo_path=Path("/home/tom/github/semcod/repo2brief"),
        ticket="S10-REPO2BRIEF-RND",
        rel_file="repo2brief/render.py",
        function="render_markdown",
        max_cc=15,
        pytest_bin=PYENV_PY,
        pytest_extra=(),
        test_files=("tests/test_repo2brief.py",),
        pythonpath=".",
        description=(
            "Reduce cyclomatic complexity of `render_markdown` in `repo2brief/render.py` "
            "from CC=28 to at most 15 by extracting section rendering helpers while preserving exact Markdown output."
        ),
    ),
    StressTask(
        task_id="autogrammar-uri2doql-render",
        org="autogrammar",
        repository="autogrammar/doql",
        repo_path=Path("/home/tom/github/autogrammar/doql"),
        ticket="S10-URI2DOQL-RND",
        rel_file="packages/uri2doql/src/uri2doql/query.py",
        function="_render_partial",
        max_cc=15,
        pytest_bin=PYENV_PY,
        pytest_extra=(),
        test_files=("packages/uri2doql/tests/test_query.py",),
        pythonpath="src:packages/uri2doql/src",
        description=(
            "Reduce cyclomatic complexity of `_render_partial` in `packages/uri2doql/src/uri2doql/query.py` "
            "from CC=33 to at most 15 by extracting cohesive rendering helpers while preserving query_uri behavior."
        ),
    ),
    StressTask(
        task_id="autogrammar-sumd-ignore",
        org="autogrammar",
        repository="autogrammar/sumd",
        repo_path=Path("/home/tom/github/autogrammar/sumd"),
        ticket="S10-SUMD-IGN",
        rel_file="sumd/extractor.py",
        function="_path_matches_pattern_cached",
        max_cc=15,
        pytest_bin=PYENV_PY,
        pytest_extra=(),
        test_files=("tests/test_extractor.py",),
        pythonpath=".",
        description=(
            "Reduce cyclomatic complexity of `_path_matches_pattern_cached` in `sumd/extractor.py` "
            "from CC=26 to at most 15 by extracting cohesive matcher helpers without changing ignore semantics."
        ),
    ),
    StressTask(
        task_id="autogrammar-testql-assertions",
        org="autogrammar",
        repository="autogrammar/testql",
        repo_path=Path("/home/tom/github/autogrammar/testql"),
        ticket="S10-TESTQL-ASRT",
        rel_file="testql/assertion_suite.py",
        function="parse_assertion_suite",
        max_cc=15,
        pytest_bin=PYENV_PY,
        pytest_extra=("--no-cov",),
        test_files=("tests/test_assertion_suite.py",),
        pythonpath=".",
        description=(
            "Reduce cyclomatic complexity of `parse_assertion_suite` in `testql/assertion_suite.py` "
            "from CC=22 to at most 15 by extracting cohesive parser helpers while preserving exact parsed assertion suites."
        ),
    ),
    StressTask(
        task_id="uritime-urtlog-mesh",
        org="uritime",
        repository="uritime/urtlog",
        repo_path=Path("/home/tom/github/uritime/urtlog"),
        ticket="S10-URTLOG-MESH",
        rel_file="src/urtlog/mesh_comm.py",
        function="_adapt_single_evops_entry",
        max_cc=15,
        pytest_bin="/home/tom/github/uritime/urtlog/.venv/bin/python",
        pytest_extra=(),
        test_files=("tests/test_mesh_comm.py",),
        pythonpath="src",
        description=(
            "Reduce cyclomatic complexity of `_adapt_single_evops_entry` in `src/urtlog/mesh_comm.py` "
            "from CC=101 to at most 15 by decomposing entry normalization and field mapping into cohesive helpers."
        ),
    ),
    StressTask(
        task_id="maskservice-displaynet-poll",
        org="maskservice",
        repository="maskservice/displaynet",
        repo_path=Path("/home/tom/github/maskservice/displaynet"),
        ticket="S10-DISPLAYNET-POLL",
        rel_file="src/stacknet_urtlog.py",
        function="poll",
        max_cc=15,
        pytest_bin=PYENV_PY,
        pytest_extra=(),
        test_files=("tests/test_stacknet_urtlog.py",),
        pythonpath="src",
        description=(
            "Reduce cyclomatic complexity of `poll` in `src/stacknet_urtlog.py` "
            "from CC=30 to at most 15 by extracting cohesive observation/event helpers without breaking subtests."
        ),
    ),
)


def _log(msg: str) -> None:
    with _PRINT_LOCK:
        print(msg, flush=True)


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


def _verify_tests(worktree: Path, task: StressTask) -> dict[str, Any]:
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
    dirs = list(dict.fromkeys([str(worktree), str(worktree.resolve())]))
    placeholders = ",".join("?" for _ in dirs)
    q = (
        "SELECT id, cost, tokens_input, tokens_output, tokens_reasoning, "
        "tokens_cache_read FROM session "
        f"WHERE directory IN ({placeholders}) AND time_created >= ? AND time_created <= ?"
    )
    with sqlite3.connect(f"file:{OPENCODE_DB}?mode=ro", uri=True, timeout=5.0) as conn:
        rows = conn.execute(q, (*dirs, since_ms, until_ms)).fetchall()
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


def _build_prompt(task: StressTask, arm: str, worktree: Path, pre_scan: dict[str, Any]) -> tuple[str, str]:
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
    pre_cc = next((f["complexity"] for f in pre_scan["functions"] if f["name"] == task.function), 0)
    policy_mode = triz_context.select_guidance_mode(pre_cc, 0, "code_refactor")
    if arm == "baseline":
        return base_prompt, "baseline"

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
    return base_prompt + "\n\n" + rich_brief, policy_mode


def _evaluate_run(
    task: StressTask,
    arm: str,
    policy_mode: str,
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
    touched_tests = [f for f in churn["files"] if f.startswith("tests/") or "/tests/" in f]
    fixed = not timed_out and target_post <= task.max_cc and pytest_res["passed"] and not smuggled and not touched_tests

    failure_reasons: list[str] = []
    if timed_out:
        failure_reasons.append("timed_out")
    if target_post > task.max_cc:
        failure_reasons.append(f"cc_over_limit:{target_post}>{task.max_cc}")
    if smuggled:
        failure_reasons.append(f"smuggled_helpers:{len(smuggled)}")
    if not pytest_res["passed"]:
        failure_reasons.append("pytest_failed")
    if touched_tests:
        failure_reasons.append("modified_tests")

    return {
        "task_id": task.task_id,
        "org": task.org,
        "repository": task.repository,
        "ticket": task.ticket,
        "rel_file": task.rel_file,
        "function": task.function,
        "arm": arm,
        "cc_tier": "monolith_ge55" if target_pre >= 55 else "mid_22_33",
        "policy_selected_mode": policy_mode,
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
        "failure_reasons": failure_reasons,
        "usage": usage,
        "patch": churn["patch"],
    }


def _run_one(task: StressTask, arm: str, model: str, timeout_s: float, out_dir: Path, resume: bool) -> dict[str, Any]:
    runs_dir = out_dir / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    run_json = runs_dir / f"{task.task_id}--{arm}.json"
    patch_file = runs_dir / f"{task.task_id}--{arm}.patch"
    if resume and run_json.is_file():
        return json.loads(run_json.read_text(encoding="utf-8"))

    wt = task.repo_path / ".worktrees" / f"triz-s10-{task.task_id}-{arm}"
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

        prompt, policy_mode = _build_prompt(task, arm, wt, pre_scan)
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

        record = _evaluate_run(task, arm, policy_mode, wt, pre_scan, dur, agent_rc, timed_out, usage)
        patch_file.write_text(record.pop("patch", ""), encoding="utf-8")
        record["patch_path"] = str(patch_file.relative_to(PACKAGE_ROOT))
        record["prompt_chars"] = len(prompt)
        run_json.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
        return record
    finally:
        subprocess.run(["git", "-C", str(task.repo_path), "worktree", "remove", "--force", str(wt)], check=False)


def _run_task_pair(task: StressTask, model: str, timeout_s: float, out_dir: Path, resume: bool) -> list[dict[str, Any]]:
    pair: list[dict[str, Any]] = []
    for arm in ARMS:
        _log(f"=== Running {task.task_id} :: {arm} ===")
        rec = _run_one(task, arm, model, timeout_s, out_dir, resume)
        u = rec.get("usage") or {}
        _log(
            f"  [{task.task_id} :: {arm}] fixed={rec['fixed']} cc={rec['target_cc_before']}->{rec['target_cc_after']} "
            f"smuggled={rec['smuggled_count']} pytest={rec['pytest']['passed']}({rec['pytest']['passed_tests']}) "
            f"dur={rec['duration_s']}s cost=${u.get('cost_usd', 0.0):.6f} churn={rec['churn']} reasons={rec['failure_reasons']}"
        )
        pair.append(rec)
    return pair


def _arm_stats(grp: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(grp)
    fixed_n = sum(1 for r in grp if r["fixed"])
    smuggled_n = sum(r["smuggled_count"] for r in grp)
    timeout_n = sum(1 for r in grp if r["timed_out"])
    avg_cc = round(sum(r["target_cc_after"] for r in grp if r["target_cc_after"] < 999) / max(1, sum(1 for r in grp if r["target_cc_after"] < 999)), 2)
    avg_dur = round(sum(r["duration_s"] for r in grp) / n, 2) if n else 0.0
    tot_cost = round(sum((r.get("usage") or {}).get("cost_usd", 0.0) for r in grp), 6)
    avg_cost = round(tot_cost / n, 6) if n else 0.0
    avg_churn = round(sum(r["churn"] for r in grp) / n, 1) if n else 0.0
    tot_in = sum((r.get("usage") or {}).get("tokens", {}).get("input", 0) for r in grp)
    tot_reason = sum((r.get("usage") or {}).get("tokens", {}).get("reasoning", 0) for r in grp)
    return {
        "runs": n,
        "fixed": fixed_n,
        "fix_rate_pct": round(100.0 * fixed_n / n, 1) if n else 0.0,
        "smuggled_total": smuggled_n,
        "timeouts": timeout_n,
        "avg_target_cc_after": avg_cc,
        "avg_duration_s": avg_dur,
        "avg_cost_usd": avg_cost,
        "total_cost_usd": tot_cost,
        "total_input_tokens": tot_in,
        "total_reasoning_tokens": tot_reason,
        "avg_churn": avg_churn,
    }


def _summarize(records: list[dict[str, Any]], model: str) -> dict[str, Any]:
    arms_summary = {arm: _arm_stats([r for r in records if r["arm"] == arm]) for arm in ARMS}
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
    tiers: dict[str, Any] = {}
    for tier in ("mid_22_33", "monolith_ge55"):
        tiers[tier] = {
            arm: _arm_stats([r for r in records if r["arm"] == arm and r["cc_tier"] == tier])
            for arm in ARMS
        }
    return {
        "schema": "wellmanifest.triz/stress10-ab/v1",
        "authority": "ADVISORY",
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "model": model,
        "tasks": [t_spec.task_id for t_spec in TASKS],
        "arms": arms_summary,
        "tiers": tiers,
        "delta_triz_vs_baseline": deltas,
        "records": records,
    }


def _render_report(summary: dict[str, Any]) -> str:
    d = summary["delta_triz_vs_baseline"]
    lines = [
        "# 10-Task Cross-Ecosystem Stress Benchmark (`ab-20261213-stress10`)",
        "",
        f"- Model: `{summary['model']}` | Recorded: `{summary['recorded_at']}` | Authority: `{summary['authority']}`",
        "",
        "## 1. Overall Arm Summary (10 repositories, 20 runs, CC=22..101)",
        "",
        "| Arm | Fixed | Avg CC After | Smuggled | Timeouts | Avg Agent (s) | Input Tokens | Reasoning Tokens | Total Cost | Avg Churn |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for arm, s in summary["arms"].items():
        lines.append(
            f"| `{arm}` | {s['fixed']}/{s['runs']} ({s['fix_rate_pct']}%) | {s['avg_target_cc_after']:.2f} | "
            f"{s['smuggled_total']} | {s['timeouts']} | {s['avg_duration_s']:.2f} | {s['total_input_tokens']} | "
            f"{s['total_reasoning_tokens']} | ${s['total_cost_usd']:.6f} | {s['avg_churn']:.1f} |"
        )
    lines.extend([
        "",
        f"**Paired Delta (`triz_rich_context` vs `baseline`):** ΔFixed={d['delta_fixed']:+d}, "
        f"ΔSmuggled={d['delta_smuggled']:+d}, ΔAvgCC={d['delta_avg_cc']:+.2f}, "
        f"ΔDuration={d['delta_duration_pct']:+.1f}%, ΔCost={d['delta_cost_pct']:+.1f}%, ΔChurn={d['delta_churn_pct']:+.1f}%",
        "",
        "## 2. Stratified by Complexity Tier (`mid_22_33` vs `monolith_ge55`)",
        "",
        "| Tier | Arm | Fixed | Avg CC After | Smuggled | Avg Agent (s) | Total Cost |",
        "|---|---|---:|---:|---:|---:|---:|",
    ])
    for tier, arms_map in summary["tiers"].items():
        for arm in ARMS:
            s = arms_map[arm]
            lines.append(
                f"| `{tier}` | `{arm}` | {s['fixed']}/{s['runs']} ({s['fix_rate_pct']}%) | "
                f"{s['avg_target_cc_after']:.2f} | {s['smuggled_total']} | {s['avg_duration_s']:.2f} | ${s['total_cost_usd']:.6f} |"
            )

    lines.extend([
        "",
        "## 3. Per-Run Breakdown",
        "",
        "| Repo / Function | Tier | Arm | Fixed | CC (before→after) | Smuggled | Pytest | Agent (s) | Cost USD | Churn | Notes |",
        "|---|---|---|---|---:|---:|---|---:|---:|---:|---|",
    ])
    for r in summary["records"]:
        u = r.get("usage") or {}
        py = r["pytest"]
        py_s = f"{'PASS' if py['passed'] else 'FAIL'} ({py['passed_tests']})"
        note = ", ".join(r.get("failure_reasons") or []) or "ok"
        lines.append(
            f"| `{r['repository']}` (`{r['function']}`) | `{r['cc_tier']}` | `{r['arm']}` | "
            f"{'yes' if r['fixed'] else 'no'} | {r['target_cc_before']}→{r['target_cc_after']} | "
            f"{r['smuggled_count']} | {py_s} | {r['duration_s']:.2f} | ${u.get('cost_usd', 0.0):.6f} | {r['churn']} | {note} |"
        )
    if summary.get("uribus_publish"):
        pub = summary["uribus_publish"].get("uribus") or {}
        lines.extend([
            "",
            "## 4. Live UriBus Publication",
            "",
            f"- `proc://uribus/eval/record`: ok=`{pub.get('ok')}` status=`{pub.get('status')}` "
            f"plan_event_id=`{pub.get('plan_event_id')}` log_event_id=`{pub.get('log_event_id')}`",
        ])
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run 10-task cross-ecosystem stress benchmark")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--timeout", type=float, default=300.0)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--publish-uribus", action="store_true")
    args = parser.parse_args(argv)

    args.out.mkdir(parents=True, exist_ok=True)
    by_task_order = {t.task_id: idx for idx, t in enumerate(TASKS)}
    collected: dict[str, list[dict[str, Any]]] = {}

    if args.workers <= 1:
        for t in TASKS:
            collected[t.task_id] = _run_task_pair(t, args.model, args.timeout, args.out, args.resume)
    else:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = {
                pool.submit(_run_task_pair, t, args.model, args.timeout, args.out, args.resume): t.task_id
                for t in TASKS
            }
            for fut in as_completed(futs):
                tid = futs[fut]
                collected[tid] = fut.result()

    records: list[dict[str, Any]] = []
    for tid in sorted(collected, key=lambda k: by_task_order[k]):
        records.extend(collected[tid])

    summary = _summarize(records, args.model)
    if args.publish_uribus:
        b = summary["arms"]["baseline"]
        t = summary["arms"]["triz_rich_context"]
        d = summary["delta_triz_vs_baseline"]
        pub = triz_standard.publish_uribus_eval(
            "CODE_COMPLEXITY_OVER_LIMIT",
            target_urn="urn:triz:benchmark:stress10-20261213",
            repository="wellmanifest/triz",
            outcome="succeeded" if t["fixed"] >= b["fixed"] else "failed",
            detail=(
                f"10-repo stress A/B: baseline={b['fixed']}/{b['runs']} avgCC={b['avg_target_cc_after']} "
                f"${b['total_cost_usd']:.4f}; triz_rich={t['fixed']}/{t['runs']} avgCC={t['avg_target_cc_after']} "
                f"${t['total_cost_usd']:.4f} (dCC={d['delta_avg_cc']:+.2f}, dCost={d['delta_cost_pct']:+.1f}%)"
            ),
            duration_ms=sum(r["duration_s"] for r in records) * 1000.0,
            progress_delta=int(t["fixed"]),
            state_clean=True,
            failure_class=None if t["fixed"] >= b["fixed"] else "code_defect",
            plan_only=False,
        )
        summary["uribus_publish"] = pub

    (args.out / "results.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    (args.out / "REPORT.md").write_text(_render_report(summary), encoding="utf-8")
    _log(f"\nWrote {args.out / 'REPORT.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
