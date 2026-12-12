"""Public proof output and fail-closed publication through the native CLI."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(
    all(os.environ.get(k) for k in ("PRIMO", "CADICAL", "CARCARA")),
    "set PRIMO, CADICAL and CARCARA for checked proof export",
)
class CheckedAletheCli(unittest.TestCase):
    def test_checked_proof_and_failure_controls(self):
        # Metadata contains SMT-escaped quotes and a semicolon. The quoted numeric
        # variable and the bare numeral must remain distinct in the proof.
        unsat = (
            '(set-logic QF_LRA)(set-info :source "a ""; (check-sat)""")'
            "(declare-const |286| Real)"
            "(assert (let ((t |286|)) (< t 286)))"
            "(assert (>= |286| 286))(check-sat)"
        )
        sat = unsat.replace("(< t 286)", "(<= t 286)")
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            proof = directory / "checked proof.alethe"
            original = directory / "original.smt2"
            original.write_text(unsat)
            command = [os.environ["PRIMO"], "--export-alethe", str(proof)]

            def invoke(*args, stdin=None, **env):
                return subprocess.run(
                    [*command, *args],
                    input=stdin,
                    capture_output=True,
                    text=True,
                    env=os.environ | env,
                    timeout=90,
                    check=False,
                )

            result = invoke(original)
            self.assertEqual(
                (result.returncode, result.stdout.strip()), (0, "unsat"), result.stderr
            )
            checker = [
                os.environ["CARCARA"],
                "check",
                "--allow-int-real-subtyping",
                "--expand-let-bindings",
                proof,
                original,
            ]
            checked = subprocess.run(
                checker, capture_output=True, text=True, timeout=30, check=False
            )
            self.assertEqual((checked.returncode, checked.stdout.strip()), (0, "valid"))
            saved = proof.read_bytes()
            self.assertNotEqual(invoke(original).returncode, 0)
            self.assertEqual(proof.read_bytes(), saved)
            proof.unlink()
            result = invoke(stdin=sat)
            self.assertEqual(
                (result.returncode, result.stdout.strip()), (0, "sat"), result.stderr
            )
            self.assertFalse(proof.exists())
            for response in ("holey", "invalid", "valid"):
                # Even a printed 'valid' is insufficient after a checker error.
                fake = directory / "checker"
                status = 1 if response == "valid" else 0
                fake.write_text(f"#!/bin/sh\necho {response}\nexit {status}\n")
                fake.chmod(0o700)
                with self.subTest(response=response):
                    self.assertNotEqual(
                        invoke(original, CARCARA=str(fake)).returncode, 0
                    )
                    self.assertFalse(proof.exists())
            self.assertNotEqual(invoke(stdin=unsat + "(check-sat)").returncode, 0)
            self.assertFalse(proof.exists())
            self.assertNotEqual(
                invoke(stdin=sat + "(set-info :status sat)").returncode, 0
            )
            self.assertFalse(proof.exists())
