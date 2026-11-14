#!/usr/bin/env python3
"""The paired replay must not accept an answer followed by a failing exit."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from replay_native_export_failures import classify, run_native


class ClassificationTest(unittest.TestCase):
    def test_exit_status_precedes_answer(self):
        stats = {":export.final-write.us": 1}
        self.assertEqual(classify(2, ["unsat"], stats), "native_error")
        self.assertEqual(classify(-6, ["sat"], stats), "native_error")
        self.assertEqual(classify(0, ["unsat"], stats), "exported")

    def test_completion_is_required(self):
        self.assertEqual(classify(0, ["unsat"], {}), "invalid_result")
        self.assertEqual(classify(0, ["unknown"], {}), "native_incomplete")
        self.assertEqual(classify(0, ["sat"], {}), "wrong_answer")

    def test_child_exit_and_resource_accounting(self):
        with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as error:
            code, usage = run_native(
                [sys.executable, "-c", "print('unsat'); raise SystemExit(2)"],
                output,
                error,
            )
            output.seek(0)
            self.assertEqual(output.read().strip(), b"unsat")
            self.assertEqual(code, 2)
            self.assertEqual(classify(code, ["unsat"], {}), "native_error")
            self.assertGreater(usage.ru_maxrss, 0)


if __name__ == "__main__":
    unittest.main()
