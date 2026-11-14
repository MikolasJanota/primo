#!/usr/bin/env python3
"""The paired replay must not accept an answer followed by a failing exit."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from replay_native_export_failures import classify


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


if __name__ == "__main__":
    unittest.main()
