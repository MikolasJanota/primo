"""Checked Boolean closure of prepared EUF fragments."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from complete_uf_alethe import complete, derive, source_assertions


class CompleteUf(unittest.TestCase):
    @patch("complete_uf_alethe.subprocess.run")
    def test_source_reader_preserves_application_error(self, run):
        commands = [["assert", ["let", [["x", "a"]], ["distinct", "x", "b"]]]]
        run.return_value.returncode = 1
        run.return_value.stderr = "/tmp/source:11: expected declared object function\n"
        with self.assertRaisesRegex(
            ValueError, "--expand-lets: 11: expected declared object function"
        ):
            source_assertions(commands, Path("/tmp/source"), "reader")
        run.return_value.stderr = ""
        with self.assertRaisesRegex(ValueError, "--expand-lets: exit 1"):
            source_assertions(commands, Path("/tmp/source"), "reader")

    def test_skip_irrelevant_and_already_satisfied_hints(self):
        emitted = []

        def emit(left, right, clause):
            emitted.append((left, right, clause))
            return "r0"

        # Falsifying (not p or q or r) already makes p true.
        hints = [("p", (1,)), ("unused", (4,)), ("c", (-1, 2, 5)), ("n", (-5,))]
        self.assertEqual(derive((-1, 2, 3), hints, emit), ("r0", (-1, 2)))
        self.assertEqual(emitted, [("n", "c", (-1, 2))])

    def test_reject_incomplete_or_nonunit_hints(self):
        for clause in ((1,), (1, 2)):
            with self.assertRaises(ValueError):
                derive((), [("a", clause)], self.fail)

    @unittest.skipUnless(
        all(os.environ.get(k) for k in ("PRIMO_ALETHE_UM", "CADICAL", "CARCARA")),
        "needs the complete EUF toolchain",
    )
    def test_replay_without_sat_binary(self):
        import subprocess

        um = Path(os.environ["PRIMO_ALETHE_UM"])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stmt, frag, proof, ax, ch, sol = (
                root / s for s in ("stmt", "frag", "proof", "ax", "ch", "s.ump")
            )
            frag.write_text("")
            subprocess.run(
                [um / "build-axioms", "--fragment", "equality", ax], check=True
            )
            for problem in (
                "(assert false)",
                (
                    "(declare-fun p () Bool)(declare-fun q () Bool)"
                    "(assert (or p q))(assert (or (not p) q))"
                    "(assert (or p (not q)))(assert (or (not p) (not q)))"
                ),
            ):
                stmt.write_text(
                    "(set-logic QF_UF)(set-info :primo-input-refs true)"
                    + problem
                    + "(check-sat)"
                )
                complete(
                    stmt, frag, proof, os.environ["CADICAL"], os.environ["CARCARA"]
                )
                subprocess.run(
                    [um / "smt/build-challenge", ax, stmt, ch, "--prepared"], check=True
                )
                cmd = [
                    um / "smt/translate-alethe-uf",
                    stmt,
                    proof,
                    sol,
                    "--complete",
                    "--replay",
                    ch,
                    "--cadical",
                    "/nonexistent",
                ]
                subprocess.run(cmd, check=True)
            valid = sol.read_bytes()
            text = proof.read_text()
            for bad in (
                text.replace("(cl p q)", "(cl q p)", 1),
                text[: text.index("(step r0 ")]
                + "(step r0 (cl) :rule resolution :premises (c0 c0))",
            ):
                self.assertNotEqual(text, bad)
                proof.write_text(bad)
                self.assertNotEqual(subprocess.run(cmd, check=False).returncode, 0)
                self.assertEqual(valid, sol.read_bytes())
