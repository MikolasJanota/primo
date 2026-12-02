"""Keep the newline comparison diagnostic even when a reference rejects input."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import check_smtlib_newlines as gate


class NewlineComparisonTests(unittest.TestCase):
    def test_fixture_preserves_three_distinct_names_under_every_layout(self):
        for separator in ("\r", "\n", "\r\n"):
            text = gate.fixture(separator)
            for name in ("|p\rq|", "|p\nq|", "|p\r\nq|"):
                self.assertIn("(declare-fun " + name + " () Bool)", text)
            self.assertIn("(assert (and |p\rq| (not |p\nq|) |p\r\nq|))", text)

    def test_reference_errors_and_wrong_answers_are_retained(self):
        for stdout, stderr, code, expected in (
            (b"sat\nunsat\nsat\n", b"", 0, "ok"),
            (b'sat\n(error "rejected")\n', b"diagnostic\r\n", 0, "error"),
            (b"sat\nunsat\nsat\n", b"late failure", 1, "error"),
            (b"unsat\n", b"", 0, "wrong-answer"),
            (b"", b"signal", -11, "crash"),
        ):
            with (
                tempfile.TemporaryDirectory() as temporary,
                patch.object(
                    gate.subprocess,
                    "run",
                    return_value=subprocess.CompletedProcess(
                        ["fixture"],
                        code,
                        stdout,
                        stderr,
                    ),
                ),
            ):
                directory = Path(temporary) / "case"
                row = gate.observe(["fixture"], directory, ["sat", "unsat", "sat"])
                self.assertEqual(row["status"], expected)
                self.assertEqual((directory / "stdout").read_bytes(), stdout)
                self.assertEqual((directory / "stderr").read_bytes(), stderr)


if __name__ == "__main__":
    unittest.main()
