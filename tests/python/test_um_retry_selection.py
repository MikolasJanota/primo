"""Saved-pair preparation must preserve identities and reject unsafe inputs."""

import copy
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from prepare_um_retry_selection import prepare


class RetrySelectionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        (self.root / "native").write_bytes(b"saved certificate")
        (self.root / "statement").write_bytes(b"saved CNF")
        self.case = {
            "logic": "QF_LIA", "file": "case.smt2", "input_sha256": "input",
            "mode": "proof",
            "native": {"path": "native", "bytes": 17,
                       "sha256": hashlib.sha256(b"saved certificate").hexdigest()},
            "statement": {"path": "statement", "bytes": 9},
        }

    def test_pins_statement_without_mutating_source(self):
        selection = {"cases": [self.case]}
        before = copy.deepcopy(selection)
        result = prepare(selection, self.root)
        self.assertEqual(result["cases"][0]["statement"]["sha256"],
                         hashlib.sha256(b"saved CNF").hexdigest())
        self.assertEqual(result["cases"][0]["native"], self.case["native"])
        self.assertFalse(result["native_solver_rerun"])
        self.assertEqual(selection, before)

    def test_changed_native_rejected(self):
        (self.root / "native").write_bytes(b"other certificate")
        with self.assertRaises(ValueError):
            prepare({"cases": [self.case]}, self.root)

    def test_probe_rejected(self):
        self.case["mode"] = "challenge_only"
        with self.assertRaisesRegex(ValueError, "complete proof"):
            prepare({"cases": [self.case]}, self.root)

    def test_escape_rejected(self):
        self.case["native"]["path"] = "../native"
        with self.assertRaisesRegex(ValueError, "escapes"):
            prepare({"cases": [self.case]}, self.root)

    def test_duplicate_rejected(self):
        with self.assertRaisesRegex(ValueError, "distinct"):
            prepare({"cases": [self.case, self.case]}, self.root)

    def test_multiple_derived_statements_rejected(self):
        self.case["derive_statement"] = True
        other = copy.deepcopy(self.case)
        other["file"] = "other.smt2"
        with self.assertRaisesRegex(ValueError, "one statement"):
            prepare({"cases": [self.case, other]}, self.root, "derived")

    def test_derives_complete_statement_from_native(self):
        native = (b"(primo-conflicts (version 3) (logic QF_LIA) "
                  b"(signature (declare-fun x () Int)) "
                  b"(cnf (clause (<= x 0))) (conflicts))")
        (self.root / "native").write_bytes(native)
        self.case["native"].update(bytes=len(native),sha256=hashlib.sha256(native).hexdigest())
        self.case.pop("statement")
        self.case["derive_statement"] = True
        result = prepare({"cases": [self.case]}, self.root, "derived")
        statement = result["cases"][0]["statement"]
        text = (self.root / statement["path"]).read_text()
        self.assertTrue(text.endswith("(check-sat)\n"))
        self.assertEqual(result["cases"][0]["derived_statement"]["clauses"],1)
        self.assertEqual(statement["sha256"],hashlib.sha256(text.encode()).hexdigest())

    def test_incomplete_native_does_not_leave_statement(self):
        native = b"(primo-conflicts (version 3) (logic QF_LIA) (signature) (cnf)"
        (self.root / "native").write_bytes(native)
        self.case["native"].update(bytes=len(native),sha256=hashlib.sha256(native).hexdigest())
        self.case.pop("statement")
        self.case["derive_statement"] = True
        with self.assertRaisesRegex(ValueError,"incomplete"):
            prepare({"cases": [self.case]},self.root,"derived")
        self.assertFalse((self.root / "derived/exported-cnf.smt2").exists())


if __name__ == "__main__":
    unittest.main()
