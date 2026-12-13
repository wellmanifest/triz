"""Stdlib-only zero-LLM contextual enricher for wellmanifest/triz.

Gathers AST complexity and callees, cross-file callers, test coverage maps,
recent git history, ecosystem contract markers (semcod/*, autogrammar/*),
and live UriBus negative-memory telemetry without invoking an LLM.
"""
from __future__ import annotations

import ast
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any
import urllib.error

import triz_standard

CONTEXT_SCHEMA = "wellmanifest.triz/rich-context/v1"
_SKIP_DIRS = frozenset({
    ".git", ".worktrees", ".venv", "venv", "__pycache__", "node_modules",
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
    for path in sorted(repo_path.rglob(f"*{suffix}" if suffix else "*")):
        if any(part in _SKIP_DIRS for part in path.parts):
            continue
        if path.is_file():
            found.append(path)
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
) -> str:
    """Render a combined Most TRIZ + Project Reality + Ecosystem + UriBus brief."""
    t_info = (ctx.get("ast") or {}).get("target") or {}
    t_cc = int(t_info.get("complexity_ast") or 0)
    cb_streak = int(((ctx.get("uribus") or {}).get("circuit_breaker") or {}).get("total_zero_progress_streak") or 0)
    mode = "triz_rich_context" if force_triz else select_guidance_mode(t_cc, cb_streak=cb_streak, signal_category="code_refactor")

    target_label = f"{ctx['rel_file']}::{ctx['target_function']}"
    auto_hotspots = list(hotspots or [])
    if not auto_hotspots:
        ast_funcs = (ctx.get("ast") or {}).get("functions") or []
        if ast_funcs:
            top_s = ", ".join(
                f"`{f['name']}` L{f['lineno']}-L{f['endline']}: ast_CC={f['complexity_ast']}"
                for f in ast_funcs[:6]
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
    eco = ctx.get("ecosystem") or {}
    git_recent = ctx.get("git_recent") or []
    uribus = ctx.get("uribus") or {}
    gaps = ctx.get("evidence_gaps") or []

    sections.append("## Ecosystem & Execution Context (`triz_context` · `$0` static/telemetry)")
    sections.append(f"- **Callees inside `{ctx['target_function']}`:** {', '.join(callees) if callees else '(none)'}")
    sections.append(f"- **External Callers in repo:** {', '.join(callers) if callers else '(none in src — local entrypoint or CLI)'}")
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
