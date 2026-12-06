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

    def test_core_is_a_subset_of_numbered_original_assertions(self):
        from tempfile import TemporaryDirectory

        from source_cnf_guidance import core_request, core_source

        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            src = d / "input.smt2"
            src.write_text(
                "(set-logic QF_LRA)(declare-const $qf_core_0 Real)"
                "(assert (> $qf_core_0 0))(assert false)(check-sat)"
            )
            request = core_request(src, d / "named")
            prefix = request[0]
            self.assertNotEqual(prefix, "$qf_core_")
            reduced = d / "reduced"
            self.assertEqual(core_source(f"unsat ({prefix}1)", request, reduced), [1])
            self.assertIn("(assert false)", reduced.read_text())
            self.assertNotIn("(assert (>", reduced.read_text())
            for reply in (
                "sat ()",
                f"unsat ({prefix}2)",
                f"unsat ({prefix}1 {prefix}1)",
            ):
                with self.assertRaises(ValueError):
                    core_source(reply, request, reduced)

    def test_equivalent_comparisons_get_exact_two_way_bridges(self):
        from tempfile import TemporaryDirectory

        from source_cnf_guidance import guided_lemmas

        rows = comparison_rows("(declare-const x Real)(assert (<= (* 2 x) 4))")
        with TemporaryDirectory() as tmp:
            guide = Path(tmp) / "guide.alethe"
            guide.write_text(
                "(step lemma.0 (cl (<= x 2) (not (<= x 2))) :rule la_generic :args (1.0 1.0))"
            )
            lemmas, conflicts, bridges = guided_lemmas(guide, 7, rows, {"x": "Real"})
            self.assertEqual((conflicts, bridges), (1, 2))
            self.assertIn(
                "(step lemma.8 (cl (not (<= (* 2 x) 4)) (<= x 2)) :rule la_generic :args (1/2 1.0))",
                lemmas,
            )
            self.assertIn(
                "(step lemma.9 (cl (not (<= x 2)) (<= (* 2 x) 4)) :rule la_generic :args (1.0 1/2))",
                lemmas,
            )

    def test_model_support_keeps_signed_necessary_literals(self):
        from refine_source_cnf import model_support

        self.assertEqual(
            model_support(
                [{-1}, {-1, 2}, {2, 3}, {4, 5}, {6, -6}], {1, 2, 3}, {-1, 2, 3, 4, 6}
            ),
            {1, 2},
        )
        with self.assertRaises(ValueError):
            model_support([{1}], {1}, {-1})

    def test_signed_numeric_symbol_cannot_supply_a_bridge(self):
        from tempfile import TemporaryDirectory

        from source_cnf_guidance import guided_lemmas

        rows = comparison_rows("(declare-const x Real)(assert (<= x 1))")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "lemma"
            path.write_text(
                "(step lemma.0 (cl (<= (+ x -1) 0) (not (<= (+ x -1) 0))) :rule la_generic :args (1.0 1.0))"
            )
            _, conflicts, bridges = guided_lemmas(
                path, 0, rows, {"x": "Real", "-1": "Real"}
            )
            self.assertEqual((conflicts, bridges), (1, 0))

    def test_invalid_core_reply_preserves_failed_stage(self):
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        from refine_source_cnf import refine

        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            source = d / "input.smt2"
            source.write_text("(set-logic QF_LRA)(assert false)(check-sat)")
            (d / "core.log").write_text("unknown\n")
            with patch(
                "refine_source_cnf.run_stage", return_value={"status": "ok", "rc": 0}
            ):
                receipt = refine(d, source, d, d, d, d, d, 1, 30, core_reference=d)
            self.assertEqual(receipt["result"], "invalid_core_reply")
            self.assertIn("core", receipt)
            source.write_text("(set-logic QF_LRA)(push 1)(assert false)(check-sat)")
            self.assertEqual(
                refine(d, source, d, d, d, d, d, 1, 30, core_reference=d)["result"],
                "unsupported_core_request",
            )

    def test_registration_size_includes_comparison_operator(self):
        text = "(declare-const x Real)(declare-const y Real)(assert (< x y))"
        self.assertEqual(comparison_rows(text, 2), [])
        self.assertEqual(comparison_rows(text, 3)[0][0], "(< x y)")
