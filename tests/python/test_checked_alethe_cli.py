"""Public proof output and fail-closed publication through the native CLI."""

import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path


@unittest.skipUnless(
    all(os.environ.get(k) for k in ("PRIMO", "CADICAL", "CARCARA")),
    "set PRIMO, CADICAL and CARCARA for checked proof export",
)
class CheckedAletheCli(unittest.TestCase):
    def test_nary_lra_on_original_file(self):
        # Each contradiction depends on an operand beyond the first two.
        cases = [
            ("8", term)
            for term in (
                "(= x x 7)",
                "(distinct x 7 6 x)",
                "(= p p false)",
                "(distinct p false p)",
                "(not (=> p p p p))",
                "(not (= (+ x 2 3) 13))",
                "(not (= (- x 2 3) 3))",
                "(not (= (* x 2 3) 48))",
                "(not (= (/ x 2 2 2) 1))",
                "(not (xor p p p))",
                "(< 1 x 7)",
                "(<= 1 2 x 7)",
                "(> 9 x 10)",
                "(>= 10 9 x 10)",
            )
        ]
        # A source decimal and the solved equality must have the same pivot.
        cases.append(("0.001", "(not (<= 0.0 x 0.001 17.00))"))
        for value, term in cases:
            with self.subTest(term=term), tempfile.TemporaryDirectory() as tmp:
                original = Path(tmp) / "input.smt2"
                proof = Path(tmp) / "checked.alethe"
                data = (
                    "(set-logic QF_LRA)\r\n(set-info :source |unchanged|)\r\n"
                    "(declare-const x Real)(declare-const p Bool)"
                    f"(assert (= x {value}))(assert p)(assert {term})(check-sat)(exit)\r\n"
                ).encode()
                original.write_bytes(data)
                result = subprocess.run(
                    [
                        os.environ["PRIMO"],
                        "--quiet",
                        "--export-alethe",
                        proof,
                        original,
                    ],
                    capture_output=True,
                    timeout=45,
                    check=False,
                )
                self.assertEqual(
                    (result.returncode, result.stdout.strip()),
                    (0, b"unsat"),
                    result.stderr,
                )
                checked = subprocess.run(
                    [
                        os.environ["CARCARA"],
                        "check",
                        "--allow-int-real-subtyping",
                        "--expand-let-bindings",
                        "--apply-function-defs",
                        proof,
                        original,
                    ],
                    capture_output=True,
                    timeout=45,
                    check=False,
                )
                self.assertEqual(
                    (checked.returncode, checked.stdout.strip()),
                    (0, b"valid"),
                    checked.stderr,
                )
                self.assertEqual(original.read_bytes(), data)

    def test_nary_assumption_matching(self):
        # Keep the input fixed and require rejection at the assumption
        # before the checker can reach the resolution step.
        for wide, precise, damaged in [
            ("(xor p q r)", "(xor (xor p q) r)", "(xor p q)"),
            ("(< x y z)", "(and (< x y) (< y z))", "(and (< x y) (< x z))"),
            ("(= (/ x 2 3) y)", "(= (/ (/ x 2) 3) y)", "(= (/ x (/ 2 3)) y)"),
        ]:
            with self.subTest(term=wide), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "original.smt2"
                proof = Path(tmp) / "test.alethe"
                path.write_text(
                    "(set-logic QF_LRA)"
                    "(declare-const p Bool)(declare-const q Bool)(declare-const r Bool)"
                    "(declare-const x Real)(declare-const y Real)(declare-const z Real)"
                    f"(assert {wide})(assert (not {precise}))(check-sat)"
                )
                for assumption in (precise, damaged):
                    proof.write_text(
                        f"(assume i {assumption})(assume j (not {precise}))"
                        "(step e (cl) :rule resolution :premises (i j))"
                    )
                    check = subprocess.run(
                        [
                            os.environ["CARCARA"],
                            "check",
                            "--allow-int-real-subtyping",
                            proof,
                            path,
                        ],
                        capture_output=True,
                        timeout=45,
                        check=False,
                    )
                    if assumption == precise:
                        self.assertEqual(
                            (check.returncode, check.stdout.strip()),
                            (0, b"valid"),
                            check.stderr,
                        )
                    else:
                        self.assertEqual(
                            (check.returncode, check.stdout.strip()),
                            (1, b"invalid"),
                            check.stderr,
                        )
                        self.assertIn(b"assume", check.stderr)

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
                "--apply-function-defs",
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


@unittest.skipUnless(
    all(os.environ.get(k) for k in ("PRIMO", "CADICAL", "CARCARA")),
    "requires Primo and the two external proof tools",
)
class NativeCheckedAletheCli(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        for name in ("cadical", "carcara"):
            (self.bin / name).symlink_to(Path(os.environ[name.upper()]).resolve())
        self.env = os.environ | {
            "PATH": str(self.bin),
            "CADICAL": "cadical",
            "CARCARA": "carcara",
        }
        self.proof = self.root / "published"
        self.command = [
            str(Path(os.environ["PRIMO"]).resolve()),
            "--export-alethe",
            self.proof,
        ]
        self.original = self.root / "original.smt2"
        self.original.write_text(
            "(set-logic QF_LRA)(declare-const |286| Real)"
            "(assert (let ((x |286|)) (let ((x 286) (y x)) (< y x))))"
            "(assert (>= |286| 286))(check-sat)"
        )

    def run_export(self, *args, stdin=None, **env):
        return subprocess.run(
            self.command + list(args),
            env=self.env | env,
            capture_output=True,
            input=stdin,
            text=True,
            timeout=100,
            check=False,
        )

    def tool(self, name, script):
        tool = self.root / name
        tool.write_text("#!/bin/sh\n" + script)
        tool.chmod(0o700)
        return str(tool)

    def test_nullary_definition_scope(self):
        # Exercise nested definitions and a local binding in the original.
        # The C++ test checks capture avoidance independently of the checker.
        prefix = (
            "(set-logic QF_LRA)(declare-const x Real)"
            "(define-fun |inner value| () Real (+ x 1.0))"
            "(define-fun outer () Real (* 2.0 |inner value|))"
            "(assert (let ((limit 4.0)) (> outer limit)))"
        )
        result = self.run_export(stdin=prefix + "(assert (<= x 1.0))(check-sat)")
        self.assertEqual(
            (result.returncode, result.stdout.strip()), (0, "unsat"), result.stderr
        )
        self.proof.unlink()
        result = self.run_export(
            stdin=prefix + "(assert (let ((outer 0.0)) (= outer 0.0)))(check-sat)"
        )
        self.assertEqual(
            (result.returncode, result.stdout.strip()), (0, "sat"), result.stderr
        )
        self.assertFalse(self.proof.exists())

    def test_scoped_source_and_prepared_fallback(self):
        result = self.run_export(stdin=self.original.read_text())
        self.assertEqual(
            (result.returncode, result.stdout.strip()), (0, "unsat"), result.stderr
        )
        self.assertNotIn("prepared.r", self.proof.read_text())
        self.proof.unlink()
        conditional = (
            Path(__file__).resolve().parents[2]
            / "benchmarks/smoke/source-prefix/term-ite.smt2"
        )
        # Reject only the first route if it reaches checking. The actual checker
        # must accept the prepared candidate against the unmodified input.
        checker = self.tool(
            "checker",
            'if /bin/grep -q "prepared.r" "$5"; then exec "$REAL_CARCARA" "$@"; fi\n'
            "echo invalid\n",
        )
        self.env.pop("PRIMO_ALETHE_INCREMENTAL", None)
        self.env.update(
            CARCARA=checker,
            REAL_CARCARA=str(self.bin / "carcara"),
            PRIMO_ALETHE_PROFILE="1",
        )
        proofs = {}
        for mode in (None, "0", "1"):
            with self.subTest(mode=mode):
                override = {} if mode is None else {"PRIMO_ALETHE_INCREMENTAL": mode}
                result = self.run_export(conditional, **override)
                if mode == "1" and "requires CaDiCaL 3 tracer headers" in result.stderr:
                    self.assertNotEqual(result.returncode, 0)
                    self.assertFalse(self.proof.exists())
                    continue
                self.assertEqual(
                    (result.returncode, result.stdout.strip()),
                    (0, "unsat"),
                    result.stderr,
                )
                self.assertIn("prepared.r", self.proof.read_text())
                proofs[mode] = (
                    self.proof.read_bytes(),
                    "incremental sessions=1 " in result.stderr,
                )
                self.proof.unlink()
        self.assertFalse(proofs["0"][1])
        if "1" in proofs:
            self.assertTrue(proofs["1"][1])
        self.assertEqual(proofs[None], proofs.get("1", proofs["0"]))

    def test_xor_negative_rules(self):
        for left, right, rule in (
            ("(not a)", "b", "xor_neg1"),
            ("a", "(not b)", "xor_neg2"),
        ):
            with self.subTest(rule=rule):
                result = self.run_export(
                    stdin=(
                        "(set-logic QF_LRA)(declare-const a Bool)(declare-const b Bool)"
                        f"(assert (not (xor a b)))(assert {left})(assert {right})(check-sat)"
                    )
                )
                self.assertEqual(
                    (result.returncode, result.stdout.strip()),
                    (0, "unsat"),
                    result.stderr,
                )
                self.assertIn(rule, self.proof.read_text())
                self.proof.unlink()

    def test_malformed_trace_and_timeout(self):
        fake = self.tool(
            "bad-cadical", 'for last do :; done\necho "1 0 -1 0" > "$last"\nexit 20\n'
        )
        self.assertNotEqual(self.run_export(self.original, CADICAL=fake).returncode, 0)
        self.assertFalse(self.proof.exists())
        slow = self.tool("sleeping-cadical", "exec /bin/sleep 45\n")
        self.assertNotEqual(self.run_export(self.original, CADICAL=slow).returncode, 0)
        self.assertFalse(self.proof.exists())

    def test_concurrent_publication_and_cancel(self):
        with (
            subprocess.Popen(
                self.command + [self.original], env=self.env, stdout=subprocess.PIPE
            ) as first,
            subprocess.Popen(
                self.command + [self.original], env=self.env, stdout=subprocess.PIPE
            ) as second,
        ):
            outputs = [p.communicate(timeout=90)[0] for p in (first, second)]
            self.assertEqual(sum(p.returncode == 0 for p in (first, second)), 1)
            self.assertIn(b"unsat\n", outputs)
        self.proof.unlink()
        slow = self.tool(
            "blocking-cadical", 'echo ready > "$MARKER"\nexec /bin/sleep 60\n'
        )
        marker = self.root / "ready"

        with subprocess.Popen(
            self.command + [self.original],
            env=self.env | {"CADICAL": slow, "MARKER": str(marker)},
        ) as p:
            deadline = time.monotonic() + 20
            while (
                not marker.exists() and time.monotonic() < deadline and p.poll() is None
            ):
                time.sleep(0.01)
            p.terminate()
            p.wait(timeout=5)
            self.assertTrue(marker.exists())
            self.assertFalse(self.proof.exists())
