# SPDX-License-Identifier: Apache-2.0
"""Tests for operations/dockuri.json read-only catalog manifest and live invocations."""

from __future__ import annotations

import importlib.util
import inspect
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "operations" / "dockuri.json"
SECRET_PATTERN = re.compile(
    r"(?:"
    + "gh" + r"p_|"
    + "github_" + r"pat_|"
    + "sk" + r"-[A-Za-z0-9_-]{12,}|"
    + "AK" + r"IA[0-9A-Z]{16}|"
    + "PRIV" + r"ATE KEY|"
    + r"bearer\s+[A-Za-z0-9._-]{16,})",
    re.IGNORECASE,
)


def _load_strict(path: Path) -> dict:
    def unique_object(pairs: list[tuple[str, object]]) -> dict:
        result: dict = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def _load_module_from_path(rel_path: str):
    path = ROOT / rel_path
    spec = importlib.util.spec_from_file_location(f"triz_manifest_{path.stem}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class TrizDockuriManifestTests(unittest.TestCase):
    def test_manifest_is_closed_read_only_and_secret_free(self) -> None:
        raw_text = MANIFEST_PATH.read_text(encoding="utf-8")
        self.assertIsNone(SECRET_PATTERN.search(raw_text))

        manifest = _load_strict(MANIFEST_PATH)
        self.assertEqual(manifest["schema"], "wellmanifest.dockuri/manifest/v1")
        self.assertEqual(manifest["app"], "wellmanifest-triz")
        self.assertEqual(manifest["repository"], "https://github.com/wellmanifest/triz")
        self.assertEqual(manifest["authority"], "catalog_only_no_execution_grant")
        self.assertIs(manifest["grants_execution_authority"], False)

        ops = manifest["operations"]
        self.assertEqual(len(ops), 6)
        ids = [op["id"] for op in ops]
        uris = [op["uri"] for op in ops]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(uris), len(set(uris)))

        for op in ops:
            self.assertTrue(op["uri"].startswith("proc://wellmanifest-triz/"))
            self.assertTrue(op["uri"].endswith("/v1"))
            self.assertTrue(op["effects"])
            self.assertTrue(set(op["effects"]).issubset({"pure", "read"}))
            self.assertEqual(op["inputSchema"]["type"], "object")
            self.assertIs(op["inputSchema"]["additionalProperties"], False)

    def test_all_six_runtime_refs_resolve_match_signatures_and_invoke(self) -> None:
        manifest = _load_strict(MANIFEST_PATH)
        resolved: dict[str, object] = {}
        for op in manifest["operations"]:
            rel_path, symbol = op["runtimeRef"].split(":", 1)
            self.assertTrue(rel_path.startswith("src/"), rel_path)
            module = _load_module_from_path(rel_path)
            target = getattr(module, symbol, None)
            self.assertTrue(callable(target), f"{op['runtimeRef']} is not callable")
            params = set(inspect.signature(target).parameters)
            declared = set(op["inputSchema"]["properties"])
            required = set(op["inputSchema"]["required"])
            self.assertTrue(required.issubset(params))
            self.assertTrue(declared.issubset(params))
            resolved[op["id"]] = target

        lookup = resolved["lookup_triz_contradiction"](1, 2)
        self.assertEqual(lookup["schema"], "wellmanifest.triz/lookup/v1")
        self.assertEqual(lookup["authority"], "ADVISORY")

        sep = resolved["recommend_triz_separation"]("in_time")
        self.assertEqual(sep["schema"], "wellmanifest.triz/separation/v1")
        self.assertEqual(sep["authority"], "ADVISORY")

        case_findings = resolved["validate_triz_case"]({"schema": "wellmanifest.triz/case/v1", "id": "triz-smoke"})
        self.assertIsInstance(case_findings, list)

        signals = resolved["list_triz_signals"]()
        self.assertIsInstance(signals, list)
        self.assertGreater(len(signals), 0)
        sig_code = signals[0]["code"]

        bridged = resolved["bridge_triz_signal"](sig_code)
        self.assertEqual(bridged["schema"], "wellmanifest.triz/signal-bridge/v1")
        self.assertEqual(bridged["code"], sig_code)
        self.assertEqual(bridged["authority"], "ADVISORY")

        audited = resolved["audit_triz_signal_stream"]([sig_code, "UNKNOWN-SYNTHETIC-999"])
        self.assertEqual(audited["schema"], "wellmanifest.triz/signal-audit/v1")
        self.assertEqual(audited["authority"], "ADVISORY")
        self.assertEqual(audited["total"], 2)
        self.assertEqual(audited["mapped_count"], 1)
        self.assertEqual(audited["unmapped_count"], 1)


if __name__ == "__main__":
    unittest.main()
