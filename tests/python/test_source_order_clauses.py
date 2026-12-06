import sys
import unittest
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[2] / "scripts/qualification/source_prefix")
)
from source_order_clauses import order_clauses


class SourceOrderTests(unittest.TestCase):
    def test_signed_name_in_a_let_is_a_variable(self):
        for expression in ("-1", "(let ((t -1)) t)"):
            source = f"(declare-const -1 Real)(assert (< {expression} 0))"
            with self.subTest(expression=expression):
                self.assertEqual(order_clauses(source, 0), [])

    def test_zero_coefficient_does_not_choose_a_pivot(self):
        clauses = order_clauses("(declare-const x Real)(assert (< (* x 0) 0))", 0)
        self.assertEqual(
            clauses,
            ["(step lemma.0 (cl (not (< (* x 0) 0))) :rule la_generic :args (1.0))\n"],
        )
