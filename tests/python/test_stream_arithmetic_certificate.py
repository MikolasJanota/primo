"""Exercise pipe transport, certificate selection, and post-answer failures."""

import io
import json
import os
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from certificate_cnf_statement import write_cnf_statement
from micromath_stress import digest
from stream_arithmetic_certificate import (
    MEMORY_BYTES,
    PrefixRecorder,
    certificate_chunks,
    limited,
    replay_case,
    unresolved_cases,
)

ROOT = Path(__file__).resolve().parents[2]
CERTIFICATE = """(primo-conflicts
  (version 3)
  (logic QF_LIA)
  (signature (declare-fun |x\n;()| () Int))
  (cnf (clause false))
  (conflicts (conflict-lia ((<= |x\n;()| 0) 1))))
"""


class StreamingTests(unittest.TestCase):
    def test_only_unresolved_and_replay_hashes_match(self):
        coverage = ROOT / "docs/coverage"
        ledger = json.loads(
            (coverage / "full-arithmetic-certificates-20261108.json").read_text()
        )
        replay = json.loads(
            (coverage / "remaining-checker-replay-20261110.json").read_text()
        )
        rows = unresolved_cases(ledger, replay)
        self.assertEqual(len(rows), 581)
        self.assertFalse(any(row["status"] == "verified" for row in rows))
        replay["rows"][0]["case"]["input_sha256"] = "incorrect"
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            unresolved_cases(ledger, replay)

    def test_prefix_lookahead_and_unicode_transport(self):
        # Quoted symbols may contain section-looking syntax and newlines.
        for certificate, logic in (
            (CERTIFICATE, "QF_LIA"),
            (
                CERTIFICATE.replace("version 3", "version 2")
                .replace("QF_LIA", "QF_LRA")
                .replace("Int", "Real")
                .replace("|x", "|λx"),
                "QF_LRA",
            ),
        ):
            source, prefix, statement = (
                io.StringIO(certificate),
                io.StringIO(),
                io.StringIO(),
            )
            counts = write_cnf_statement(
                PrefixRecorder(source, prefix), statement, logic, prefix_only=True
            )
            self.assertEqual(counts["clauses"], 1)
            self.assertNotIn("conflict-lia", prefix.getvalue())
            transported = "".join(certificate_chunks(prefix, source, logic))
            expected = (
                certificate.replace("(version 3)", "(version 2)", 1)
                if logic == "QF_LIA"
                else certificate
            )
            self.assertEqual(transported, expected)
            self.assertTrue(statement.getvalue().endswith("(check-sat)\n"))

    def test_process_limits(self):
        command = limited(["tool"])
        self.assertIn(f"--as={5 * 1024**3}", command)
        self.assertEqual(MEMORY_BYTES, 5368709120)
        self.assertIn("--fsize=unlimited", command)
        self.assertIn("--cpu=unlimited", command)

    def fake_replay(self, root, native_exit=0, producer_exit=0, saved_input=False):
        tools = root / "tools"
        (tools / "smt").mkdir(parents=True)
        corpus = root / "corpus"
        corpus.mkdir()
        source = corpus / "example.smt2"
        source.write_text("(set-logic QF_LIA)\n(assert false)\n(check-sat)\n")
        fake = tools / "fake.py"
        fake.write_text(
            "#!" + sys.executable + "\n"
            "import os, pathlib, sys\n"
            "name=pathlib.Path(sys.argv[0]).name\n"
            "if name=='primo':\n"
            f" with open(sys.argv[sys.argv.index('--export-cnf')+1], 'w') as out: out.write({CERTIFICATE!r})\n"
            f" print('unsat'); sys.exit({native_exit})\n"
            "elif name=='build-axioms': pathlib.Path(sys.argv[-1]).write_text('axioms')\n"
            "elif name=='build-lia-challenge':\n"
            " data=pathlib.Path(sys.argv[-2]).read_text()\n"
            " assert '(check-sat)' in data and 'conflict-lia' not in data\n"
            " pathlib.Path(sys.argv[-1]).write_text('challenge')\n"
            "elif name=='prove-lia':\n"
            " data=sys.stdin.read()\n"
            f" assert data=={CERTIFICATE.replace('(version 3)', '(version 2)', 1)!r}\n"
            f" print('proof'); sys.exit({producer_exit})\n"
            "elif name=='check-solution':\n"
            " assert sys.stdin.read()=='proof\\n'\n"
            " print('challenge proven')\n"
        )
        fake.chmod(0o755)
        for name in (
            "primo",
            "cadical",
            "build-axioms",
            "smt/build-lia-challenge",
            "smt/prove-lia",
            "check-solution",
        ):
            (tools / name).symlink_to(fake)
        args = Namespace(
            out=root / "out",
            corpus=corpus,
            solver=tools / "primo",
            cadical=tools / "cadical",
            micromath=tools,
            workflow_git="test",
            native_git="test",
            checker_git="test",
        )
        case = {
            "logic": "QF_LIA",
            "file": "example.smt2",
            "input_sha256": digest(source),
            "status": "export_error",
        }
        if saved_input:
            snapshot = root / "saved/QF_LIA/shard-7/run/003"
            snapshot.mkdir(parents=True)
            (snapshot / "input.smt2").write_bytes(source.read_bytes())
            case.update(shard=7, index=3)
            args.saved_sweep = root / "saved"
            args.corpus = None
        with patch.dict(os.environ, {"SLURM_JOB_ID": "unit-test-fake-processes"}):
            return replay_case(args, case)

    def test_complete_pipe_with_no_certificate_or_proof_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = self.fake_replay(root)
            self.assertEqual(result["status"], "verified", result)
            self.assertEqual(result["reference_check"], "skipped")
            self.assertEqual(result["limits"]["external_stage_seconds"], None)
            self.assertFalse(list((root / "out").glob("*.sexp")))
            self.assertFalse(list((root / "out").glob("*.ump")))

    def test_reuse_frozen_input_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.fake_replay(Path(directory), saved_input=True)
            self.assertEqual(result["status"], "verified", result)

    def test_post_answer_native_crash_overrides_valid_proof(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.fake_replay(Path(directory), native_exit=7)
            self.assertEqual(result["status"], "process_error", result)
            self.assertEqual(result["exit_codes"]["native"], 7)

    def test_producer_failure_overrides_kernel_message(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.fake_replay(Path(directory), producer_exit=6)
            self.assertEqual(result["status"], "process_error", result)
            self.assertEqual(result["exit_codes"]["producer"], 6)


if __name__ == "__main__":
    unittest.main()
