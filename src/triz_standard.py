"""Stdlib-only reference engine, validator and CLI for wellmanifest/triz."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
from typing import Any
import urllib.error
import urllib.parse
import urllib.request
import uuid

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PACKAGE_ROOT / "data"

CASE_SCHEMA = "wellmanifest.triz/case/v1"
CATALOG_SCHEMA = "wellmanifest.triz/pilot-catalog/v1"
FAILURE_BRIDGE_SCHEMA = "wellmanifest.triz/failure-bridge/v1"
SIGNAL_BRIDGE_RESULT_SCHEMA = "wellmanifest.triz/signal-bridge/v1"
AUDIT_RESULT_SCHEMA = "wellmanifest.triz/signal-audit/v1"
URIBUS_AUDIT_SCHEMA = "wellmanifest.triz/uribus-audit/v1"
DEFAULT_URIBUS_BASE = "http://127.0.0.1:18799"
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})
_TARGET_URN_RE = re.compile(r"^urn:[a-z][a-z0-9-]*:[a-z][a-z0-9-]*:[A-Za-z0-9._:-]+$")
_PR_PREFIX_RE = re.compile(r"^pr-\d+:", re.IGNORECASE)
CASE_ID_RE = re.compile(r"^triz-[a-z0-9-]+$")
DOMAINS = {"textbook", "maskservice", "autonomy", "governance", "ux"}
TRACKS = {"textbook", "maskservice", "autonomy"}
CONTRADICTION_TYPES = {"technical", "physical", "hybrid"}
DISPOSITIONS = {"applied", "adapted", "rejected"}
CASE_STATUSES = {"verified", "proposed", "reference"}
SEPARATION_DIMENSIONS = (
    "in_time",
    "in_space",
    "upon_condition",
    "between_whole_and_parts",
)


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_parameters() -> dict[int, dict[str, Any]]:
    payload = _read_json(DATA_DIR / "parameters_39.json")
    return {int(entry["id"]): entry for entry in payload.get("parameters", [])}


@lru_cache(maxsize=1)
def load_principles() -> dict[int, dict[str, Any]]:
    payload = _read_json(DATA_DIR / "principles_40.json")
    return {int(entry["id"]): entry for entry in payload.get("principles", [])}


@lru_cache(maxsize=1)
def load_matrix() -> dict[str, Any]:
    return _read_json(DATA_DIR / "contradiction_matrix.json")


@lru_cache(maxsize=1)
def load_failure_bridge() -> dict[str, Any]:
    return _read_json(DATA_DIR / "failure_bridge.json")


def _finding(code: str, message: str, path: str = "$") -> dict[str, str]:
    return {"code": code, "message": message, "path": path}


def lookup_contradiction(improving: int, worsening: int) -> dict[str, Any]:
    """Resolve (improving, worsening) across the Altshuller contradiction matrix."""
    params = load_parameters()
    principles = load_principles()
    matrix = load_matrix()
    if improving not in params:
        raise ValueError(f"improving parameter must be 1..39, got {improving!r}")
    if worsening not in params:
        raise ValueError(f"worsening parameter must be 1..39, got {worsening!r}")
    if improving == worsening:
        raise ValueError("improving and worsening parameters must differ")

    key = f"{improving}:{worsening}"
    cells: dict[str, list[int]] = matrix.get("cells", {})
    found = key in cells
    raw_ids = list(cells.get(key, []))
    resolved = [principles[pid] for pid in raw_ids if pid in principles]

    result: dict[str, Any] = {
        "schema": "wellmanifest.triz/lookup/v1",
        "key": key,
        "edition": matrix.get("edition"),
        "improving": params[improving],
        "worsening": params[worsening],
        "found_in_matrix": found,
        "principle_ids": raw_ids,
        "principles": resolved,
        "authority": "ADVISORY",
    }
    if not found:
        result["suggested_separations"] = list(SEPARATION_DIMENSIONS)
    return result


def recommend_separation(dimension: str) -> dict[str, Any]:
    """Return physical contradiction separation rules and mapped principles."""
    matrix = load_matrix()
    separations = matrix.get("physical_separations", {})
    if dimension not in separations:
        raise ValueError(
            f"unknown separation dimension {dimension!r}; expected one of {SEPARATION_DIMENSIONS}"
        )
    principles = load_principles()
    entry = dict(separations[dimension])
    ids = [int(pid) for pid in entry.get("recommended_principles", [])]
    return {
        "schema": "wellmanifest.triz/separation/v1",
        "dimension": dimension,
        **entry,
        "principles": [principles[pid] for pid in ids if pid in principles],
        "authority": "ADVISORY",
    }


def _non_blank_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_int_id(value: Any, low: int, high: int) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and low <= value <= high


def _validate_contradiction(
    contradiction: Any,
    findings: list[dict[str, str]],
) -> tuple[int | None, int | None]:
    if not isinstance(contradiction, dict):
        findings.append(_finding("TRIZ-SCHEMA-001", "contradiction must be an object", "$.contradiction"))
        return None, None

    ctype = contradiction.get("type")
    if ctype not in CONTRADICTION_TYPES:
        findings.append(_finding("TRIZ-BRIDGE-001", f"Invalid contradiction type {ctype!r}", "$.contradiction.type"))
    if not _non_blank_str(contradiction.get("statement")):
        findings.append(_finding("TRIZ-BRIDGE-001", "contradiction.statement must be non-blank", "$.contradiction.statement"))

    imp = contradiction.get("improving_parameter")
    wrs = contradiction.get("worsening_parameter")
    if not _is_int_id(imp, 1, 39):
        findings.append(_finding("TRIZ-BRIDGE-001", "improving_parameter must be integer 1..39", "$.contradiction.improving_parameter"))
        imp = None
    if not _is_int_id(wrs, 1, 39):
        findings.append(_finding("TRIZ-BRIDGE-001", "worsening_parameter must be integer 1..39", "$.contradiction.worsening_parameter"))
        wrs = None
    if imp is not None and wrs is not None and imp == wrs:
        findings.append(_finding("TRIZ-BRIDGE-001", "improving_parameter and worsening_parameter must differ", "$.contradiction"))

    sep = contradiction.get("physical_separation")
    if ctype in ("physical", "hybrid") and sep not in SEPARATION_DIMENSIONS:
        findings.append(
            _finding(
                "TRIZ-BRIDGE-001",
                f"physical/hybrid contradiction requires physical_separation in {SEPARATION_DIMENSIONS}",
                "$.contradiction.physical_separation",
            )
        )
    elif sep is not None and sep not in SEPARATION_DIMENSIONS:
        findings.append(
            _finding(
                "TRIZ-BRIDGE-001",
                f"Invalid physical_separation {sep!r}",
                "$.contradiction.physical_separation",
            )
        )
    return imp, wrs


def _validate_matrix_and_principles(
    document: dict[str, Any],
    imp: int | None,
    wrs: int | None,
    findings: list[dict[str, str]],
) -> None:
    matrix_cells: dict[str, list[int]] = load_matrix().get("cells", {})
    lookup = document.get("matrix_lookup")
    if not isinstance(lookup, dict):
        findings.append(_finding("TRIZ-SCHEMA-001", "matrix_lookup must be an object", "$.matrix_lookup"))
        return

    found_flag = lookup.get("found_in_matrix")
    listed = lookup.get("principles")
    if not isinstance(found_flag, bool) or not isinstance(listed, list):
        findings.append(_finding("TRIZ-MATRIX-001", "matrix_lookup requires bool found_in_matrix and list principles", "$.matrix_lookup"))
        return
    if any(not _is_int_id(pid, 1, 40) for pid in listed):
        findings.append(_finding("TRIZ-MATRIX-001", "matrix_lookup.principles must contain integers 1..40", "$.matrix_lookup.principles"))

    if imp is not None and wrs is not None:
        key = f"{imp}:{wrs}"
        if key in matrix_cells:
            expected = list(matrix_cells[key])
            if found_flag is not True or listed != expected:
                findings.append(
                    _finding(
                        "TRIZ-MATRIX-001",
                        f"matrix_lookup for {key} must have found_in_matrix=true and exact patent-frequency order {expected}",
                        "$.matrix_lookup.principles",
                    )
                )

    evals = document.get("principle_evaluations")
    if not isinstance(evals, list) or not evals:
        findings.append(_finding("TRIZ-RATIONALE-001", "principle_evaluations must be a non-empty list", "$.principle_evaluations"))
        return

    evaluated_ids: list[int] = []
    applied_or_adapted: set[int] = set()
    for idx, item in enumerate(evals):
        p_path = f"$.principle_evaluations[{idx}]"
        if not isinstance(item, dict):
            findings.append(_finding("TRIZ-RATIONALE-001", "evaluation entry must be an object", p_path))
            continue
        pid = item.get("principle_id")
        disp = item.get("disposition")
        if not _is_int_id(pid, 1, 40):
            findings.append(_finding("TRIZ-RATIONALE-001", "principle_id must be integer 1..40", f"{p_path}.principle_id"))
        else:
            evaluated_ids.append(pid)
            if disp in ("applied", "adapted"):
                applied_or_adapted.add(pid)
        if disp not in DISPOSITIONS:
            findings.append(_finding("TRIZ-RATIONALE-001", f"Invalid disposition {disp!r}", f"{p_path}.disposition"))
        if not _non_blank_str(item.get("rationale")):
            findings.append(_finding("TRIZ-RATIONALE-001", "rationale must be non-blank", f"{p_path}.rationale"))

    if len(evaluated_ids) != len(set(evaluated_ids)):
        findings.append(_finding("TRIZ-RATIONALE-001", "duplicate principle_id in principle_evaluations", "$.principle_evaluations"))

    missing_matrix = [pid for pid in listed if _is_int_id(pid, 1, 40) and pid not in evaluated_ids]
    if missing_matrix:
        findings.append(
            _finding(
                "TRIZ-RATIONALE-001",
                f"Every matrix principle must be accounted for in principle_evaluations; missing {missing_matrix}",
                "$.principle_evaluations",
            )
        )

    solution = document.get("selected_solution")
    if isinstance(solution, dict):
        sol_pids = solution.get("applied_principles")
        if not isinstance(sol_pids, list) or not sol_pids:
            findings.append(_finding("TRIZ-VERIFY-001", "selected_solution.applied_principles must be non-empty", "$.selected_solution.applied_principles"))
        elif any(not _is_int_id(pid, 1, 40) or pid not in applied_or_adapted for pid in sol_pids):
            findings.append(
                _finding(
                    "TRIZ-RATIONALE-001",
                    "Every selected_solution.applied_principles ID must be evaluated as applied or adapted",
                    "$.selected_solution.applied_principles",
                )
            )


def validate_case(document: Any) -> list[dict[str, str]]:
    """Fail-closed validation of a wellmanifest.triz/case/v1 document."""
    findings: list[dict[str, str]] = []
    if not isinstance(document, dict):
        return [_finding("TRIZ-SCHEMA-001", "Case document must be a JSON object")]

    required_keys = (
        "schema",
        "id",
        "title",
        "domain",
        "repository",
        "authority",
        "specific_problem",
        "contradiction",
        "ifr",
        "resources",
        "matrix_lookup",
        "principle_evaluations",
        "selected_solution",
        "verification",
        "status",
    )
    for key in required_keys:
        if key not in document:
            findings.append(_finding("TRIZ-SCHEMA-001", f"Missing required field {key!r}", f"$.{key}"))

    if document.get("schema") != CASE_SCHEMA:
        findings.append(_finding("TRIZ-SCHEMA-001", f"schema must equal {CASE_SCHEMA!r}", "$.schema"))
    case_id = document.get("id")
    if not isinstance(case_id, str) or CASE_ID_RE.fullmatch(case_id) is None:
        findings.append(_finding("TRIZ-SCHEMA-001", "id must match ^triz-[a-z0-9-]+$", "$.id"))
    if not _non_blank_str(document.get("title")):
        findings.append(_finding("TRIZ-SCHEMA-001", "title must be non-blank", "$.title"))
    if document.get("domain") not in DOMAINS:
        findings.append(_finding("TRIZ-SCHEMA-001", f"domain must be one of {sorted(DOMAINS)}", "$.domain"))
    if not _non_blank_str(document.get("repository")):
        findings.append(_finding("TRIZ-SCHEMA-001", "repository must be non-blank", "$.repository"))
    if not _non_blank_str(document.get("specific_problem")):
        findings.append(_finding("TRIZ-SCHEMA-001", "specific_problem must be non-blank", "$.specific_problem"))
    if document.get("status") not in CASE_STATUSES:
        findings.append(_finding("TRIZ-SCHEMA-001", f"status must be one of {sorted(CASE_STATUSES)}", "$.status"))

    if document.get("authority") != "ADVISORY":
        findings.append(_finding("TRIZ-AUTH-001", "authority must be 'ADVISORY' (TRIZ never grants execution/merge authority)", "$.authority"))

    if not _non_blank_str(document.get("ifr")):
        findings.append(_finding("TRIZ-IFR-001", "ifr (Ideal Final Result) must be non-blank", "$.ifr"))
    resources = document.get("resources")
    if not isinstance(resources, list) or not resources or any(not _non_blank_str(r) for r in resources):
        findings.append(_finding("TRIZ-IFR-001", "resources must be a non-empty list of non-blank strings", "$.resources"))

    imp, wrs = _validate_contradiction(document.get("contradiction"), findings)
    _validate_matrix_and_principles(document, imp, wrs, findings)

    solution = document.get("selected_solution")
    if not isinstance(solution, dict) or not _non_blank_str(solution.get("summary")):
        findings.append(_finding("TRIZ-VERIFY-001", "selected_solution.summary must be non-blank", "$.selected_solution.summary"))
    elif not isinstance(solution.get("artifacts"), list):
        findings.append(_finding("TRIZ-VERIFY-001", "selected_solution.artifacts must be a list", "$.selected_solution.artifacts"))

    verification = document.get("verification")
    if not isinstance(verification, dict):
        findings.append(_finding("TRIZ-VERIFY-001", "verification must be an object", "$.verification"))
    else:
        if verification.get("grants_authority") is not False:
            findings.append(_finding("TRIZ-AUTH-001", "verification.grants_authority must be false", "$.verification.grants_authority"))
        commands = verification.get("commands")
        metrics = verification.get("metrics")
        has_cmds = isinstance(commands, list) and len(commands) > 0 and all(_non_blank_str(c) for c in commands)
        has_metrics = isinstance(metrics, dict) and len(metrics) > 0
        if not has_cmds and not has_metrics:
            findings.append(_finding("TRIZ-VERIFY-001", "verification must include non-empty commands or metrics", "$.verification"))

    return findings


def validate_catalog(document: Any, base_dir: Path | None = None) -> list[dict[str, str]]:
    """Validate a wellmanifest.triz/pilot-catalog/v1 file and every referenced case."""
    findings: list[dict[str, str]] = []
    if not isinstance(document, dict):
        return [_finding("TRIZ-SCHEMA-001", "Catalog must be a JSON object")]
    if document.get("schema") != CATALOG_SCHEMA:
        findings.append(_finding("TRIZ-SCHEMA-001", f"schema must equal {CATALOG_SCHEMA!r}", "$.schema"))
    if document.get("authority") != "ADVISORY":
        findings.append(_finding("TRIZ-AUTH-001", "catalog authority must be 'ADVISORY'", "$.authority"))

    cases = document.get("cases")
    if not isinstance(cases, list) or not cases:
        findings.append(_finding("TRIZ-SCHEMA-001", "cases must be a non-empty list", "$.cases"))
        return findings

    root = base_dir if base_dir is not None else PACKAGE_ROOT
    seen_ids: set[str] = set()
    for idx, entry in enumerate(cases):
        e_path = f"$.cases[{idx}]"
        if not isinstance(entry, dict):
            findings.append(_finding("TRIZ-SCHEMA-001", "catalog entry must be an object", e_path))
            continue
        cid = entry.get("id")
        if cid in seen_ids:
            findings.append(_finding("TRIZ-SCHEMA-001", f"duplicate catalog id {cid!r}", f"{e_path}.id"))
        seen_ids.add(str(cid))
        if entry.get("track") not in TRACKS:
            findings.append(_finding("TRIZ-SCHEMA-001", f"invalid track {entry.get('track')!r}", f"{e_path}.track"))
        rel = entry.get("case_path")
        if not _non_blank_str(rel):
            findings.append(_finding("TRIZ-SCHEMA-001", "case_path must be non-blank", f"{e_path}.case_path"))
            continue
        target = (root / rel).resolve()
        if not target.is_file():
            findings.append(_finding("TRIZ-SCHEMA-001", f"referenced case file not found: {rel}", f"{e_path}.case_path"))
            continue
        case_doc = _read_json(target)
        if case_doc.get("id") != cid:
            findings.append(_finding("TRIZ-SCHEMA-001", f"catalog id {cid!r} != case id {case_doc.get('id')!r}", f"{e_path}.id"))
        for f in validate_case(case_doc):
            findings.append(_finding(f["code"], f"[{cid}] {f['message']}", f"{rel}:{f['path']}"))
    return findings


def render_markdown(case_doc: dict[str, Any]) -> str:
    """Render a Most TRIZ bridge Markdown summary with a Mermaid diagram."""
    params = load_parameters()
    principles = load_principles()
    c = case_doc["contradiction"]
    imp = params[int(c["improving_parameter"])]
    wrs = params[int(c["worsening_parameter"])]
    mat_ids = case_doc["matrix_lookup"]["principles"]
    mat_labels = ", ".join(f"#{pid} {principles[pid]['name_pl']}" for pid in mat_ids if pid in principles) or "brak w podzbiorze"
    app_labels = ", ".join(
        f"#{pid} {principles[pid]['name_pl']}"
        for pid in case_doc["selected_solution"]["applied_principles"]
        if pid in principles
    )

    lines = [
        f"# {case_doc['title']} (`{case_doc['id']}`)",
        "",
        f"- **Repozytorium**: `{case_doc['repository']}` · **Domena**: `{case_doc['domain']}` · **Status**: `{case_doc['status']}` · **Authority**: `{case_doc['authority']}`",
        "",
        "## Most TRIZ",
        "",
        "```mermaid",
        "flowchart LR",
        f'    P["1. Problem konkretny ({case_doc["repository"]})"] --> C["2. Sprzecznosc: +#{imp["id"]} {imp["name_pl"]} vs -#{wrs["id"]} {wrs["name_pl"]}"]',
        f'    C --> M["3. Macierz TRIZ: {mat_ids}"]',
        f'    M --> S["4. Rozwiazanie: zasady {case_doc["selected_solution"]["applied_principles"]}"]',
        "```",
        "",
        f"- **Problem konkretny**: {case_doc['specific_problem']}",
        f"- **Sprzeczność ({c['type']})**: {c['statement']}",
        f"- **IFR (Idealny Wynik Końcowy)**: {case_doc['ifr']}",
        f"- **Macierz TRIZ (`{imp['id']}:{wrs['id']}`)**: {mat_labels}",
        f"- **Zastosowane zasady**: {app_labels}",
        f"- **Rozwiązanie**: {case_doc['selected_solution']['summary']}",
        "",
    ]
    return "\n".join(lines)


def export_planfile_draft(case_doc: dict[str, Any]) -> dict[str, Any]:
    """Export an advisory Planfile ticket draft (command argv + metadata) from a validated TRIZ case."""
    findings = validate_case(case_doc)
    if findings:
        raise ValueError(f"invalid TRIZ case: {findings[0]['code']}: {findings[0]['message']}")

    params = load_parameters()
    principles = load_principles()
    c = case_doc["contradiction"]
    imp = int(c["improving_parameter"])
    wrs = int(c["worsening_parameter"])
    priority = "high" if case_doc["status"] == "proposed" else "normal"
    labels = ["triz", f"triz:{imp}-{wrs}", str(case_doc["domain"])]

    mat_ids = list(case_doc["matrix_lookup"]["principles"])
    mat_text = ", ".join(f"#{pid} {principles[pid]['name_pl']}" for pid in mat_ids if pid in principles) or "none"
    app_ids = list(case_doc["selected_solution"]["applied_principles"])
    app_text = ", ".join(f"#{pid} {principles[pid]['name_pl']}" for pid in app_ids if pid in principles)
    ver_cmds = "\n".join(f"- `{cmd}`" for cmd in case_doc["verification"].get("commands", [])) or "- metrics only"

    description = "\n".join(
        [
            f"TRIZ Case: `{case_doc['id']}` · Repository: `{case_doc['repository']}` · Authority: `ADVISORY`",
            "",
            f"**Specific problem:** {case_doc['specific_problem']}",
            f"**Contradiction ({c['type']}):** +#{imp} {params[imp]['name_pl']} vs -#{wrs} {params[wrs]['name_pl']} — {c['statement']}",
            f"**IFR:** {case_doc['ifr']}",
            f"**Matrix principles (`{imp}:{wrs}`):** {mat_text}",
            f"**Applied principles:** {app_text}",
            f"**Selected solution:** {case_doc['selected_solution']['summary']}",
            "",
            "**Verification commands:**",
            ver_cmds,
        ]
    )

    title = str(case_doc["title"])
    command = [
        "planfile",
        "ticket",
        "create",
        title,
        "--priority",
        priority,
        "--label",
        "triz",
        "--label",
        f"triz:{imp}-{wrs}",
        "--description",
        description,
        "--no-sync",
    ]
    return {
        "schema": "wellmanifest.triz/planfile-draft/v1",
        "authority": "ADVISORY",
        "case_id": case_doc["id"],
        "repository": case_doc["repository"],
        "title": title,
        "priority": priority,
        "labels": labels,
        "description": description,
        "command": command,
    }


def _normalize_signal_key(value: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", value.strip().upper()).strip("_")


def list_signals(category: str | None = None) -> list[dict[str, Any]]:
    """Return canonical failure bridge entries, optionally filtered by category."""
    bridge = load_failure_bridge()
    signals: dict[str, Any] = bridge.get("signals", {})
    items: list[dict[str, Any]] = []
    for code, entry in signals.items():
        if category and entry.get("category") != category:
            continue
        items.append({
            "code": code,
            "category": entry["category"],
            "title": entry["title"],
            "improving_parameter": entry["improving_parameter"],
            "worsening_parameter": entry["worsening_parameter"],
            "separation_dimension": entry["separation_dimension"],
            "recommended_lane": entry["recommended_lane"],
            "remediation_ref": entry["remediation_ref"],
            "aliases": list(entry.get("aliases", [])),
            "related_pilots": list(entry.get("related_pilots", [])),
        })
    return items


def bridge_signal(code: str) -> dict[str, Any]:
    """Map an operational limit or failure code (or alias, incl. pr-NNN: prefixes) to Most TRIZ guidance."""
    if not isinstance(code, str) or not code.strip():
        raise ValueError("signal code must be a non-blank string")
    bridge = load_failure_bridge()
    signals: dict[str, Any] = bridge.get("signals", {})
    raw_stripped = code.strip()
    pr_stripped = _PR_PREFIX_RE.sub("", raw_stripped).strip()
    targets = [_normalize_signal_key(raw_stripped)]
    if pr_stripped and _normalize_signal_key(pr_stripped) != targets[0]:
        targets.append(_normalize_signal_key(pr_stripped))

    matched_code: str | None = None
    matched_via = "canonical"
    for norm_target in targets:
        for candidate in signals:
            if _normalize_signal_key(candidate) == norm_target:
                matched_code = candidate
                break
        if matched_code is not None:
            break
    if matched_code is None:
        for norm_target in targets:
            for candidate, entry in signals.items():
                for alias in entry.get("aliases", []):
                    if _normalize_signal_key(str(alias)) == norm_target:
                        matched_code = candidate
                        matched_via = "alias"
                        break
                if matched_code is not None:
                    break
            if matched_code is not None:
                break
    if matched_code is None:
        raise ValueError(f"unknown failure signal {code!r}")

    entry = signals[matched_code]
    matrix_lookup = lookup_contradiction(
        int(entry["improving_parameter"]),
        int(entry["worsening_parameter"]),
    )
    separation = recommend_separation(str(entry["separation_dimension"]))
    return {
        "schema": SIGNAL_BRIDGE_RESULT_SCHEMA,
        "code": matched_code,
        "input_code": code,
        "matched_via": matched_via,
        "aliases": list(entry.get("aliases", [])),
        "category": entry["category"],
        "title": entry["title"],
        "recommended_lane": entry["recommended_lane"],
        "remediation_ref": entry["remediation_ref"],
        "summary": entry["summary"],
        "related_pilots": list(entry.get("related_pilots", [])),
        "matrix_lookup": matrix_lookup,
        "physical_separation": separation,
        "authority": "ADVISORY",
    }


_CODE_PRINCIPLE_DIRECTIVES: dict[int, str] = {
    1: "Partition monolithic dispatch/stages into cohesive single-responsibility helpers or submodules.",
    2: "Extract cohesive helper modules so unrelated parsing/IO/formatting concerns live outside the facade.",
    3: "Give each helper/module one narrow responsibility and shallow early returns.",
    10: "Precompute lookup tables/dispatch maps rather than branching inline repeatedly.",
    11: "Guard invalid inputs, missing keys, and edge cases fail-closed before core mutation.",
    13: "Invert imperative if/elif chains into declarative lookup tables or data-driven handlers.",
    15: "Adjust module/function decomposition boundaries around natural data-flow seams.",
    17: "Separate facade/API signatures cleanly from internal execution implementations.",
    24: "Keep original module as a backward-compatible re-export facade for callers and monkeypatched tests.",
    26: "Keep pure transforms side-effect free so tests exercise them cleanly.",
    27: "Prefer pure value objects over mutable shared state between extracted helpers.",
    28: "Replace manual flag/state plumbing with structured dataclasses or typed dictionaries.",
    34: "Drop redundant legacy glue after safely migrating callers inside the facade.",
    35: "Parameterize differences (tables/configs/predicates) instead of duplicating conditional blocks.",
    38: "Batch independent pure checks uniformly without mixing concerns.",
    40: "Compose thin cohesive submodules under one stable package entrypoint.",
}

_SEPARATION_LEAN_EN: dict[str, str] = {
    "in_time": "Run expensive checks or slow I/O on demand rather than on every fast-path step.",
    "in_space": "Isolate responsibilities across dedicated modules, worktrees, or layers.",
    "upon_condition": "Switch behavior cleanly via explicit mode/dispatch conditions instead of overloaded branches.",
    "between_whole_and_parts": "Keep the original module as a thin stable facade while moving heavy logic into small parts (submodules/helpers).",
}


def render_agent_brief(
    code: str,
    *,
    target: str | None = None,
    hotspots: list[str] | None = None,
    invariants: list[str] | None = None,
    style: str = "verbose",
) -> str:
    """Render a zero-LLM Most TRIZ advisory brief ('verbose' or compact English 'lean')."""
    if style not in ("verbose", "lean"):
        raise ValueError(f"style must be 'verbose' or 'lean', got {style!r}")
    mapped = bridge_signal(code)
    lookup = mapped["matrix_lookup"]
    sep = mapped["physical_separation"]
    imp = lookup["improving"]
    wrs = lookup["worsening"]

    if style == "lean":
        sep_en = _SEPARATION_LEAN_EN.get(sep["dimension"], sep["name_en"])
        lines = [
            f"## TRIZ Guidance (`{mapped['code']}` · Authority: `ADVISORY`)",
            f"- **Contradiction (`{lookup['key']}`):** improve `#{imp['id']} {imp['name_en']}` without worsening `#{wrs['id']} {wrs['name_en']}`.",
            f"- **Separation (`{sep['dimension']}`):** {sep_en}",
        ]
        if target:
            lines.append(f"- **Target:** `{target}`")
        top_principles = lookup.get("principles", [])[:3]
        if top_principles:
            lines.append("- **Directives (patent-ranked):**")
            for p in top_principles:
                directive = _CODE_PRINCIPLE_DIRECTIVES.get(p["id"], p["name_en"])
                lines.append(f"  - `#{p['id']} {p['name_en']}`: {directive}")
        if hotspots:
            for hs in hotspots:
                lines.append(f"- **Hotspot:** {hs}")
        if invariants:
            for inv in invariants:
                lines.append(f"- **Invariant:** {inv}")
        return "\n".join(lines)

    lines = [
        f"## Most TRIZ Guidance (`{mapped['code']}` · Authority: `ADVISORY`)",
        f"- **Contradiction (`{lookup['key']}`):** improve `#{imp['id']} {imp['name_en']}` without worsening `#{wrs['id']} {wrs['name_en']}`.",
        f"- **IFR / Direction:** {mapped['summary']}",
        f"- **Physical Separation (`{sep['dimension']}` — {sep['name_en']}):** {sep['summary_pl']}",
    ]
    if target:
        lines.append(f"- **Target:** `{target}`")
    lines.append("- **Patent-Frequency Top Principles (consider in this exact order before editing):**")
    for p in lookup.get("principles", []):
        lines.append(f"  - `#{p['id']} {p['name_en']}`: {p['software_pattern']}")
    if hotspots:
        lines.append("- **Project Reality Hotspots:**")
        for hs in hotspots:
            lines.append(f"  - {hs}")
    if invariants:
        lines.append("- **Structural Invariants:**")
        for inv in invariants:
            lines.append(f"  - {inv}")
    lines.append(f"- **Recommended Autonomy Lane:** `{mapped['recommended_lane']}` (`{mapped['remediation_ref']}`)")
    return "\n".join(lines)


def audit_signal_stream(
    codes: list[str],
    *,
    states: list[str] | None = None,
) -> dict[str, Any]:
    """Compute Most TRIZ mapping coverage, lanes, contradictions, and top principles for a stream of signal codes."""
    mapped_count = 0
    unmapped_count = 0
    unmapped_codes: Counter[str] = Counter()
    by_canonical: Counter[str] = Counter()
    by_lane: Counter[str] = Counter()
    by_contradiction: Counter[str] = Counter()
    by_state: Counter[str] = Counter()
    principle_hits: Counter[str] = Counter()
    distinct_raw: set[str] = set()

    for idx, raw_code in enumerate(codes):
        code_str = str(raw_code or "").strip()
        if states and idx < len(states):
            by_state[str(states[idx] or "unknown")] += 1
        if not code_str:
            unmapped_count += 1
            unmapped_codes["<empty>"] += 1
            continue
        distinct_raw.add(code_str)
        try:
            res = bridge_signal(code_str)
        except ValueError:
            unmapped_count += 1
            unmapped_codes[code_str] += 1
            continue
        mapped_count += 1
        by_canonical[res["code"]] += 1
        by_lane[res["recommended_lane"]] += 1
        by_contradiction[res["matrix_lookup"]["key"]] += 1
        for p in res["matrix_lookup"].get("principles", []):
            principle_hits[f"#{p['id']} {p['name_en']}"] += 1

    total = mapped_count + unmapped_count
    coverage_pct = round(100.0 * mapped_count / total, 2) if total else 0.0
    return {
        "schema": AUDIT_RESULT_SCHEMA,
        "authority": "ADVISORY",
        "total": total,
        "distinct_raw_codes": len(distinct_raw),
        "mapped_count": mapped_count,
        "unmapped_count": unmapped_count,
        "coverage_pct": coverage_pct,
        "unmapped_codes": dict(unmapped_codes.most_common()),
        "by_canonical_code": dict(by_canonical.most_common()),
        "by_lane": dict(by_lane.most_common()),
        "by_contradiction": dict(by_contradiction.most_common()),
        "by_state": dict(by_state.most_common()),
        "top_principles": dict(principle_hits.most_common(10)),
    }


def audit_autonomy_sqlite(db_path: Path) -> dict[str, Any]:
    """Read an autonomy SQLite incidents table read-only and compute Most TRIZ signal coverage."""
    resolved = Path(db_path).expanduser().resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"SQLite file not found: {resolved}")
    codes: list[str] = []
    states: list[str] = []
    with sqlite3.connect(f"file:{resolved}?mode=ro", uri=True, timeout=5.0) as conn:
        rows = conn.execute("SELECT state, observation FROM incidents").fetchall()
    for state, obs_raw in rows:
        states.append(str(state or "unknown"))
        try:
            obs = json.loads(obs_raw) if isinstance(obs_raw, str) else {}
        except json.JSONDecodeError:
            obs = {}
        codes.append(str((obs or {}).get("code") or ""))
    report = audit_signal_stream(codes, states=states)
    report["db_path"] = str(resolved)
    return report


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> None:  # noqa: D401
        return None


def _validate_loopback_base(base: str) -> str:
    parsed = urllib.parse.urlsplit(base)
    if parsed.scheme != "http":
        raise ValueError(f"only loopback http:// UriBus base supported, got scheme={parsed.scheme!r}")
    if parsed.hostname not in _LOOPBACK_HOSTS:
        raise ValueError(f"non-loopback UriBus host rejected: {parsed.hostname!r}")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("UriBus base URL must not contain credentials, query, or fragment")
    if parsed.path not in ("", "/"):
        raise ValueError(f"UriBus base URL must not carry a sub-path: {parsed.path!r}")
    return base.rstrip("/")


def _http_json(
    url: str,
    *,
    method: str = "GET",
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 10.0,
) -> dict[str, Any]:
    data = None if body is None else json.dumps(body, allow_nan=False).encode("utf-8")
    req_headers = {"Accept": "application/json"}
    if body is not None:
        req_headers["Content-Type"] = "application/json"
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(req, timeout=timeout) as resp:
            raw = resp.read(4 * 1024 * 1024)
            obj = json.loads(raw.decode("utf-8"))
            if not isinstance(obj, dict):
                raise ValueError("UriBus returned non-object JSON")
            return obj
    except urllib.error.HTTPError as exc:
        err_body = exc.read(4096).decode("utf-8", errors="replace").strip()
        raise ValueError(f"UriBus HTTP {exc.code}: {err_body or exc.reason}") from exc


def call_uribus(
    uri: str,
    arguments: dict[str, Any],
    *,
    base: str = DEFAULT_URIBUS_BASE,
    principal: str = "service:triz",
    roles: str = "node,ops",
    clearance: str = "internal",
    tenant: str = "default",
    idempotency_key: str | None = None,
    plan_only: bool = False,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Invoke a loopback UriBus procedure with Plan->Log headers."""
    root = _validate_loopback_base(base)
    payload: dict[str, Any] = {
        "uri": uri,
        "arguments": arguments,
        "tenant": tenant,
        "plan_only": bool(plan_only),
    }
    if idempotency_key:
        payload["idempotency_key"] = idempotency_key
    headers = {
        "X-Urtlog-Principal": principal,
        "X-Urtlog-Roles": roles,
        "X-Urtlog-Clearance": clearance,
    }
    return _http_json(f"{root}/v1/uribus/call", method="POST", body=payload, headers=headers, timeout=timeout)


def fetch_uribus_status(base: str = DEFAULT_URIBUS_BASE, *, timeout: float = 5.0) -> dict[str, Any]:
    """Read live UriBus status from /v1/uribus/status."""
    root = _validate_loopback_base(base)
    return _http_json(f"{root}/v1/uribus/status", method="GET", timeout=timeout)


def query_uribus_circuit_breaker(
    target_urn: str,
    *,
    base: str = DEFAULT_URIBUS_BASE,
    timeout: float = 5.0,
) -> dict[str, Any]:
    """Query UriBus circuit-breaker status gracefully (returns available=False if unreachable)."""
    try:
        resp = call_uribus(
            "proc://uribus/eval/circuit-breaker",
            {"target_urn": target_urn},
            base=base,
            timeout=timeout,
        )
        res = resp.get("result") if isinstance(resp.get("result"), dict) else resp
        return {"available": True, "target_urn": target_urn, **res}
    except (OSError, ValueError, urllib.error.URLError) as exc:
        return {"available": False, "target_urn": target_urn, "error": str(exc)}


def audit_uribus_blockers(
    *,
    base: str = DEFAULT_URIBUS_BASE,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Query live UriBus blockers + metrics and map failure classes & reason codes through Most TRIZ."""
    status_obj = fetch_uribus_status(base=base, timeout=timeout)
    blockers_resp = call_uribus("proc://uribus/eval/blockers", {}, base=base, timeout=timeout)
    metrics_resp = call_uribus("proc://uribus/metrics/plan-to-log", {}, base=base, timeout=timeout)

    blk = blockers_resp.get("result") if isinstance(blockers_resp.get("result"), dict) else blockers_resp
    met = metrics_resp.get("result") if isinstance(metrics_resp.get("result"), dict) else metrics_resp

    fc_codes: list[str] = []
    for item in blk.get("by_failure_class") or []:
        fc = str(item.get("failure_class") or "")
        cnt = int(item.get("count") or 0)
        fc_codes.extend([fc] * cnt)

    reason_codes: list[str] = []
    for item in blk.get("by_unclassified_reason_code") or []:
        rc = str(item.get("reason_code") or "")
        cnt = int(item.get("count") or 0)
        reason_codes.extend([rc] * cnt)

    fc_audit = audit_signal_stream(fc_codes)
    rc_audit = audit_signal_stream(reason_codes)

    return {
        "schema": URIBUS_AUDIT_SCHEMA,
        "authority": "ADVISORY",
        "base": _validate_loopback_base(base),
        "handlers_count": len(status_obj.get("handlers") or []),
        "window_seconds": blk.get("window_seconds"),
        "total_failed": blk.get("total_failed"),
        "plan_to_log": {
            "plans_total": met.get("plans_total"),
            "conversion_rate": met.get("conversion_rate"),
            "success_rate": met.get("success_rate"),
            "median_plan_to_log_ms": met.get("median_plan_to_log_ms"),
            "p95_plan_to_log_ms": met.get("p95_plan_to_log_ms"),
        },
        "by_repository": blk.get("by_repository") or [],
        "failure_class_audit": fc_audit,
        "reason_code_audit": rc_audit,
    }


def publish_uribus_eval(
    signal_code: str,
    *,
    target_urn: str,
    repository: str,
    outcome: str = "succeeded",
    detail: str = "",
    duration_ms: float = 0.0,
    progress_delta: int = 0,
    state_clean: bool = True,
    failure_class: str | None = None,
    plan_only: bool = True,
    base: str = DEFAULT_URIBUS_BASE,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Publish an advisory evaluation/TRIZ mapping record to UriBus proc://uribus/eval/record."""
    if not _TARGET_URN_RE.match(target_urn):
        raise ValueError(f"invalid target_urn: {target_urn!r}")
    mapped = bridge_signal(signal_code)
    triz_tag = (
        f"TRIZ[{mapped['code']} matrix={mapped['matrix_lookup']['key']} "
        f"sep={mapped['physical_separation']['dimension']} lane={mapped['recommended_lane']}]"
    )
    full_detail = f"{triz_tag} {detail}".strip()
    bucket = int(datetime.now(timezone.utc).timestamp() // 60)
    digest = hashlib.sha256(f"{mapped['code']}|{target_urn}|{repository}|{outcome}|{full_detail}".encode("utf-8")).hexdigest()[:24]
    args: dict[str, Any] = {
        "subject_event_id": f"triz-{uuid.uuid4().hex[:16]}",
        "target_urn": target_urn,
        "outcome": outcome,
        "executor": "service:triz-advisory",
        "duration_ms": float(duration_ms),
        "progress_delta": int(progress_delta),
        "state_clean": bool(state_clean),
        "reason_code": mapped["code"],
        "detail": full_detail[:500],
        "repository": repository,
    }
    if failure_class:
        args["failure_class"] = failure_class
    resp = call_uribus(
        "proc://uribus/eval/record",
        args,
        base=base,
        idempotency_key=f"triz:w60-{bucket}:{digest}",
        plan_only=plan_only,
        timeout=timeout,
    )
    return {
        "authority": "ADVISORY",
        "plan_only": bool(plan_only),
        "signal_code": mapped["code"],
        "matrix_key": mapped["matrix_lookup"]["key"],
        "uribus": resp,
    }


def _cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="WellManifest TRIZ Most TRIZ validator and lookup CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_lookup = sub.add_parser("lookup", help="Lookup (improving, worsening) in the contradiction matrix")
    p_lookup.add_argument("--improve", type=int, required=True, help="Improving parameter ID (1..39)")
    p_lookup.add_argument("--worsen", type=int, required=True, help="Worsening parameter ID (1..39)")

    p_sep = sub.add_parser("separate", help="Inspect physical contradiction separation dimension")
    p_sep.add_argument("--dimension", choices=SEPARATION_DIMENSIONS, required=True)

    p_val = sub.add_parser("validate-case", help="Validate a single wellmanifest.triz/case/v1 JSON file")
    p_val.add_argument("path", type=Path)

    p_cat = sub.add_parser("validate-catalog", help="Validate a pilot-catalog/v1 file and all referenced cases")
    p_cat.add_argument("path", type=Path)

    p_md = sub.add_parser("render-markdown", help="Render Most TRIZ Markdown summary for a case file")
    p_md.add_argument("path", type=Path)

    p_draft = sub.add_parser("export-planfile-draft", help="Export an advisory Planfile ticket draft JSON from a TRIZ case")
    p_draft.add_argument("path", type=Path)

    sub.add_parser("list-parameters", help="List all 39 canonical engineering parameters")
    sub.add_parser("list-principles", help="List all 40 canonical inventive principles")

    p_sig = sub.add_parser("bridge-signal", help="Bridge a NoLimits/UriBus/Maskservice signal to Most TRIZ guidance")
    p_sig.add_argument("--code", required=True, help="Signal or limit code (e.g., LIM-WORKTREE-004)")

    p_lsig = sub.add_parser("list-signals", help="List failure bridge signal mappings")
    p_lsig.add_argument("--category", choices=("nolimits", "autonomy", "maskservice"), default=None)

    p_brief = sub.add_parser("render-brief", help="Render a compact Most TRIZ advisory brief for autonomous agents")
    p_brief.add_argument("--code", required=True, help="Signal or alias code (e.g., CODE_COMPLEXITY_OVER_LIMIT)")
    p_brief.add_argument("--target", default=None, help="Optional file/function target label")
    p_brief.add_argument("--hotspot", action="append", default=[], help="Optional AST/telemetry hotspot line")
    p_brief.add_argument("--invariant", action="append", default=[], help="Optional structural invariant line")
    p_brief.add_argument("--style", choices=("verbose", "lean"), default="verbose", help="Prompt brief style")

    p_audit = sub.add_parser("audit-sqlite", help="Audit autonomy SQLite incidents coverage against failure_bridge.json")
    p_audit.add_argument("path", type=Path, help="Path to autonomy.sqlite")

    p_uaudit = sub.add_parser("audit-uribus", help="Audit live UriBus blockers and plan-to-log metrics via Most TRIZ")
    p_uaudit.add_argument("--base", default=DEFAULT_URIBUS_BASE, help="Loopback UriBus base URL")

    p_upub = sub.add_parser("publish-uribus", help="Publish an advisory TRIZ eval event to UriBus proc://uribus/eval/record")
    p_upub.add_argument("--code", required=True, help="Signal or alias code")
    p_upub.add_argument("--target-urn", required=True, help="Target URN (e.g., urn:triz:host:nvidia)")
    p_upub.add_argument("--repository", required=True, help="Repository owner/name")
    p_upub.add_argument("--outcome", choices=("succeeded", "failed", "blocked", "canceled"), default="succeeded")
    p_upub.add_argument("--detail", default="", help="Detail summary")
    p_upub.add_argument("--failure-class", default=None)
    p_upub.add_argument("--live", action="store_true", help="Write log event instead of plan_only=True")
    p_upub.add_argument("--base", default=DEFAULT_URIBUS_BASE)

    p_ctx = sub.add_parser("enrich-context", help="Build zero-LLM TRIZ + ecosystem + UriBus context brief")
    p_ctx.add_argument("--repo", type=Path, required=True, help="Target repository path")
    p_ctx.add_argument("--file", required=True, help="Relative Python file path inside --repo")
    p_ctx.add_argument("--function", required=True, help="Target function name")
    p_ctx.add_argument("--code", default="CODE_COMPLEXITY_OVER_LIMIT", help="TRIZ signal code")
    p_ctx.add_argument("--no-uribus", action="store_true", help="Skip live UriBus telemetry lookup")
    p_ctx.add_argument("--force-triz", action="store_true", help="Force full TRIZ brief regardless of CC threshold")
    p_ctx.add_argument("--style", choices=("verbose", "lean"), default="verbose", help="Prompt brief style")

    p_ready = sub.add_parser("audit-autonomy-readiness", help="Measure 6-stage operational readiness for autonomous execution")
    p_ready.add_argument("--uribus-base", default=DEFAULT_URIBUS_BASE, help="Loopback UriBus base URL")
    p_ready.add_argument("--no-uribus", action="store_true", help="Skip live UriBus HTTP check")
    p_ready.add_argument("--no-systemd", action="store_true", help="Skip systemctl --user probe")

    args = parser.parse_args(argv)

    if args.command == "lookup":
        print(json.dumps(lookup_contradiction(args.improve, args.worsen), indent=2, ensure_ascii=False))
        return 0
    if args.command == "separate":
        print(json.dumps(recommend_separation(args.dimension), indent=2, ensure_ascii=False))
        return 0
    if args.command == "list-parameters":
        params = load_parameters()
        print(json.dumps(list(params.values()), indent=2, ensure_ascii=False))
        return 0
    if args.command == "list-principles":
        principles = load_principles()
        print(json.dumps(list(principles.values()), indent=2, ensure_ascii=False))
        return 0
    if args.command == "validate-case":
        doc = _read_json(args.path)
        findings = validate_case(doc)
        print(json.dumps({"valid": not findings, "path": str(args.path), "findings": findings}, indent=2, ensure_ascii=False))
        return 0 if not findings else 1
    if args.command == "validate-catalog":
        cat_path = args.path.resolve()
        doc = _read_json(cat_path)
        base_dir = cat_path.parent.parent if cat_path.parent.name == "examples" else cat_path.parent
        findings = validate_catalog(doc, base_dir=base_dir)
        print(
            json.dumps(
                {
                    "valid": not findings,
                    "path": str(args.path),
                    "cases_count": len(doc.get("cases", [])) if isinstance(doc, dict) else 0,
                    "findings": findings,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0 if not findings else 1
    if args.command == "render-markdown":
        doc = _read_json(args.path)
        findings = validate_case(doc)
        if findings:
            print(json.dumps({"valid": False, "findings": findings}, indent=2, ensure_ascii=False), file=sys.stderr)
            return 1
        print(render_markdown(doc))
        return 0
    if args.command == "export-planfile-draft":
        doc = _read_json(args.path)
        findings = validate_case(doc)
        if findings:
            print(json.dumps({"valid": False, "findings": findings}, indent=2, ensure_ascii=False), file=sys.stderr)
            return 1
        print(json.dumps(export_planfile_draft(doc), indent=2, ensure_ascii=False))
        return 0
    if args.command == "bridge-signal":
        try:
            res = bridge_signal(args.code)
        except ValueError as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2, ensure_ascii=False), file=sys.stderr)
            return 1
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    if args.command == "list-signals":
        print(json.dumps(list_signals(args.category), indent=2, ensure_ascii=False))
        return 0
    if args.command == "render-brief":
        try:
            print(
                render_agent_brief(
                    args.code,
                    target=args.target,
                    hotspots=args.hotspot or None,
                    invariants=args.invariant or None,
                    style=args.style,
                )
            )
        except ValueError as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2, ensure_ascii=False), file=sys.stderr)
            return 1
        return 0
    if args.command == "audit-sqlite":
        try:
            report = audit_autonomy_sqlite(args.path)
        except (FileNotFoundError, sqlite3.Error, ValueError) as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2, ensure_ascii=False), file=sys.stderr)
            return 1
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    if args.command == "audit-uribus":
        try:
            report = audit_uribus_blockers(base=args.base)
        except (OSError, ValueError, urllib.error.URLError) as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2, ensure_ascii=False), file=sys.stderr)
            return 1
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    if args.command == "publish-uribus":
        try:
            res = publish_uribus_eval(
                args.code,
                target_urn=args.target_urn,
                repository=args.repository,
                outcome=args.outcome,
                detail=args.detail,
                failure_class=args.failure_class,
                plan_only=not args.live,
                base=args.base,
            )
        except (OSError, ValueError, urllib.error.URLError) as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2, ensure_ascii=False), file=sys.stderr)
            return 1
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    if args.command == "enrich-context":
        import triz_context

        try:
            ctx = triz_context.collect_code_context(
                args.repo,
                args.file,
                args.function,
                include_uribus=not args.no_uribus,
            )
            print(triz_context.render_rich_agent_brief(args.code, ctx, force_triz=args.force_triz, style=args.style))
        except (FileNotFoundError, OSError, SyntaxError, ValueError) as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2, ensure_ascii=False), file=sys.stderr)
            return 1
        return 0
    if args.command == "audit-autonomy-readiness":
        import triz_context

        try:
            report = triz_context.audit_autonomy_readiness(
                uribus_base=args.uribus_base,
                include_uribus=not args.no_uribus,
                check_systemd=not args.no_systemd,
            )
        except (OSError, ValueError) as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2, ensure_ascii=False), file=sys.stderr)
            return 1
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(_cli())
