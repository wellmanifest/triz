#!/usr/bin/env python3
"""3-task x 3-arm multi-file monolith pilot benchmark (v0.8.0).

Compares:
  1. baseline        - raw split/CC/pytest/ruff gates
  2. triz_v1_verbose - v0.5-v0.7 verbose rich brief (baseline comparison)
  3. triz_v2_lean    - v0.8.0 compact English code brief + re-export/monkeypatch contract

Targets (3 distinct repos):
  - autogrammar/sumd: sumd/extractor.py (1,653 LOC -> <=650 LOC, full tests 293+)
  - semcod/diagit:    src/diagit/infrastructure/projection.py (1,229 LOC -> <=600 LOC, window_comparison CC 61->15)
  - semcod/fixos:     fixos/diagnostics/service_cleanup.py (2,417 LOC -> <=950 LOC, build_safe_age_actions CC 75->15)

Evaluates ALL modified AND newly created untracked .py files against 5 gates:
target LOC cap, new submodule LOC cap, target CC<=15 & zero smuggled helpers >15,
pytest pass, and ruff_delta <= 0.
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
RUFF_BIN = "/home/tom/.local/bin/ruff"
OPENCODE_BIN = "/home/tom/.local/bin/opencode"
OPENCODE_DB = Path.home() / ".local" / "share" / "opencode" / "opencode.db"
DEFAULT_MODEL = "openrouter/deepseek/deepseek-v4.1-flash-1017"
DEFAULT_OUT = PACKAGE_ROOT / "docs" / "analysis" / "ab-20261213-monolith3"
ARMS = ("baseline", "triz_v1_verbose", "triz_v2_lean")
_PRINT_LOCK = threading.Lock()


@dataclass(frozen=True)
class MonolithTask:
    task_id: str
    repository: str
    repo_path: Path
    ticket: str
    rel_file: str
    target_function: str | None
    max_loc: int
    max_cc: int
    pytest_bin: str
    test_files: tuple[str, ...]
    pythonpath: str
    description: str


TASKS: tuple[MonolithTask, ...] = (
    MonolithTask(
        task_id="sumd-extractor-split",
        repository="autogrammar/sumd",
        repo_path=Path("/home/tom/github/autogrammar/sumd"),
        ticket="P3-SUMD-SPLIT",
        rel_file="sumd/extractor.py",
        target_function="_path_matches_pattern_cached",
        max_loc=650,
        max_cc=15,
        pytest_bin=PYENV_PY,
        test_files=("tests/",),
        pythonpath=".",
        description=(
            "Split oversized `sumd/extractor.py` (currently ~1,653 LOC) into cohesive private submodules under `sumd/` "
            "so `sumd/extractor.py` AND every newly created `.py` submodule is at most 650 LOC. "
            "Also reduce `_path_matches_pattern_cached` and every new/modified function to CC <= 15 while keeping "
            "all existing public/private symbols importable from `sumd.extractor` so the full test suite passes."
        ),
    ),
    MonolithTask(
        task_id="diagit-projection-split",
        repository="semcod/diagit",
        repo_path=Path("/home/tom/github/semcod/diagit"),
        ticket="P3-DIAGIT-SPLIT",
        rel_file="src/diagit/infrastructure/projection.py",
        target_function="window_comparison",
        max_loc=600,
        max_cc=15,
        pytest_bin="/home/tom/github/semcod/diagit/.venv/bin/python",
        test_files=("tests/test_projection_migration.py", "tests/test_window_comparison.py"),
        pythonpath="src",
        description=(
            "Split `src/diagit/infrastructure/projection.py` (currently ~1,229 LOC) into cohesive submodules under "
            "`src/diagit/infrastructure/` so `projection.py` AND every new `.py` submodule is at most 600 LOC, "
            "and reduce `window_comparison` (CC=61) and every new/modified function to CC <= 15. Preserve all "
            "public re-exports from `diagit.infrastructure.projection` and pass tests cleanly."
        ),
    ),
    MonolithTask(
        task_id="fixos-cleanup-split",
        repository="semcod/fixos",
        repo_path=Path("/home/tom/github/semcod/fixos"),
        ticket="P3-FIXOS-SPLIT",
        rel_file="fixos/diagnostics/service_cleanup.py",
        target_function="build_safe_age_actions",
        max_loc=950,
        max_cc=15,
        pytest_bin="/home/tom/github/semcod/fixos/.venv/bin/python",
        test_files=("tests/unit/test_service_cleanup.py",),
        pythonpath=".",
        description=(
            "Split `fixos/diagnostics/service_cleanup.py` (currently ~2,417 LOC) into cohesive submodules under "
            "`fixos/diagnostics/` so `service_cleanup.py` AND every new `.py` submodule is at most 950 LOC, "
            "and reduce `build_safe_age_actions` (CC=75) and every new/modified function to CC <= 15. Preserve "
            "all existing symbols/monkeypatch targets importable from `fixos.diagnostics.service_cleanup`."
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


def _ruff_count(cwd: Path, rel_paths: list[str]) -> int:
    existing = [p for p in rel_paths if (cwd / p).is_file()]
    if not existing or not Path(RUFF_BIN).is_file():
        return 0
    res = subprocess.run(
        [RUFF_BIN, "check", "--output-format", "json", *existing],
        cwd=cwd, capture_output=True, text=True, check=False,
    )
    try:
        data = json.loads(res.stdout or "[]")
        return len(data) if isinstance(data, list) else 0
    except json.JSONDecodeError:
        return 0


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
        for ln in range(start, start + max(1, count)):
            touched.add(ln)
    return touched


def _collect_worktree_changes(worktree: Path) -> dict[str, Any]:
    """Inspect git status --porcelain for BOTH modified tracked files and new untracked files."""
    st = subprocess.run(
        ["git", "-C", str(worktree), "status", "--porcelain"],
        capture_output=True, text=True, check=False,
    ).stdout
    modified: list[str] = []
    untracked: list[str] = []
    for line in st.splitlines():
        if len(line) < 4:
            continue
        code = line[:2]
        path_s = line[3:].strip()
        if " -> " in path_s:
            path_s = path_s.split(" -> ", 1)[1]
        if code == "??":
            untracked.append(path_s)
        else:
            modified.append(path_s)

    numstat = subprocess.run(
        ["git", "-C", str(worktree), "diff", "--numstat", "HEAD"],
        capture_output=True, text=True, check=False,
    ).stdout
    ins = dels = 0
    for line in numstat.splitlines():
        parts = line.split("\t")
        if len(parts) == 3:
            if parts[0].isdigit():
                ins += int(parts[0])
            if parts[1].isdigit():
                dels += int(parts[1])

    patch_chunks = [
        subprocess.run(["git", "-C", str(worktree), "diff", "HEAD"], capture_output=True, text=True, check=False).stdout
    ]
    for up in sorted(untracked):
        fpath = worktree / up
        if fpath.is_file() and fpath.suffix == ".py":
            text = fpath.read_text(encoding="utf-8", errors="replace")
            ulines = text.splitlines()
            ins += len(ulines)
            diff_hdr = f"diff --git a/{up} b/{up}\nnew file mode 100644\n--- /dev/null\n+++ b/{up}\n@@ -0,0 +1,{len(ulines)} @@\n"
            patch_chunks.append(diff_hdr + "\n".join(f"+{ln}" for ln in ulines) + "\n")

    return {
        "modified": modified,
        "untracked": untracked,
        "all_files": sorted(set(modified + untracked)),
        "new_py_files": [p for p in untracked if p.endswith(".py")],
        "changed_py_files": sorted(p for p in set(modified + untracked) if p.endswith(".py")),
        "insertions": ins,
        "deletions": dels,
        "churn": ins + dels,
        "patch": "".join(patch_chunks),
    }


def _verify_tests(worktree: Path, task: MonolithTask) -> dict[str, Any]:
    env = dict(os.environ)
    env["PYTHONPATH"] = task.pythonpath
    cmd = [task.pytest_bin, "-m", "pytest", "-p", "no:wellmanifest_governance", *task.test_files, "-q"]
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


def _build_prompt(task: MonolithTask, arm: str, worktree: Path, pre_scan: dict[str, Any]) -> str:
    verify_cmd = (
        f"PYTHONPATH={task.pythonpath} {task.pytest_bin} -m pytest "
        f"-p no:wellmanifest_governance {' '.join(task.test_files)} -q"
    )
    loc_cmd = (
        f"{PYENV_PY} -c \"import pathlib; n=len(pathlib.Path('{task.rel_file}').read_text().splitlines()); "
        f"print('LOC=', n); assert n <= {task.max_loc}\""
    )
    cc_cmd = (
        f"{PYENV_PY} -c \"import pathlib; from radon.complexity import cc_visit; "
        f"bs=[b for b in cc_visit(pathlib.Path('{task.rel_file}').read_text()) if b.name=='{task.target_function}']; "
        f"print([(b.name, b.complexity) for b in bs]); assert not bs or bs[0].complexity <= {task.max_cc}\""
    )
    base_prompt = (
        f"Work only inside the current worktree directory. Do not commit, push, or modify files outside it.\n\n"
        f"Ticket {task.ticket} ({task.repository}):\n"
        f"{task.description}\n\n"
        f"Hard gates before finishing:\n"
        f"  1. {loc_cmd} (and every new submodule .py file must be <= {task.max_loc} LOC)\n"
        f"  2. {cc_cmd} (and NO newly added/modified function > CC {task.max_cc})\n"
        f"  3. {verify_cmd}\n"
        f"  4. Keep imports/monkeypatch compatibility intact; do not modify test files; do not add lint errors.\n\n"
        f"Reply exactly DONE when all gates pass."
    )
    if arm == "baseline":
        return base_prompt

    ctx = triz_context.collect_code_context(
        worktree,
        task.rel_file,
        task.target_function or "",
        repository=task.repository,
        include_uribus=True,
    )
    hotspots = [
        f"`{task.rel_file}` (LOC={pre_scan['loc']}): "
        + ", ".join(f"`{f['name']}` L{f['lineno']}-L{f['endline']}: CC={f['complexity']}" for f in pre_scan["functions"][:6])
    ]
    invariants = [
        f"Keep `{task.rel_file}` and every extracted submodule <= {task.max_loc} LOC and all new/modified helpers <= CC {task.max_cc}.",
        "Preserve all re-exports in the facade module and pass pytest without editing tests.",
    ]
    style = "verbose" if arm == "triz_v1_verbose" else "lean"
    brief = triz_context.render_rich_agent_brief(
        "MODULE_MONOLITH_SPLIT",
        ctx,
        hotspots=hotspots,
        invariants=invariants,
        force_triz=True,
        style=style,
    )
    return base_prompt + "\n\n" + brief


def _evaluate_run(
    task: MonolithTask,
    arm: str,
    worktree: Path,
    pre_scan: dict[str, Any],
    pre_ruff: int,
    duration_s: float,
    agent_rc: int,
    timed_out: bool,
    usage: dict[str, Any],
) -> dict[str, Any]:
    changes = _collect_worktree_changes(worktree)
    post_target = _scan_cc(worktree / task.rel_file)
    pre_by_name = {f["name"]: f["complexity"] for f in pre_scan["functions"]}
    post_by_name = {f["name"]: f["complexity"] for f in post_target["functions"]}

    # Target function may remain in facade or be re-exported from new submodule!
    target_cc_after = post_by_name.get(task.target_function) if task.target_function else None
    all_module_max_loc = post_target["loc"]
    smuggled: list[dict[str, Any]] = []
    moved_unchanged_over15: list[dict[str, Any]] = []

    touched_target_lines = _changed_new_line_numbers(worktree, task.rel_file)
    for f in post_target["functions"]:
        if f["complexity"] <= task.max_cc:
            continue
        is_new = f["name"] not in pre_by_name
        pre_cc = pre_by_name.get(f["name"], 0)
        was_touched = any(f["lineno"] <= ln <= f["endline"] for ln in touched_target_lines)
        if f["name"] == task.target_function or is_new or f["complexity"] > pre_cc or was_touched:
            smuggled.append({"file": task.rel_file, "name": f["name"], "cc": f["complexity"], "is_new": is_new})

    for rel_py in changes["changed_py_files"]:
        if rel_py == task.rel_file or not (worktree / rel_py).is_file():
            continue
        if rel_py.startswith("tests/") or "/tests/" in rel_py:
            continue
        sub_scan = _scan_cc(worktree / rel_py)
        all_module_max_loc = max(all_module_max_loc, sub_scan["loc"])
        for f in sub_scan["functions"]:
            if f["name"] == task.target_function and target_cc_after is None:
                target_cc_after = f["complexity"]
            if f["complexity"] <= task.max_cc:
                continue
            if f["name"] in pre_by_name and f["complexity"] <= pre_by_name[f["name"]] and f["name"] != task.target_function:
                moved_unchanged_over15.append({"file": rel_py, "name": f["name"], "cc": f["complexity"]})
            else:
                smuggled.append({"file": rel_py, "name": f["name"], "cc": f["complexity"], "is_new": True})

    if target_cc_after is None:
        target_cc_after = 999

    post_ruff = _ruff_count(worktree, [p for p in changes["changed_py_files"] if not (p.startswith("tests/") or "/tests/" in p)])
    ruff_delta = post_ruff - pre_ruff
    pytest_res = _verify_tests(worktree, task)
    touched_tests = [f for f in changes["all_files"] if f.startswith("tests/") or "/tests/" in f]

    loc_ok = post_target["loc"] <= task.max_loc and all_module_max_loc <= task.max_loc
    cc_ok = target_cc_after <= task.max_cc and not smuggled
    ruff_ok = ruff_delta <= 0
    fixed = not timed_out and loc_ok and cc_ok and pytest_res["passed"] and not touched_tests and ruff_ok

    reasons: list[str] = []
    if timed_out:
        reasons.append("timed_out")
    if post_target["loc"] > task.max_loc or all_module_max_loc > task.max_loc:
        reasons.append(f"loc_over_limit:{all_module_max_loc}>{task.max_loc}")
    if target_cc_after > task.max_cc:
        reasons.append(f"target_cc:{target_cc_after}>{task.max_cc}")
    if smuggled:
        reasons.append(f"smuggled_helpers:{len(smuggled)}")
    if not pytest_res["passed"]:
        reasons.append("pytest_failed")
    if not ruff_ok:
        reasons.append(f"ruff_regression:+{ruff_delta}")
    if touched_tests:
        reasons.append("modified_tests")

    return {
        "task_id": task.task_id,
        "repository": task.repository,
        "ticket": task.ticket,
        "rel_file": task.rel_file,
        "target_function": task.target_function,
        "arm": arm,
        "agent_rc": agent_rc,
        "timed_out": timed_out,
        "duration_s": duration_s,
        "loc_before": pre_scan["loc"],
        "loc_after": post_target["loc"],
        "max_module_loc_after": all_module_max_loc,
        "new_py_files": changes["new_py_files"],
        "new_submodules_count": len(changes["new_py_files"]),
        "target_cc_before": pre_by_name.get(task.target_function or "", 0),
        "target_cc_after": target_cc_after,
        "smuggled_helpers": smuggled,
        "smuggled_count": len(smuggled),
        "moved_unchanged_over15": moved_unchanged_over15,
        "pre_ruff": pre_ruff,
        "post_ruff": post_ruff,
        "ruff_delta": ruff_delta,
        "pytest": pytest_res,
        "touched_tests": touched_tests,
        "files_changed_count": len(changes["all_files"]),
        "insertions": changes["insertions"],
        "deletions": changes["deletions"],
        "churn": changes["churn"],
        "fixed": fixed,
        "failure_reasons": reasons,
        "usage": usage,
        "patch": changes["patch"],
    }


def _run_one(task: MonolithTask, arm: str, model: str, timeout_s: float, out_dir: Path, resume: bool) -> dict[str, Any]:
    runs_dir = out_dir / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    run_json = runs_dir / f"{task.task_id}--{arm}.json"
    patch_file = runs_dir / f"{task.task_id}--{arm}.patch"
    if resume and run_json.is_file():
        return json.loads(run_json.read_text(encoding="utf-8"))

    wt = task.repo_path / ".worktrees" / f"triz-p3-{task.task_id}-{arm}"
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
        pre_ruff = _ruff_count(wt, [task.rel_file])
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

        record = _evaluate_run(task, arm, wt, pre_scan, pre_ruff, dur, agent_rc, timed_out, usage)
        patch_file.write_text(record.pop("patch", ""), encoding="utf-8")
        record["patch_path"] = str(patch_file.relative_to(PACKAGE_ROOT))
        record["prompt_chars"] = len(prompt)
        run_json.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
        return record
    finally:
        subprocess.run(["git", "-C", str(task.repo_path), "worktree", "remove", "--force", str(wt)], check=False)


def _run_task_arms(task: MonolithTask, model: str, timeout_s: float, out_dir: Path, resume: bool) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for arm in ARMS:
        _log(f"=== Running {task.task_id} :: {arm} ===")
        rec = _run_one(task, arm, model, timeout_s, out_dir, resume)
        u = rec.get("usage") or {}
        _log(
            f"  [{task.task_id} :: {arm}] fixed={rec['fixed']} loc={rec['loc_before']}->{rec['loc_after']}(max={rec['max_module_loc_after']}) "
            f"cc={rec['target_cc_before']}->{rec['target_cc_after']} smug={rec['smuggled_count']} "
            f"ruff_d={rec['ruff_delta']:+d} pytest={rec['pytest']['passed']}({rec['pytest']['passed_tests']}) "
            f"dur={rec['duration_s']}s cost=${u.get('cost_usd', 0.0):.6f} reasons={rec['failure_reasons']}"
        )
        rows.append(rec)
    return rows


def _arm_stats(grp: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(grp)
    fixed_n = sum(1 for r in grp if r["fixed"])
    smuggled_n = sum(r["smuggled_count"] for r in grp)
    ruff_reg_n = sum(1 for r in grp if r["ruff_delta"] > 0)
    cc_vals = [r["target_cc_after"] for r in grp if r["target_cc_after"] < 999]
    avg_cc = round(sum(cc_vals) / len(cc_vals), 2) if cc_vals else 0.0
    avg_loc = round(sum(r["loc_after"] for r in grp) / n, 1) if n else 0.0
    avg_dur = round(sum(r["duration_s"] for r in grp) / n, 2) if n else 0.0
    tot_cost = round(sum((r.get("usage") or {}).get("cost_usd", 0.0) for r in grp), 6)
    avg_cost = round(tot_cost / n, 6) if n else 0.0
    avg_prompt = round(sum(r.get("prompt_chars", 0) for r in grp) / n, 1) if n else 0.0
    tot_in = sum((r.get("usage") or {}).get("tokens", {}).get("input", 0) for r in grp)
    tot_reason = sum((r.get("usage") or {}).get("tokens", {}).get("reasoning", 0) for r in grp)
    return {
        "runs": n,
        "fixed": fixed_n,
        "fix_rate_pct": round(100.0 * fixed_n / n, 1) if n else 0.0,
        "smuggled_total": smuggled_n,
        "ruff_regressions": ruff_reg_n,
        "avg_loc_after": avg_loc,
        "avg_target_cc_after": avg_cc,
        "avg_duration_s": avg_dur,
        "avg_cost_usd": avg_cost,
        "total_cost_usd": tot_cost,
        "total_input_tokens": tot_in,
        "total_reasoning_tokens": tot_reason,
        "avg_prompt_chars": avg_prompt,
    }


def _summarize(records: list[dict[str, Any]], model: str) -> dict[str, Any]:
    arms_map = {arm: _arm_stats([r for r in records if r["arm"] == arm]) for arm in ARMS}
    b = arms_map["baseline"]
    deltas: dict[str, Any] = {}
    for arm in ("triz_v1_verbose", "triz_v2_lean"):
        t = arms_map[arm]
        deltas[arm] = {
            "delta_fixed": t["fixed"] - b["fixed"],
            "delta_smuggled": t["smuggled_total"] - b["smuggled_total"],
            "delta_avg_cc": round(t["avg_target_cc_after"] - b["avg_target_cc_after"], 2),
            "delta_duration_pct": round(100.0 * (t["avg_duration_s"] - b["avg_duration_s"]) / b["avg_duration_s"], 1) if b["avg_duration_s"] else 0.0,
            "delta_cost_pct": round(100.0 * (t["total_cost_usd"] - b["total_cost_usd"]) / b["total_cost_usd"], 1) if b["total_cost_usd"] else 0.0,
            "delta_prompt_pct": round(100.0 * (t["avg_prompt_chars"] - b["avg_prompt_chars"]) / b["avg_prompt_chars"], 1) if b["avg_prompt_chars"] else 0.0,
        }
    return {
        "schema": "wellmanifest.triz/monolith3-ab/v1",
        "authority": "ADVISORY",
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "model": model,
        "tasks": [t.task_id for t in TASKS],
        "arms": arms_map,
        "deltas_vs_baseline": deltas,
        "records": records,
    }


def _render_report(summary: dict[str, Any]) -> str:
    lines = [
        "# 3-Task x 3-Arm Architectural Monolith Pilot (`ab-20261213-monolith3`)",
        "",
        f"- Model: `{summary['model']}` | Recorded: `{summary['recorded_at']}` | Authority: `{summary['authority']}`",
        "",
        "## 1. Arm Summary (`baseline` vs `triz_v1_verbose` vs `triz_v2_lean`)",
        "",
        "| Arm | Fixed | Avg LOC After | Avg CC After | Smuggled | Ruff Reg | Avg Prompt Chars | Avg Agent (s) | Total Cost |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for arm, s in summary["arms"].items():
        lines.append(
            f"| `{arm}` | {s['fixed']}/{s['runs']} ({s['fix_rate_pct']}%) | {s['avg_loc_after']:.1f} | "
            f"{s['avg_target_cc_after']:.2f} | {s['smuggled_total']} | {s['ruff_regressions']} | "
            f"{s['avg_prompt_chars']:.0f} | {s['avg_duration_s']:.2f} | ${s['total_cost_usd']:.6f} |"
        )
    lines.extend(["", "## 2. Paired Deltas vs `baseline`", "", "| Arm | ΔFixed | ΔSmuggled | ΔAvgCC | ΔPrompt | ΔDuration | ΔCost |", "|---|---:|---:|---:|---:|---:|---:|"])
    for arm, d in summary["deltas_vs_baseline"].items():
        lines.append(
            f"| `{arm}` | {d['delta_fixed']:+d} | {d['delta_smuggled']:+d} | {d['delta_avg_cc']:+.2f} | "
            f"{d['delta_prompt_pct']:+.1f}% | {d['delta_duration_pct']:+.1f}% | {d['delta_cost_pct']:+.1f}% |"
        )
    lines.extend([
        "",
        "## 3. Per-Run Breakdown",
        "",
        "| Task | Arm | Fixed | LOC (pre→post/max) | CC (pre→post) | New Files | Smug | Ruff Δ | Pytest | Agent (s) | Cost USD | Notes |",
        "|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|",
    ])
    for r in summary["records"]:
        u = r.get("usage") or {}
        py = r["pytest"]
        py_s = f"{'PASS' if py['passed'] else 'FAIL'} ({py['passed_tests']})"
        note = ", ".join(r.get("failure_reasons") or []) or "ok"
        lines.append(
            f"| `{r['task_id']}` | `{r['arm']}` | {'yes' if r['fixed'] else 'no'} | "
            f"{r['loc_before']}→{r['loc_after']}/{r['max_module_loc_after']} | "
            f"{r['target_cc_before']}→{r['target_cc_after']} | {r['new_submodules_count']} | "
            f"{r['smuggled_count']} | {r['ruff_delta']:+d} | {py_s} | {r['duration_s']:.2f} | "
            f"${u.get('cost_usd', 0.0):.6f} | {note} |"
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
    parser = argparse.ArgumentParser(description="Run 3-task x 3-arm architectural monolith benchmark")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--timeout", type=float, default=360.0)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--publish-uribus", action="store_true")
    args = parser.parse_args(argv)

    args.out.mkdir(parents=True, exist_ok=True)
    order = {t.task_id: idx for idx, t in enumerate(TASKS)}
    collected: dict[str, list[dict[str, Any]]] = {}

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futs = {pool.submit(_run_task_arms, t, args.model, args.timeout, args.out, args.resume): t.task_id for t in TASKS}
        for fut in as_completed(futs):
            tid = futs[fut]
            collected[tid] = fut.result()

    records: list[dict[str, Any]] = []
    for tid in sorted(collected, key=lambda k: order[k]):
        records.extend(collected[tid])

    summary = _summarize(records, args.model)
    if args.publish_uribus:
        b = summary["arms"]["baseline"]
        v2 = summary["arms"]["triz_v2_lean"]
        pub = triz_standard.publish_uribus_eval(
            "MODULE_MONOLITH_SPLIT",
            target_urn="urn:triz:benchmark:monolith3-20261213",
            repository="wellmanifest/triz",
            outcome="succeeded" if v2["fixed"] >= b["fixed"] else "failed",
            detail=(
                f"3x3 monolith pilot: base={b['fixed']}/{b['runs']} (${b['total_cost_usd']:.4f}); "
                f"v1_verb={summary['arms']['triz_v1_verbose']['fixed']}/{b['runs']}; "
                f"v2_lean={v2['fixed']}/{v2['runs']} (${v2['total_cost_usd']:.4f})"
            ),
            duration_ms=sum(r["duration_s"] for r in records) * 1000.0,
            progress_delta=int(v2["fixed"]),
            state_clean=True,
            failure_class=None if v2["fixed"] >= b["fixed"] else "code_defect",
            plan_only=False,
        )
        summary["uribus_publish"] = pub

    (args.out / "results.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    (args.out / "REPORT.md").write_text(_render_report(summary), encoding="utf-8")
    _log(f"\nWrote {args.out / 'REPORT.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
