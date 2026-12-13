"""Conformance and CLI tests for wellmanifest/triz."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

import triz_context  # noqa: E402
from triz_standard import (  # noqa: E402
    SEPARATION_DIMENSIONS,
    audit_autonomy_sqlite,
    audit_signal_stream,
    bridge_signal,
    call_uribus,
    export_planfile_draft,
    list_signals,
    load_failure_bridge,
    load_matrix,
    load_parameters,
    load_principles,
    lookup_contradiction,
    recommend_separation,
    render_agent_brief,
    render_markdown,
    validate_case,
    validate_catalog,
)


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_knowledge_base_completeness() -> None:
    params = load_parameters()
    principles = load_principles()
    matrix = load_matrix()

    assert sorted(params.keys()) == list(range(1, 40))
    assert sorted(principles.keys()) == list(range(1, 41))

    cells = matrix["cells"]
    assert len(cells) >= 30
    for key, pids in cells.items():
        imp_s, wrs_s = key.split(":")
        imp, wrs = int(imp_s), int(wrs_s)
        assert 1 <= imp <= 39
        assert 1 <= wrs <= 39
        assert imp != wrs
        assert len(pids) == len(set(pids))
        assert all(1 <= pid <= 40 for pid in pids)


def test_portable_table_patent_frequency_order() -> None:
    result = lookup_contradiction(14, 1)
    assert result["found_in_matrix"] is True
    assert result["principle_ids"] == [1, 8, 40, 15]
    assert result["authority"] == "ADVISORY"
    assert [p["id"] for p in result["principles"]] == [1, 8, 40, 15]


def test_lookup_validation_errors() -> None:
    with pytest.raises(ValueError):
        lookup_contradiction(14, 14)
    with pytest.raises(ValueError):
        lookup_contradiction(0, 1)
    with pytest.raises(ValueError):
        lookup_contradiction(14, 40)


def test_physical_separation_dimensions() -> None:
    for dim in SEPARATION_DIMENSIONS:
        res = recommend_separation(dim)
        assert res["dimension"] == dim
        assert res["authority"] == "ADVISORY"
        assert len(res["principles"]) >= 1
    with pytest.raises(ValueError):
        recommend_separation("invalid_dimension")


def test_all_10_pilot_cases_and_catalog_pass() -> None:
    catalog_path = ROOT / "examples" / "pilot-catalog.json"
    catalog = _read_json(catalog_path)
    assert len(catalog["cases"]) == 10
    assert validate_catalog(catalog, base_dir=ROOT) == []

    for entry in catalog["cases"]:
        case_doc = _read_json(ROOT / entry["case_path"])
        assert validate_case(case_doc) == []
        rendered = render_markdown(case_doc)
        assert "```mermaid" in rendered
        assert case_doc["id"] in rendered


def test_failure_bridge_and_signal_lookup() -> None:
    bridge = load_failure_bridge()
    signals = bridge["signals"]
    assert len(signals) == 38
    catalog_ids = {item["id"] for item in _read_json(ROOT / "examples" / "pilot-catalog.json")["cases"]}

    nolimits_codes = [c for c in signals if c.startswith("LIM-")]
    assert len(nolimits_codes) == 10

    for code in signals:
        mapped = bridge_signal(code)
        assert mapped["schema"] == "wellmanifest.triz/signal-bridge/v1"
        assert mapped["matched_via"] == "canonical"
        assert mapped["authority"] == "ADVISORY"
        assert mapped["matrix_lookup"]["found_in_matrix"] is True
        assert mapped["physical_separation"]["dimension"] in SEPARATION_DIMENSIONS
        for pilot_id in mapped["related_pilots"]:
            assert pilot_id in catalog_ids

    normalized = bridge_signal("lim_worktree_004")
    assert normalized["code"] == "LIM-WORKTREE-004"
    assert normalized["matrix_lookup"]["key"] == "28:36"

    # Alias + dynamic PR-prefix resolution
    assert bridge_signal("FIXOS-DISK")["code"] == "LIM-STORAGE-001"
    assert bridge_signal("LEASE-EXPIRED")["code"] == "LEASE_EXPIRED_FLOOD"
    assert bridge_signal("CC_OVER_LIMIT")["code"] == "CODE_COMPLEXITY_OVER_LIMIT"
    assert bridge_signal("pr-558:MISSING_IDLE_TAKEOVER_CONTROLLER")["code"] == "MISSING_IDLE_TAKEOVER_CONTROLLER"
    assert bridge_signal("pr-8:ONEDEV_FAILED")["code"] == "ONEDEV_FAILED"
    assert bridge_signal("transient_infra")["code"] == "TRANSIENT_INFRA_FAILURE"
    assert bridge_signal("env_drift")["code"] == "LIM-DEPENDENCY-005"
    assert bridge_signal("state_corruption")["code"] == "LEASE_EXPIRED_FLOOD"
    assert bridge_signal("shs_sensor_failed")["code"] == "SHS_SENSOR_FAILED"
    assert bridge_signal("LARGE_MODULE_SPLIT")["code"] == "MODULE_MONOLITH_SPLIT"

    assert len(list_signals("nolimits")) == 10
    assert len(list_signals("autonomy")) == 24
    assert len(list_signals("maskservice")) == 4

    with pytest.raises(ValueError):
        bridge_signal("UNKNOWN_SIGNAL_CODE")


def test_uribus_loopback_validation_and_triz_context(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="non-loopback"):
        call_uribus("proc://uribus/eval/blockers", {}, base="http://example.com")
    with pytest.raises(ValueError, match="scheme"):
        call_uribus("proc://uribus/eval/blockers", {}, base="https://127.0.0.1:18799")

    assert triz_context.select_guidance_mode(18, 0, "code_refactor") == "facts_only"
    assert triz_context.select_guidance_mode(25, 0, "code_refactor") == "triz_rich_context"
    assert triz_context.select_guidance_mode(18, 1, "code_refactor") == "triz_rich_context"
    assert triz_context.select_guidance_mode(10, 0, "autonomy") == "triz_rich_context"

    ctx = triz_context.collect_code_context(
        ROOT,
        "src/triz_standard.py",
        "render_agent_brief",
        include_uribus=False,
    )
    assert ctx["schema"] == "wellmanifest.triz/rich-context/v1"
    assert "triz_context.py" in str(ctx["references"]["external_callers"])
    assert any("test_triz_standard.py" in t for t in ctx["references"]["direct_symbol_tests"])
    assert "bridge_signal" in ctx["imported_symbols"]

    rich_full = triz_context.render_rich_agent_brief("MODULE_MONOLITH_SPLIT", ctx, force_triz=True, style="verbose")
    rich_lean = triz_context.render_rich_agent_brief("MODULE_MONOLITH_SPLIT", ctx, force_triz=True, style="lean")
    assert "Most TRIZ Guidance" in rich_full
    assert "Ecosystem & Execution Context" in rich_full
    assert "TRIZ Guidance (`MODULE_MONOLITH_SPLIT`" in rich_lean
    assert "Re-export / Monkeypatch Contract" in rich_lean
    assert len(rich_lean) < len(rich_full)

    ctx_small = copy.deepcopy(ctx)
    ctx_small["ast"]["target"]["complexity_ast"] = 18
    facts_only = triz_context.render_rich_agent_brief("CODE_COMPLEXITY_OVER_LIMIT", ctx_small, force_triz=False)
    assert "Mode: `facts_only`" in facts_only
    assert "Most TRIZ Guidance" not in facts_only

    # Readiness auditor with synthetic paths (no live network/systemd required)
    syn_db = tmp_path / "syn_autonomy.sqlite"
    with sqlite3.connect(syn_db) as conn:
        conn.execute("CREATE TABLE incidents (key TEXT PRIMARY KEY, observation TEXT NOT NULL, state TEXT NOT NULL)")
        conn.execute(
            "INSERT INTO incidents VALUES (?, ?, ?)",
            ("s1", json.dumps({"code": "WMX-WINDOW-LOAD-FAILED"}), "awaiting_rule"),
        )
    syn_ar = tmp_path / "auto_resume.json"
    syn_ar.write_text(json.dumps({"completed": {"dec_1": {"ok": True}}, "failed_attempts": {}}), encoding="utf-8")
    syn_def = tmp_path / "deferrals.json"
    syn_def.write_text(json.dumps({"count": 5, "ticket_ids": ["PLF-1"]}), encoding="utf-8")
    readiness = triz_context.audit_autonomy_readiness(
        sqlite_path=syn_db,
        auto_resume_state=syn_ar,
        deferrals_path=syn_def,
        wellman_registry=tmp_path / "missing_reg.py",
        uribus_trigger_path=tmp_path / "missing_trigger.py",
        include_uribus=False,
        check_systemd=False,
    )
    assert readiness["schema"] == "wellmanifest.triz/autonomy-readiness/v1"
    assert readiness["authority"] == "ADVISORY"
    assert readiness["stages"]["stage_1_signal_detection"] == "AUTONOMOUS"
    assert readiness["stages"]["stage_2_context_enrichment"] == "AUTONOMOUS"
    assert readiness["stages"]["stage_5_privileged_ops_tellmesh"] == "SEMI_AUTONOMOUS"
    assert "willman_awaiting_rule_backlog:1" in readiness["remaining_gaps"]
    assert "coding_agent_project_path_deferrals:5" in readiness["remaining_gaps"]


def test_render_agent_brief_and_signal_audit(tmp_path: Path) -> None:
    brief = render_agent_brief(
        "CODE_COMPLEXITY_OVER_LIMIT",
        target="scripts/check_stacknet_addressing.py::audit",
        hotspots=["audit L144-L250: CC=40"],
        invariants=["Keep every new helper <= 15"],
    )
    assert "Most TRIZ Guidance (`CODE_COMPLEXITY_OVER_LIMIT` · Authority: `ADVISORY`)" in brief
    assert "Contradiction (`34:36`)" in brief
    assert "`#35 Parameter changes`" in brief
    assert "audit L144-L250: CC=40" in brief
    assert "Keep every new helper <= 15" in brief

    stream_audit = audit_signal_stream(
        ["FIXOS-DISK", "WMX-WINDOW-LOAD-FAILED", "UNKNOWN_X"],
        states=["awaiting_rule", "pending", "awaiting_rule"],
    )
    assert stream_audit["schema"] == "wellmanifest.triz/signal-audit/v1"
    assert stream_audit["total"] == 3
    assert stream_audit["mapped_count"] == 2
    assert stream_audit["unmapped_count"] == 1
    assert stream_audit["coverage_pct"] == 66.67
    assert stream_audit["unmapped_codes"] == {"UNKNOWN_X": 1}
    assert stream_audit["by_canonical_code"]["LIM-STORAGE-001"] == 1

    db_path = tmp_path / "autonomy.sqlite"
    with sqlite3.connect(db_path) as conn:
        conn.execute("CREATE TABLE incidents (key TEXT PRIMARY KEY, observation TEXT NOT NULL, state TEXT NOT NULL)")
        conn.execute(
            "INSERT INTO incidents VALUES (?, ?, ?)",
            ("k1", json.dumps({"code": "FIXOS-CPU", "source": "fixos"}), "awaiting_rule"),
        )
        conn.execute(
            "INSERT INTO incidents VALUES (?, ?, ?)",
            ("k2", json.dumps({"code": "WMX-WINDOW-LOAD-FAILED", "source": "willmux"}), "pending"),
        )
    db_audit = audit_autonomy_sqlite(db_path)
    assert db_audit["total"] == 2
    assert db_audit["mapped_count"] == 2
    assert db_audit["coverage_pct"] == 100.0
    assert db_audit["by_lane"] == {"deterministic_repair": 1, "code_repair": 1}

    with pytest.raises(FileNotFoundError):
        audit_autonomy_sqlite(tmp_path / "missing.sqlite")


def test_fail_closed_negative_rules() -> None:
    base = _read_json(ROOT / "examples" / "case-00-portable-table.json")

    bad_auth = copy.deepcopy(base)
    bad_auth["authority"] = "APPROVE"
    bad_auth["verification"]["grants_authority"] = True
    codes_auth = {f["code"] for f in validate_case(bad_auth)}
    assert "TRIZ-AUTH-001" in codes_auth

    bad_bridge = copy.deepcopy(base)
    bad_bridge["contradiction"]["worsening_parameter"] = 14
    bad_bridge["contradiction"]["physical_separation"] = None
    assert "TRIZ-BRIDGE-001" in {f["code"] for f in validate_case(bad_bridge)}

    bad_matrix = copy.deepcopy(base)
    bad_matrix["matrix_lookup"]["principles"] = [1, 8, 15, 40]  # numerically sorted -> invalid
    assert "TRIZ-MATRIX-001" in {f["code"] for f in validate_case(bad_matrix)}

    bad_rationale = copy.deepcopy(base)
    bad_rationale["principle_evaluations"] = bad_rationale["principle_evaluations"][:-1]
    assert "TRIZ-RATIONALE-001" in {f["code"] for f in validate_case(bad_rationale)}

    bad_ifr = copy.deepcopy(base)
    bad_ifr["ifr"] = "   "
    bad_ifr["resources"] = []
    assert "TRIZ-IFR-001" in {f["code"] for f in validate_case(bad_ifr)}

    bad_verify = copy.deepcopy(base)
    bad_verify["verification"]["commands"] = []
    bad_verify["verification"]["metrics"] = {}
    assert "TRIZ-VERIFY-001" in {f["code"] for f in validate_case(bad_verify)}


def test_cli_smoke(tmp_path: Path) -> None:
    env = {"PYTHONPATH": str(SRC)}

    r_lookup = subprocess.run(
        [sys.executable, "-m", "triz_standard", "lookup", "--improve", "14", "--worsen", "1"],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert r_lookup.returncode == 0
    assert json.loads(r_lookup.stdout)["principle_ids"] == [1, 8, 40, 15]

    r_sep = subprocess.run(
        [sys.executable, "-m", "triz_standard", "separate", "--dimension", "upon_condition"],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert r_sep.returncode == 0
    assert json.loads(r_sep.stdout)["dimension"] == "upon_condition"

    r_cat = subprocess.run(
        [sys.executable, "-m", "triz_standard", "validate-catalog", "examples/pilot-catalog.json"],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert r_cat.returncode == 0
    cat_out = json.loads(r_cat.stdout)
    assert cat_out["valid"] is True
    assert cat_out["cases_count"] == 10

    bad_file = tmp_path / "bad.json"
    bad = _read_json(ROOT / "examples" / "case-00-portable-table.json")
    bad["authority"] = "EXEC"
    bad_file.write_text(json.dumps(bad), encoding="utf-8")
    r_bad = subprocess.run(
        [sys.executable, "-m", "triz_standard", "validate-case", str(bad_file)],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert r_bad.returncode == 1
    assert json.loads(r_bad.stdout)["valid"] is False

    r_draft = subprocess.run(
        [sys.executable, "-m", "triz_standard", "export-planfile-draft", "examples/case-09-autonomy-coding-agent-orphan-project-jobs.json"],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert r_draft.returncode == 0
    draft_out = json.loads(r_draft.stdout)
    assert draft_out["schema"] == "wellmanifest.triz/planfile-draft/v1"
    assert draft_out["authority"] == "ADVISORY"
    assert draft_out["priority"] == "high"
    assert "triz:39-27" in draft_out["labels"]
    assert draft_out["command"][:3] == ["planfile", "ticket", "create"]

    r_sig = subprocess.run(
        [sys.executable, "-m", "triz_standard", "bridge-signal", "--code", "LIM-WORKTREE-004"],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert r_sig.returncode == 0
    sig_out = json.loads(r_sig.stdout)
    assert sig_out["code"] == "LIM-WORKTREE-004"
    assert sig_out["matrix_lookup"]["found_in_matrix"] is True

    r_sig_ms = subprocess.run(
        [sys.executable, "-m", "triz_standard", "bridge-signal", "--code", "I2C_SPI_CONTENTION"],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert r_sig_ms.returncode == 0
    assert json.loads(r_sig_ms.stdout)["matrix_lookup"]["key"] == "9:27"

    r_sig_bad = subprocess.run(
        [sys.executable, "-m", "triz_standard", "bridge-signal", "--code", "DOES_NOT_EXIST"],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert r_sig_bad.returncode == 1

    r_lsig = subprocess.run(
        [sys.executable, "-m", "triz_standard", "list-signals", "--category", "nolimits"],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert r_lsig.returncode == 0
    assert len(json.loads(r_lsig.stdout)) == 10

    r_brief = subprocess.run(
        [
            sys.executable, "-m", "triz_standard", "render-brief",
            "--code", "CC_OVER_LIMIT", "--target", "foo.py::bar", "--hotspot", "bar L10: CC=22",
        ],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert r_brief.returncode == 0
    assert "CODE_COMPLEXITY_OVER_LIMIT" in r_brief.stdout
    assert "bar L10: CC=22" in r_brief.stdout

    cli_db = tmp_path / "cli_autonomy.sqlite"
    with sqlite3.connect(cli_db) as conn:
        conn.execute("CREATE TABLE incidents (key TEXT PRIMARY KEY, observation TEXT NOT NULL, state TEXT NOT NULL)")
        conn.execute(
            "INSERT INTO incidents VALUES (?, ?, ?)",
            ("c1", json.dumps({"code": "LEASE-EXPIRED"}), "awaiting_rule"),
        )
    r_audit = subprocess.run(
        [sys.executable, "-m", "triz_standard", "audit-sqlite", str(cli_db)],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert r_audit.returncode == 0
    audit_out = json.loads(r_audit.stdout)
    assert audit_out["coverage_pct"] == 100.0
    assert audit_out["by_canonical_code"] == {"LEASE_EXPIRED_FLOOD": 1}

    r_enrich = subprocess.run(
        [
            sys.executable, "-m", "triz_standard", "enrich-context",
            "--repo", str(ROOT), "--file", "src/triz_standard.py",
            "--function", "bridge_signal", "--no-uribus", "--force-triz", "--style", "lean",
        ],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert r_enrich.returncode == 0
    assert "TRIZ Guidance" in r_enrich.stdout
    assert "Re-export / Monkeypatch Contract" in r_enrich.stdout

    r_ready = subprocess.run(
        [sys.executable, "-m", "triz_standard", "audit-autonomy-readiness", "--no-uribus", "--no-systemd"],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert r_ready.returncode == 0
    ready_out = json.loads(r_ready.stdout)
    assert ready_out["schema"] == "wellmanifest.triz/autonomy-readiness/v1"
    assert ready_out["authority"] == "ADVISORY"

    r_draft_bad = subprocess.run(
        [sys.executable, "-m", "triz_standard", "export-planfile-draft", str(bad_file)],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert r_draft_bad.returncode == 1


def test_export_planfile_draft_fail_closed() -> None:
    case_doc = _read_json(ROOT / "examples" / "case-08-autonomy-willman-observation-awaiting-rule-backlog.json")
    draft = export_planfile_draft(case_doc)
    assert draft["case_id"] == "triz-08-autonomy-willman-observation-awaiting-rule-backlog"
    assert draft["priority"] == "normal"
    assert "triz:38-27" in draft["labels"]
    assert "--no-sync" in draft["command"]

    bad = copy.deepcopy(case_doc)
    bad["authority"] = "EXEC"
    with pytest.raises(ValueError):
        export_planfile_draft(bad)
