import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from check_smtlib_versions import cases, classify


class VersionGateTests(unittest.TestCase):
    def test_generated_matrix_is_reproducible_and_common_grammar(self):
        generated = list(cases(1000, 17))
        self.assertEqual(generated, list(cases(1000, 17)))
        self.assertEqual(
            len({(case["version"], case["strict"]) for case in generated}), 8
        )
        for case in generated:
            self.assertTrue(case["input"].startswith("(set-info :smt-lib-version "))
            self.assertNotIn("(declare-const ", case["input"])

    def test_answer_before_nonzero_exit_does_not_pass(self):
        for code, status in [(2, "process-error"), (-11, "crash"), (None, "timeout")]:
            self.assertEqual(
                classify({"exit": code, "stdout": "sat\n"}, ["sat"]), status
            )

    def test_wrong_answer_and_error_are_separate(self):
        self.assertEqual(
            classify({"exit": 0, "stdout": "unsat\n"}, ["sat"]), "wrong-answer"
        )
        self.assertEqual(
            classify({"exit": 2, "stdout": '(error "bad")\n'}, ["sat"]),
            "parser-or-type-error",
        )


if __name__ == "__main__":
    unittest.main()
