"""Opt-in two-value proof production through the checked CLI."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[2] / "scripts/qualification/uf_swap"


@unittest.skipUnless(
    os.getenv("PRIMO") and os.getenv("CARCARA"), "set PRIMO and CARCARA"
)
class SymmetryAlethe(unittest.TestCase):
    def test_detect_and_discharge(self):
        original = (FIXTURES / "exclusion.smt2").read_text()
        lines = original.splitlines()
        reordered = (
            "\n".join(
                lines[:5]
                + [lines[7].replace("a b", "b a"), lines[6], lines[5], lines[8]]
            )
            .replace(" a ", " primo!p ")
            .replace(" a)", " primo!p)")
        )
        for text in (original, reordered):
            with self.subTest(text=text), tempfile.TemporaryDirectory() as tmp:
                src, pf = Path(tmp) / "input.smt2", Path(tmp) / "proof"
                src.write_text(text)
                args = [
                    os.environ["PRIMO"],
                    "--export-alethe",
                    pf,
                    "--uf-symmetry-breaking",
                    src,
                ]
                denied = subprocess.run(
                    args,
                    env=dict(os.environ, CARCARA="/bin/false"),
                    check=False,
                    capture_output=True,
                    timeout=45,
                )
                self.assertEqual(denied.returncode, 1)
                self.assertIn(b"Carcara rejected", denied.stderr)
                self.assertFalse(pf.exists())
                result = subprocess.run(
                    args, check=False, capture_output=True, timeout=45
                )
                self.assertEqual(
                    (result.returncode, result.stdout), (0, b"unsat\n"), result.stderr
                )
                proof = pf.read_text()
                self.assertEqual(proof.count("(assume "), 3)
                self.assertEqual(proof.count("(anchor "), 1)
                self.assertEqual(proof.count(":rule forall_inst "), 2)
                check = subprocess.run(
                    [os.environ["CARCARA"], "check", "--strict-parsing", pf, src],
                    check=False,
                    capture_output=True,
                    timeout=45,
                )
                self.assertEqual(
                    (check.returncode, check.stdout.strip()),
                    (0, b"valid"),
                    check.stderr,
                )
                self.assertEqual(src.read_text(), text)

    def test_unsupported_no_publication(self):
        text = (FIXTURES / "exclusion.smt2").read_text()
        for case in (
            (FIXTURES / "coincident.smt2").read_text(),
            text.replace("(=> (= b t) (= a t))", "true"),
            text.replace("(check-sat)", "(check-sat)(check-sat)"),
            text.replace("(check-sat)", "(assert true)(check-sat)"),
        ):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                pf = Path(tmp) / "proof"
                result = subprocess.run(
                    [
                        os.environ["PRIMO"],
                        "--uf-symmetry-breaking",
                        "--export-alethe",
                        pf,
                    ],
                    input=case.encode(),
                    check=False,
                    capture_output=True,
                    timeout=45,
                )
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(b"expected a single symmetric", result.stderr)
                self.assertFalse(pf.exists())
