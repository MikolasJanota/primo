"""Proof-local Real ITE abbreviations, including an optional Carcara replay."""

import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[2] / "scripts/qualification/source_prefix")
)
from alethe_definitions import proof_definitions, write_fragment

SOURCE = """(set-logic QF_LRA)
(declare-const g Bool)
(declare-const |x y| Real)
(assert (<= (ite g (ite g |x y| 0.0) 4.0) 2.0))
(assert (not (<= (ite g (ite g |x y| 0.0) 4.0) 2.0)))
(check-sat)
"""
DEFS = """(:define-real $inner (ite g |x y| 0))
(:define-real $outer (ite g $inner 4))
"""
CLAUSES = b"""(assume a (<= $outer 2.0))
(assume b (not (<= $outer 2.0)))
(step end (cl) :rule resolution :premises (a b))
"""


class AletheDefinitionsTests(unittest.TestCase):
    def test_freshness_and_dependency_order(self):
        for definitions in (
            "(:define-real |x y| (ite g 0 1))",
            "(:define-real |$inner| (ite g 0 1))\n" + DEFS,
            "\n".join(reversed(DEFS.splitlines())),
            "(:define-real $inner (ite g $inner 0))",
        ):
            with self.subTest(definitions=definitions), self.assertRaises(ValueError):
                proof_definitions(SOURCE, definitions)

    def test_empty_header_and_exact_body(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "source").write_text(SOURCE)
            (d / "clauses").write_bytes(CLAUSES)
            for records in ("", DEFS):
                (d / "defs").write_text(records)
                out = io.BytesIO()
                write_fragment(d / "source", d / "defs", d / "clauses", out)
                header = (
                    b"(define-fun $inner () Real (ite g |x y| 0.0))\n"
                    b"(define-fun $outer () Real (ite g $inner 4.0))\n"
                    if records
                    else b""
                )
                self.assertEqual(out.getvalue(), header + CLAUSES)

    @unittest.skipUnless(
        os.environ.get("CARCARA"), "set CARCARA for external proof checking"
    )
    def test_original_and_damaged_bindings(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            source, proof = d / "original.smt2", d / "proof.alethe"
            source.write_text(SOURCE)
            for records, expected, diagnostic in (
                (DEFS, "valid", ""),
                ("", "invalid", "is not defined"),
                (DEFS.replace("g $inner 4", "g 4 $inner"), "invalid", "premises"),
            ):
                with self.subTest(expected=expected, records=records):
                    header = "".join(proof_definitions(SOURCE, records)).encode()
                    proof.write_bytes(header + CLAUSES)
                    run = subprocess.run(
                        [
                            os.environ["CARCARA"],
                            "check",
                            "--allow-int-real-subtyping",
                            proof,
                            source,
                        ],
                        check=False,
                        capture_output=True,
                        text=True,
                        timeout=30,
                    )
                    self.assertEqual(run.stdout.strip(), expected, run.stderr)
                    self.assertEqual(run.returncode, 0 if expected == "valid" else 1)
                    self.assertIn(diagnostic, run.stderr)
