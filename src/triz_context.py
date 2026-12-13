"""Stdlib-only zero-LLM contextual enricher for wellmanifest/triz.

Gathers AST complexity and callees, cross-file callers, test coverage maps,
recent git history, ecosystem contract markers (semcod/*, autogrammar/*),
and live UriBus negative-memory telemetry without invoking an LLM.
"""
from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
from typing import Any
import urllib.error

import triz_standard

CONTEXT_SCHEMA = "wellmanifest.triz/rich-context/v1"
READINESS_SCHEMA = "wellmanifest.triz/autonomy-readiness/v1"
_AUTONOMY_UNITS = (
    "subactor-coding-agent.service",
    "subactor-pr-controller.service",
    "subactor-repair-agent.service",
    "subactor-autonom-user.service",
    "willman-observation-autonomy.service",
    "uritask-tellmesh-auto-resume.service",
    "maskservice-domains-telemetry-test.service",
    "subactor-host-doctor.service",
    "wellmanifest-triz-advisor.service",
)
_SKIP_DIRS = frozenset({
    ".git", ".worktrees", ".subactor", ".planfile", ".governance",
    ".venv", "venv", "__pycache__", "node_modules", "target",
    "build", "dist", ".tox", ".mypy_cache", ".pytest_cache", ".ruff_cache",
})
_BUILTIN_CALLEES = frozenset({
    "len", "str", "int", "float", "bool", "list", "dict", "set", "tuple",
    "isinstance", "issubclass", "hasattr", "getattr", "setattr", "any", "all",
    "sorted", "enumerate", "range", "zip", "min", "max", "sum", "print",
    "open", "type", "repr", "format", "append", "extend", "get", "items",
    "keys", "values", "strip", "split", "join", "startswith", "endswith",
    "Path", "ValueError", "TypeError", "RuntimeError", "KeyError",
})
_ECOSYSTEM_CLIS = ("doql", "testql", "diff-dsl", "testless", "fixos", "code2llm", "urtlog", "planfile")


def _count_branch_nodes(node: ast.AST) -> int:
    branches = 1
    for child in ast.walk(node):
        if isinstance(child, (ast.If, ast.While, ast.For, ast.AsyncFor, ast.With, ast.AsyncWith, ast.ExceptHandler, ast.IfExp)):
            branches += 1
        elif isinstance(child, ast.BoolOp):
            branches += max(0, len(child.values) - 1)
        elif isinstance(child, ast.comprehension):
            branches += 1 + len(child.ifs)
        elif hasattr(ast, "Match") and isinstance(child, ast.Match):
            branches += len(child.cases)
    return branches


def _callee_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _inspect_target_ast(file_path: Path, target_function: str) -> dict[str, Any]:
    src = file_path.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(file_path))
    loc = len(src.splitlines())
    functions: list[dict[str, Any]] = []
    callees: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            cc = _count_branch_nodes(node)
            start = int(node.lineno)
            end = int(getattr(node, "end_lineno", start))
            functions.append({
                "name": node.name,
                "lineno": start,
                "endline": end,
                "complexity_ast": cc,
            })
            if node.name == target_function and not callees:
                seen: set[str] = set()
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Call):
                        cname = _callee_name(sub.func)
                        if cname and cname not in _BUILTIN_CALLEES and cname != target_function and cname not in seen:
                            seen.add(cname)
                            callees.append(cname)

    functions.sort(key=lambda x: (-x["complexity_ast"], x["lineno"]))
    target_info = next((f for f in functions if f["name"] == target_function), None)
    return {
        "loc": loc,
        "target": target_info,
        "functions": functions[:10],
        "callees": callees[:15],
    }


def _iter_repo_files(repo_path: Path, suffix: str | None = ".py") -> list[Path]:
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(repo_path):
        dirnames[:] = sorted(d for d in dirnames if d not in _SKIP_DIRS)
        for fname in sorted(filenames):
            if suffix and not fname.endswith(suffix):
                continue
            found.append(Path(dirpath) / fname)
    return found


def _scan_callers_and_tests(repo_path: Path, rel_file: str, target_function: str) -> dict[str, Any]:
    sym_re = re.compile(rf"\b{re.escape(target_function)}\b")
    mod_stem = Path(rel_file).stem
    mod_re = re.compile(rf"\b{re.escape(mod_stem)}\b")

    callers: list[str] = []
    direct_tests: list[str] = []
    module_tests: list[str] = []
    for pyf in _iter_repo_files(repo_path, ".py"):
        rel = str(pyf.relative_to(repo_path))
        try:
            text = pyf.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        is_test = rel.startswith("tests/") or "/tests/" in rel or pyf.name.startswith("test_")
        if is_test:
            if sym_re.search(text):
                direct_tests.append(rel)
            elif mod_re.search(text):
                module_tests.append(rel)
        elif rel != rel_file and sym_re.search(text):
            callers.append(rel)

    return {
        "external_callers": callers[:10],
        "direct_symbol_tests": direct_tests[:10],
        "module_level_tests": module_tests[:10],
    }


def _scan_imported_symbols(repo_path: Path, rel_file: str) -> list[str]:
    """Scan repo Python files/tests for symbols imported from or monkeypatched on rel_file."""
    p = Path(rel_file)
    parts = list(p.with_suffix("").parts)
    if parts and parts[0] == "src":
        parts = parts[1:]
    mod_fq = ".".join(parts)
    mod_stem = p.stem
    dotted_re = re.compile(rf"\b{re.escape(mod_stem)}\.([A-Za-z_][A-Za-z0-9_]*)\b")
    symbols: list[str] = []
    seen: set[str] = set()

    def _add(sym: str) -> None:
        if sym and sym != "*" and sym not in seen:
            seen.add(sym)
            symbols.append(sym)

    for pyf in _iter_repo_files(repo_path, ".py"):
        if str(pyf.relative_to(repo_path)) == rel_file:
            continue
        try:
            text = pyf.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        try:
            tree = ast.parse(text, filename=str(pyf))
        except SyntaxError:
            tree = None
        if tree is not None:
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module:
                    if node.module == mod_fq or node.module.endswith(f".{mod_stem}") or node.module == mod_stem:
                        for alias in node.names:
                            _add(alias.name)
        for m in dotted_re.finditer(text):
            _add(m.group(1))
    return symbols[:25]


def _detect_ecosystem_markers(repo_path: Path) -> dict[str, Any]:
    markers: list[str] = []
    if (repo_path / ".governance" / "manifest.json").is_file():
        markers.append("wellmanifest/new-project (.governance/manifest.json)")
    if (repo_path / "project" / "analysis.toon.yaml").is_file():
        markers.append("semcod/code2llm (project/analysis.toon.yaml)")
    if (repo_path / ".testless.yml").is_file():
        markers.append("semcod/testless (.testless.yml)")
    if (repo_path / "pyproject.toml").is_file():
        markers.append("python/pyproject.toml")
    all_files = _iter_repo_files(repo_path, suffix=None)
    if any(p.suffix == ".doql" or p.name.endswith(".doql.yaml") for p in all_files):
        markers.append("autogrammar/doql (*.doql)")
    if any("testql" in p.name or "testtoon" in p.name for p in all_files):
        markers.append("autogrammar/testql (*.testql / testtoon)")
    if any(p.name.endswith("dsl.yaml") or "wellmanifest.dsl" in p.name for p in all_files):
        markers.append("autogrammar/diff-dsl")

    available_clis: list[str] = []
    local_bin = Path.home() / ".local" / "bin"
    for name in _ECOSYSTEM_CLIS:
        if shutil.which(name) or (local_bin / name).is_file():
            available_clis.append(name)

    return {
        "markers": markers,
        "available_clis": available_clis,
    }


def _recent_git_log(repo_path: Path, rel_file: str, limit: int = 5) -> list[str]:
    try:
        res = subprocess.run(
            ["git", "-C", str(repo_path), "log", f"-n{limit}", "--oneline", "--", rel_file],
            capture_output=True, text=True, timeout=4.0, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if res.returncode != 0:
        return []
    return [line.strip() for line in res.stdout.splitlines() if line.strip()][:limit]


def _query_uribus_context(
    target_urn: str,
    repository: str | None,
    uribus_base: str,
) -> dict[str, Any]:
    cb = triz_standard.query_uribus_circuit_breaker(target_urn, base=uribus_base, timeout=3.0)
    repo_failures = 0
    total_failed = 0
    blockers_available = False
    try:
        blk_resp = triz_standard.call_uribus("proc://uribus/eval/blockers", {}, base=uribus_base, timeout=3.0)
        blk = blk_resp.get("result") if isinstance(blk_resp.get("result"), dict) else blk_resp
        blockers_available = True
        total_failed = int(blk.get("total_failed") or 0)
        if repository:
            for item in blk.get("by_repository") or []:
                if item.get("repository") == repository:
                    repo_failures = int(item.get("count") or 0)
                    break
    except (OSError, ValueError, urllib.error.URLError):
        pass

    return {
        "available": bool(cb.get("available")) or blockers_available,
        "circuit_breaker": cb,
        "repository": repository,
        "repo_failures_24h": repo_failures,
        "fleet_failures_24h": total_failed,
    }


def select_guidance_mode(cc: int, cb_streak: int = 0, signal_category: str = "code_refactor") -> str:
    """Apply TRIZ #35 (upon_condition): reserve full Most TRIZ brief for non-trivial or recurring work."""
    if cc >= 25 or cb_streak >= 1 or signal_category != "code_refactor":
        return "triz_rich_context"
    return "facts_only"


def collect_code_context(
    repo_path: str | Path,
    rel_file: str,
    target_function: str,
    *,
    repository: str | None = None,
    target_urn: str | None = None,
    uribus_base: str = triz_standard.DEFAULT_URIBUS_BASE,
    include_uribus: bool = True,
) -> dict[str, Any]:
    """Collect zero-LLM AST, callers, test coverage, git history, ecosystem markers, and UriBus context."""
    root = Path(repo_path).resolve()
    file_path = root / rel_file
    if not file_path.is_file():
        raise FileNotFoundError(f"Target file not found: {file_path}")

    ast_info = _inspect_target_ast(file_path, target_function)
    refs = _scan_callers_and_tests(root, rel_file, target_function)
    imported_syms = _scan_imported_symbols(root, rel_file)
    eco = _detect_ecosystem_markers(root)
    git_recent = _recent_git_log(root, rel_file)

    repo_label = repository or f"{root.parent.name}/{root.name}"
    urn = target_urn or f"urn:repo:target:{repo_label.replace('/', ':')}"
    uribus_ctx = (
        _query_uribus_context(urn, repo_label, uribus_base)
        if include_uribus
        else {"available": False, "skipped": True}
    )

    gaps: list[str] = []
    t_info = ast_info.get("target")
    t_cc = int(t_info["complexity_ast"]) if t_info else 0
    if not t_info:
        gaps.append(f"target_function_not_found:{target_function}")
    elif t_cc > 15:
        gaps.append(f"cc_over_limit:{target_function}={t_cc}>15")
    if not refs["direct_symbol_tests"]:
        gaps.append("no_direct_symbol_test_mention")
    if uribus_ctx.get("repo_failures_24h", 0) > 0:
        gaps.append(f"uribus_repo_failures_24h:{uribus_ctx['repo_failures_24h']}")

    cb_streak = int((uribus_ctx.get("circuit_breaker") or {}).get("total_zero_progress_streak") or 0)
    recommended_mode = select_guidance_mode(t_cc, cb_streak=cb_streak, signal_category="code_refactor")

    return {
        "schema": CONTEXT_SCHEMA,
        "authority": "ADVISORY",
        "repo_path": str(root),
        "repository": repo_label,
        "rel_file": rel_file,
        "target_function": target_function,
        "ast": ast_info,
        "references": refs,
        "imported_symbols": imported_syms,
        "ecosystem": eco,
        "git_recent": git_recent,
        "uribus": uribus_ctx,
        "evidence_gaps": gaps,
        "recommended_mode": recommended_mode,
    }


def render_rich_agent_brief(
    code: str,
    ctx: dict[str, Any],
    *,
    hotspots: list[str] | None = None,
    invariants: list[str] | None = None,
    force_triz: bool = False,
    style: str = "verbose",
) -> str:
    """Render a combined Most TRIZ + Project Reality + Ecosystem + UriBus brief."""
    if style not in ("verbose", "lean"):
        raise ValueError(f"style must be 'verbose' or 'lean', got {style!r}")
    t_info = (ctx.get("ast") or {}).get("target") or {}
    t_cc = int(t_info.get("complexity_ast") or 0)
    cb_streak = int(((ctx.get("uribus") or {}).get("circuit_breaker") or {}).get("total_zero_progress_streak") or 0)
    mode = "triz_rich_context" if force_triz else select_guidance_mode(t_cc, cb_streak=cb_streak, signal_category="code_refactor")

    target_label = f"{ctx['rel_file']}::{ctx['target_function']}"
    auto_hotspots = list(hotspots or [])
    if not auto_hotspots:
        ast_funcs = (ctx.get("ast") or {}).get("functions") or []
        if ast_funcs:
            limit = 4 if style == "lean" else 6
            top_s = ", ".join(
                f"`{f['name']}` L{f['lineno']}-L{f['endline']}: ast_CC={f['complexity_ast']}"
                for f in ast_funcs[:limit]
            )
            auto_hotspots.append(f"`{ctx['rel_file']}` (LOC={(ctx.get('ast') or {}).get('loc')}): {top_s}")

    sections: list[str] = []
    if mode == "triz_rich_context":
        sections.append(
            triz_standard.render_agent_brief(
                code,
                target=target_label,
                hotspots=auto_hotspots or None,
                invariants=invariants,
                style=style,
            )
        )
    else:
        sections.append(f"## Project Reality Facts (`{target_label}` · Mode: `facts_only` · Authority: `ADVISORY`)")
        for h in auto_hotspots:
            sections.append(f"- **Hotspot:** {h}")
        for inv in (invariants or []):
            sections.append(f"- **Invariant:** {inv}")

    refs = ctx.get("references") or {}
    callees = (ctx.get("ast") or {}).get("callees") or []
    callers = refs.get("external_callers") or []
    d_tests = refs.get("direct_symbol_tests") or []
    m_tests = refs.get("module_level_tests") or []
    imported = ctx.get("imported_symbols") or []
    eco = ctx.get("ecosystem") or {}
    git_recent = ctx.get("git_recent") or []
    uribus = ctx.get("uribus") or {}
    gaps = ctx.get("evidence_gaps") or []

    if style == "lean":
        if imported:
            sections.append(f"- **Re-export / Monkeypatch Contract (keep importable from `{ctx['rel_file']}`):** {', '.join(imported[:15])}")
        if callers:
            sections.append(f"- **External Callers:** {', '.join(callers[:6])}")
        if d_tests or m_tests:
            sections.append(f"- **Covering Tests:** {', '.join((d_tests + m_tests)[:6])}")
        if callees:
            sections.append(f"- **Callees:** {', '.join(callees[:10])}")
        cb = uribus.get("circuit_breaker") or {}
        if uribus.get("available") and (cb.get("tripped") or int(uribus.get("repo_failures_24h") or 0) > 0):
            sections.append(f"- **UriBus Warning:** repo_failures_24h={uribus.get('repo_failures_24h', 0)}, cb_tripped={cb.get('tripped', False)}")
        return "\n".join(sections)

    sections.append("## Ecosystem & Execution Context (`triz_context` · `$0` static/telemetry)")
    sections.append(f"- **Callees inside `{ctx['target_function']}`:** {', '.join(callees) if callees else '(none)'}")
    sections.append(f"- **External Callers in repo:** {', '.join(callers) if callers else '(none in src — local entrypoint or CLI)'}")
    if imported:
        sections.append(f"- **Re-export / Monkeypatch Symbols:** {', '.join(imported[:15])}")
    sections.append(
        f"- **Covering Tests:** direct={', '.join(d_tests) if d_tests else '(none)'}; "
        f"module={', '.join(m_tests) if m_tests else '(none)'}"
    )
    if gaps:
        sections.append(f"- **Evidence Gaps:** {', '.join(gaps)}")
    if git_recent:
        sections.append("- **Recent File History (`git log -n 5`):** " + " | ".join(git_recent[:5]))
    if uribus.get("available"):
        cb = uribus.get("circuit_breaker") or {}
        sections.append(
            f"- **UriBus Telemetry:** cb_tripped={cb.get('tripped', False)}, "
            f"streak={cb.get('total_zero_progress_streak', 0)}, "
            f"repo_failures_24h={uribus.get('repo_failures_24h', 0)}, "
            f"fleet_failures_24h={uribus.get('fleet_failures_24h', 0)}"
        )
    if eco.get("markers"):
        sections.append(f"- **Ecosystem Contracts:** {', '.join(eco['markers'])}")
    return "\n".join(sections)


def _read_json_safe(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _probe_systemd_units(units: tuple[str, ...] = _AUTONOMY_UNITS) -> dict[str, Any]:
    statuses: dict[str, dict[str, str]] = {}
    failed: list[str] = []
    healthy: list[str] = []
    for unit in units:
        try:
            res = subprocess.run(
                ["systemctl", "--user", "show", unit, "-p", "Result,ExecMainStatus,ActiveState"],
                capture_output=True, text=True, timeout=3.0, check=False,
            )
            if res.returncode != 0:
                continue
            kv: dict[str, str] = {}
            for line in res.stdout.splitlines():
                if "=" in line:
                    k, v = line.split("=", 1)
                    kv[k.strip()] = v.strip()
            statuses[unit] = kv
            if kv.get("Result") == "success" and kv.get("ExecMainStatus") in ("0", ""):
                healthy.append(unit)
            else:
                failed.append(unit)
        except (OSError, subprocess.TimeoutExpired):
            continue
    return {
        "checked": len(statuses),
        "healthy_count": len(healthy),
        "failed_count": len(failed),
        "failed_units": failed,
        "units": statuses,
    }


def _summarize_ab_results(analysis_dir: Path) -> dict[str, Any]:
    if not analysis_dir.is_dir():
        return {"suites": [], "total_tasks": 0, "total_runs": 0}
    suites: list[dict[str, Any]] = []
    seen_tasks: set[str] = set()
    total_runs = 0
    base_fixed = base_runs = triz_fixed = triz_runs = smuggled_total = 0
    base_cost = triz_cost = 0.0

    for res_path in sorted(analysis_dir.glob("ab-*/results.json")):
        data = _read_json_safe(res_path)
        records = data.get("records") or []
        if not records:
            continue
        suite_name = res_path.parent.name
        tasks = data.get("tasks") or []
        seen_tasks.update(tasks)
        total_runs += len(records)
        arms = data.get("arms") or {}
        b = arms.get("baseline") or {}
        t = (
            arms.get("triz_rich_context")
            or arms.get("triz_with_hotspots")
            or arms.get("triz_v1_verbose")
            or arms.get("triz_v2_lean")
            or {}
        )
        base_runs += int(b.get("runs") or 0)
        base_fixed += int(b.get("fixed") or 0)
        base_cost += float(b.get("total_cost_usd") or 0.0)
        triz_runs += int(t.get("runs") or 0)
        triz_fixed += int(t.get("fixed") or 0)
        triz_cost += float(t.get("total_cost_usd") or 0.0)
        smuggled_total += sum(int(r.get("smuggled_count") or 0) for r in records)
        suites.append({
            "suite": suite_name,
            "tasks": len(tasks),
            "runs": len(records),
            "baseline_fixed": f"{b.get('fixed', 0)}/{b.get('runs', 0)}",
            "triz_fixed": f"{t.get('fixed', 0)}/{t.get('runs', 0)}",
        })

    cost_delta_pct = round(100.0 * (triz_cost - base_cost) / base_cost, 1) if base_cost > 0 else 0.0
    return {
        "suites": suites,
        "total_tasks": len(seen_tasks),
        "total_runs": total_runs,
        "paired_baseline": {"fixed": base_fixed, "runs": base_runs, "cost_usd": round(base_cost, 6)},
        "paired_triz": {"fixed": triz_fixed, "runs": triz_runs, "cost_usd": round(triz_cost, 6)},
        "smuggled_total": smuggled_total,
        "triz_vs_baseline_cost_delta_pct": cost_delta_pct,
    }


def audit_autonomy_readiness(
    *,
    uribus_base: str = triz_standard.DEFAULT_URIBUS_BASE,
    sqlite_path: Path = Path("/home/tom/.local/state/subactor/willman-observation-autonomy/controller/autonomy.sqlite"),
    auto_resume_state: Path = Path("/home/tom/github/uri-pot/uritask/.subactor/recovery/cotutorial/tellmesh-auto-resume-state.json"),
    deferrals_path: Path = Path("/home/tom/.local/state/subactor-coding-agent/project_path_deferrals.json"),
    wellman_registry: Path = Path("/home/tom/github/wellmanifest/wellman/src/wellman/registry.py"),
    uribus_trigger_path: Path = Path("/home/tom/github/uri-pot/uritask/bench/uribus_trigger.py"),
    analysis_dir: Path | None = None,
    include_uribus: bool = True,
    check_systemd: bool = True,
) -> dict[str, Any]:
    """Measure 6-stage operational readiness for autonomous execution with wellmanifest/triz."""
    # Stage 1: Signal Detection (SQLite + UriBus)
    sqlite_audit: dict[str, Any] = {"available": False}
    if Path(sqlite_path).is_file():
        try:
            res_sq = triz_standard.audit_autonomy_sqlite(Path(sqlite_path))
            sqlite_audit = {
                "available": True,
                "total": res_sq["total"],
                "mapped_count": res_sq["mapped_count"],
                "coverage_pct": res_sq["coverage_pct"],
                "by_state": res_sq["by_state"],
                "by_canonical_code": res_sq["by_canonical_code"],
            }
        except (OSError, sqlite3.Error, ValueError) as exc:
            sqlite_audit = {"available": False, "error": str(exc)}

    uribus_audit: dict[str, Any] = {"available": False}
    if include_uribus:
        try:
            res_ub = triz_standard.audit_uribus_blockers(base=uribus_base, timeout=5.0)
            uribus_audit = {
                "available": True,
                "handlers_count": res_ub["handlers_count"],
                "total_failed": res_ub["total_failed"],
                "plan_to_log_conversion_rate": (res_ub.get("plan_to_log") or {}).get("conversion_rate"),
                "failure_class_coverage_pct": res_ub["failure_class_audit"]["coverage_pct"],
                "reason_code_coverage_pct": res_ub["reason_code_audit"]["coverage_pct"],
            }
        except (OSError, ValueError, urllib.error.URLError) as exc:
            uribus_audit = {"available": False, "error": str(exc)}

    # Stage 2: Context Enrichment
    bridge = triz_standard.load_failure_bridge()
    bridge_count = len(bridge.get("signals") or {})

    # Stage 3: Intake & Admission
    deferrals = _read_json_safe(Path(deferrals_path))
    deferrals_count = int(deferrals.get("count") or len(deferrals.get("ticket_ids") or []))
    trigger_wired = False
    if Path(uribus_trigger_path).is_file():
        try:
            trigger_wired = "triz" in Path(uribus_trigger_path).read_text(encoding="utf-8", errors="ignore").lower()
        except OSError:
            trigger_wired = False
    awaiting_rule = int((sqlite_audit.get("by_state") or {}).get("awaiting_rule") or 0)

    # Stage 4: Execution & Verification (A/B Evidence)
    ab_summary = _summarize_ab_results(analysis_dir or (triz_standard.PACKAGE_ROOT / "docs" / "analysis"))

    # Stage 5: Privileged Ops / TellMesh Auto-Resume
    ar_data = _read_json_safe(Path(auto_resume_state))
    completed_grants = len(ar_data.get("completed") or {})
    failed_attempts = ar_data.get("failed_attempts") or {}
    tripped_cbs = [k for k, v in failed_attempts.items() if isinstance(v, dict) and v.get("tripped")]

    # Stage 6: Governance & Publication
    reg_text = Path(wellman_registry).read_text(encoding="utf-8", errors="ignore") if Path(wellman_registry).is_file() else ""
    triz_registered = "triz" in reg_text.lower()
    uribus_registered = "uribus" in reg_text.lower()
    systemd_info = _probe_systemd_units() if check_systemd else {"checked": 0, "healthy_count": 0, "failed_count": 0, "failed_units": []}
    gov_lock_exists = (triz_standard.PACKAGE_ROOT / ".governance" / "manifest.lock.json").is_file()

    stages = {
        "stage_1_signal_detection": "AUTONOMOUS" if sqlite_audit.get("coverage_pct") == 100.0 and (not include_uribus or uribus_audit.get("available")) else "PARTIAL",
        "stage_2_context_enrichment": "AUTONOMOUS" if bridge_count >= 37 else "PARTIAL",
        "stage_3_intake_and_admission": "PARTIAL_BLOCKED" if (not trigger_wired or awaiting_rule > 0 or deferrals_count > 0) else "AUTONOMOUS",
        "stage_4_execution_and_verification": "AUTONOMOUS" if ab_summary["paired_triz"]["runs"] > 0 and ab_summary["paired_triz"]["fixed"] == ab_summary["paired_triz"]["runs"] else "PARTIAL",
        "stage_5_privileged_ops_tellmesh": "SEMI_AUTONOMOUS" if completed_grants > 0 else "MANUAL_GATE",
        "stage_6_governance_and_publication": "GOVERNED_EXTERNAL" if (not triz_registered or not gov_lock_exists or systemd_info.get("failed_count", 0) > 0) else "AUTONOMOUS",
    }

    gaps: list[str] = []
    if not trigger_wired:
        gaps.append("uribus_trigger_not_yet_calling_triz_standard")
    if awaiting_rule > 0:
        gaps.append(f"willman_awaiting_rule_backlog:{awaiting_rule}")
    if deferrals_count > 0:
        gaps.append(f"coding_agent_project_path_deferrals:{deferrals_count}")
    if tripped_cbs:
        gaps.append(f"tellmesh_tripped_circuit_breakers:{len(tripped_cbs)}")
    if not triz_registered:
        gaps.append("wellmanifest_triz_not_in_wellman_registry")
    if not gov_lock_exists:
        gaps.append("missing_governance_manifest_lock_in_triz")
    if systemd_info.get("failed_count", 0) > 0:
        gaps.append(f"failed_autonomy_units:{','.join(systemd_info['failed_units'])}")

    return {
        "schema": READINESS_SCHEMA,
        "authority": "ADVISORY",
        "stages": stages,
        "stage_details": {
            "stage_1_signal_detection": {"sqlite": sqlite_audit, "uribus": uribus_audit},
            "stage_2_context_enrichment": {"failure_bridge_rules": bridge_count, "zero_llm_enricher": True},
            "stage_3_intake_and_admission": {"uribus_trigger_wired_triz": trigger_wired, "awaiting_rule_count": awaiting_rule, "coding_agent_deferrals": deferrals_count},
            "stage_4_execution_and_verification": ab_summary,
            "stage_5_privileged_ops_tellmesh": {"completed_grants": completed_grants, "tripped_circuit_breakers": tripped_cbs, "failed_attempt_keys": sorted(failed_attempts.keys())},
            "stage_6_governance_and_publication": {"triz_registered_in_wellman": triz_registered, "uribus_registered_in_wellman": uribus_registered, "triz_gov_lock_exists": gov_lock_exists, "systemd": systemd_info},
        },
        "remaining_gaps": gaps,
    }
