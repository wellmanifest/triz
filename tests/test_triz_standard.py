"""Conformance and CLI tests for wellmanifest/triz."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

from triz_standard import (  # noqa: E402
    SEPARATION_DIMENSIONS,
    export_planfile_draft,
    load_matrix,
    load_parameters,
    load_principles,
    lookup_contradiction,
    recommend_separation,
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


def test_all_9_pilot_cases_and_catalog_pass() -> None:
    catalog_path = ROOT / "examples" / "pilot-catalog.json"
    catalog = _read_json(catalog_path)
    assert len(catalog["cases"]) == 9
    assert validate_catalog(catalog, base_dir=ROOT) == []

    for entry in catalog["cases"]:
        case_doc = _read_json(ROOT / entry["case_path"])
        assert validate_case(case_doc) == []
        rendered = render_markdown(case_doc)
        assert "```mermaid" in rendered
        assert case_doc["id"] in rendered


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
    assert cat_out["cases_count"] == 9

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
        [sys.executable, "-m", "triz_standard", "export-planfile-draft", "examples/case-08-autonomy-willman-observation-awaiting-rule-backlog.json"],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert r_draft.returncode == 0
    draft_out = json.loads(r_draft.stdout)
    assert draft_out["schema"] == "wellmanifest.triz/planfile-draft/v1"
    assert draft_out["authority"] == "ADVISORY"
    assert draft_out["priority"] == "high"
    assert "triz:38-27" in draft_out["labels"]
    assert draft_out["command"][:3] == ["planfile", "ticket", "create"]

    r_draft_bad = subprocess.run(
        [sys.executable, "-m", "triz_standard", "export-planfile-draft", str(bad_file)],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert r_draft_bad.returncode == 1


def test_export_planfile_draft_fail_closed() -> None:
    case_doc = _read_json(ROOT / "examples" / "case-04-maskservice-domains-qualification-drift.json")
    draft = export_planfile_draft(case_doc)
    assert draft["case_id"] == "triz-04-maskservice-domains-qualification-drift"
    assert draft["priority"] == "normal"
    assert "triz:35-27" in draft["labels"]
    assert "--no-sync" in draft["command"]

    bad = copy.deepcopy(case_doc)
    bad["authority"] = "EXEC"
    with pytest.raises(ValueError):
        export_planfile_draft(bad)
