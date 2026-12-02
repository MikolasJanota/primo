"""Protect independent normalization and rejection-vs-crash classification."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from check_parser_references import matches_verdict, normalize_events
from triage_parser_references import classify


class ParserReferenceTests(unittest.TestCase):
    def test_crashes_timeouts_and_internal_errors_are_not_rejections(self):
        for code in (None, -9, 125, 1):
            self.assertFalse(matches_verdict({"exit": code}, False))
        self.assertTrue(matches_verdict({"exit": 2}, False))
        self.assertFalse(matches_verdict({"exit": 2}, True))
        self.assertTrue(matches_verdict({"exit": 0}, True))

    def test_symbol_and_string_normalization_uses_the_selected_language(self):
        for version, token in [("2.0", b'"a\\"b\\\\c"'), ("2.7", b'"a""b\\c"')]:
            source = "symbol " + b"let".hex() + "\nstring " + token.hex() + "\n"
            reference = "symbol " + b"|let|".hex() + "\nstring " + token.hex() + "\n"
            normalized = normalize_events(source, version, reference=False)
            self.assertEqual(
                normalized, normalize_events(reference, version, reference=True)
            )
            self.assertEqual(bytes.fromhex(normalized[1][1]), b'a"b\\c')

    def test_hex_case_normalization_preserves_bitvector_width(self):
        def events(token):
            return normalize_events("hex " + token.hex() + "\n", "2.7", reference=False)

        self.assertEqual(events(b"#x00AF"), events(b"#x00af"))
        self.assertNotEqual(events(b"#x0a"), events(b"#xa"))

    def test_admission_audit_is_bound_to_tool_identity_and_actual_input(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            case = root / "2.7-sample"
            case.mkdir()
            (case / "input.smt2").write_text("input")
            sha = hashlib.sha256(b"input").hexdigest()
            (case / "dolmen.json").write_text(
                json.dumps({"exit": 0, "stderr": "Shadowing"})
            )
            tools = {
                name: {"sha256": "pinned", "version": "version"}
                for name in ("blazing", "dolmen")
            }
            row = {
                "version": "2.7",
                "fixture": "sample",
                "input_sha256": sha,
                "failures": ["dolmen-typing-verdict"],
            }
            audit = {
                **row,
                "observed": {"dolmen": {"exit": 0, "stderr_contains": "Shadowing"}},
                "classification": "permissive-validator-policy",
                "basis": "reviewed policy",
            }
            catalog = {"records": [audit], "reference_tools": tools, "scope": "test"}
            raw = {"rows": [row]}
            result = classify(raw, {"tools": tools}, root, catalog)
            self.assertEqual(result["unresolved"], 0)
            changed = {
                "tools": {
                    **tools,
                    "dolmen": {"sha256": "different", "version": "version"},
                }
            }
            self.assertGreater(classify(raw, changed, root, catalog)["unresolved"], 0)
            (case / "input.smt2").write_text("different input")
            self.assertEqual(
                classify(raw, {"tools": tools}, root, catalog)["unresolved"], 1
            )

    def test_even_a_catalog_entry_cannot_waive_a_primo_failure(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            case = root / "2.7-sample"
            case.mkdir()
            (case / "input.smt2").write_text("input")
            row = {
                "version": "2.7",
                "fixture": "sample",
                "input_sha256": hashlib.sha256(b"input").hexdigest(),
                "failures": ["primo_events-verdict"],
            }
            tools = {
                name: {"sha256": "pinned", "version": "version"}
                for name in ("blazing", "dolmen")
            }
            catalog = {
                "reference_tools": tools,
                "scope": "test",
                "records": [
                    {
                        **row,
                        "observed": {},
                        "classification": "must-not-pass",
                        "basis": "test",
                    }
                ],
            }
            result = classify({"rows": [row]}, {"tools": tools}, root, catalog)
            self.assertEqual(result["unresolved"], 1)
            row["failures"] = ["event-content"]
            catalog["records"][0]["failures"] = ["event-content"]
            result = classify({"rows": [row]}, {"tools": tools}, root, catalog)
            self.assertEqual(result["unresolved"], 1)


if __name__ == "__main__":
    unittest.main()
