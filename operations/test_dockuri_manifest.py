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

    def test_all_output_schemas_are_closed_and_match_live_shapes(self) -> None:
        manifest = _load_strict(MANIFEST_PATH)
        by_id = {op["id"]: op["outputSchema"] for op in manifest["operations"]}
        for op_id, schema in by_id.items():
            self._assert_closed_output_schema(schema, op_id)

        module = _load_module_from_path("src/triz_standard.py")
        self._assert_matches_schema(
            module.lookup_contradiction(1, 2),
            by_id["lookup_triz_contradiction"],
            "lookup_miss",
        )
        self._assert_matches_schema(
            module.lookup_contradiction(1, 26),
            by_id["lookup_triz_contradiction"],
            "lookup_hit",
        )
        self._assert_matches_schema(
            module.recommend_separation("in_time"),
            by_id["recommend_triz_separation"],
            "separation",
        )
        findings = module.validate_case({})
        self.assertTrue(findings)
        self._assert_matches_schema(findings, by_id["validate_triz_case"], "validate_case")

        signals = module.list_signals()
        self.assertTrue(signals)
        self._assert_matches_schema(signals, by_id["list_triz_signals"], "list_signals")

        sig_code = signals[0]["code"]
        self._assert_matches_schema(
            module.bridge_signal(sig_code),
            by_id["bridge_triz_signal"],
            "bridge_signal",
        )
        self._assert_matches_schema(
            module.audit_signal_stream([sig_code, "UNKNOWN-SYNTHETIC-999"]),
            by_id["audit_triz_signal_stream"],
            "audit_signal_stream",
        )

    def _assert_closed_output_schema(self, schema: dict, context: str) -> None:
        self.assertIsInstance(schema, dict, context)
        if "const" in schema or "enum" in schema:
            return
        schema_type = schema.get("type")
        if schema_type == "object":
            props = schema.get("properties")
            additional = schema.get("additionalProperties")
            if isinstance(props, dict) and props:
                self.assertIs(additional, False, f"{context}: object must close extra keys")
                for key, sub in props.items():
                    self._assert_closed_output_schema(sub, f"{context}.{key}")
            else:
                self.assertIsInstance(additional, dict, f"{context}: bare object forbidden")
                self._assert_closed_output_schema(additional, f"{context}.additionalProperties")
        elif schema_type == "array":
            items = schema.get("items")
            self.assertIsInstance(items, dict, f"{context}: array items required")
            self._assert_closed_output_schema(items, f"{context}.items")
        elif isinstance(schema_type, list):
            for entry in schema_type:
                self.assertIn(
                    entry, {"string", "integer", "number", "boolean", "null", "object", "array"}
                )
        else:
            self.assertIn(schema_type, {"string", "integer", "number", "boolean", "null"}, context)

    def _assert_matches_schema(self, value: object, schema: dict, context: str) -> None:
        if "const" in schema:
            self.assertEqual(value, schema["const"], context)
            return
        schema_type = schema.get("type")
        allowed = schema_type if isinstance(schema_type, list) else [schema_type]
        if value is None:
            self.assertIn("null", allowed, context)
            return
        if "boolean" in allowed and isinstance(value, bool):
            return
        if "integer" in allowed and type(value) is int:
            return
        if "number" in allowed and not isinstance(value, bool) and isinstance(value, (int, float)):
            return
        if "string" in allowed and isinstance(value, str):
            return
        if "array" in allowed and isinstance(value, list):
            for idx, item in enumerate(value):
                self._assert_matches_schema(item, schema["items"], f"{context}[{idx}]")
            return
        if "object" in allowed and isinstance(value, dict):
            props = schema.get("properties")
            if isinstance(props, dict) and props:
                required = set(schema.get("required", []))
                self.assertTrue(required.issubset(value.keys()), f"{context}: missing required")
                self.assertTrue(set(value.keys()).issubset(props.keys()), f"{context}: extra keys")
                for key, item in value.items():
                    self._assert_matches_schema(item, props[key], f"{context}.{key}")
            else:
                add_schema = schema["additionalProperties"]
                for key, item in value.items():
                    self._assert_matches_schema(item, add_schema, f"{context}.{key}")
            return
        self.fail(f"{context}: value {value!r} does not match {schema!r}")


if __name__ == "__main__":
    unittest.main()
