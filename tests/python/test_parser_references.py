"""Protect independent normalization and rejection-vs-crash classification."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from check_parser_references import matches_verdict, normalize_events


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


if __name__ == "__main__":
    unittest.main()
