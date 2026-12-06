import sys
import unittest
from fractions import Fraction
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[2] / "scripts/qualification/source_prefix")
)
from refine_source_cnf import (
    comparison_rows,
    learned_conflict,
    marker_map,
    weight_problem,
)


class SourceRefinementTests(unittest.TestCase):
    def test_numeric_ite_registers_branch_terms_without_asserting_guard(self):
        rows = comparison_rows(
            "(declare-const g Bool)(declare-const x Real)(assert (<= (ite g x 3) 2))"
        )
        self.assertEqual([r[0] for r in rows], ["(<= x 2)", "(<= 3 2)"])
        with self.assertRaises(ValueError):
            marker_map(["8 -8 0", "7 8 0"], rows)
        selected = marker_map(["8 -8 0", "7 -7 0"], rows)
        facts, query = weight_problem(selected, {-8, 7}, {"x": 0})
        self.assertEqual(facts, [(-8, "(<= x 2)"), (7, "(not (<= 3 2))")])
        self.assertEqual(
            query.splitlines()[1].split(), ["1", "1", "-2", "1", "0", "-1", "1"]
        )
        clause, lemma, size = learned_conflict(facts, "1 1\n", 4)
        self.assertEqual((clause, size), ("-7 0", 1))
        self.assertIn("(cl (not (<= 3 2)))", lemma)
        with self.assertRaises(ValueError):
            learned_conflict(facts, "0 -1", 0)

    def test_alias_markers_require_the_same_arithmetic_row(self):
        a = ("(< x 0)", {"x": Fraction(1)}, Fraction(0), True)
        b = ("(<= x 0)", {"x": Fraction(1)}, Fraction(0), False)
        with self.assertRaises(ValueError):
            marker_map(["2 -2 0", "2 -2 0"], [a, b])
