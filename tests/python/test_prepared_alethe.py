"""Regression controls for transporting prepared clauses to an original statement."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parents[2] / "scripts/qualification/source_prefix")
)
from compare_carcara import check
from complete_prepared_alethe import complete, read_exports, read_prefix
from complete_source_clauses import NumberedClauses, SourceClauses, Unsupported
from source_order_clauses import parse, serialize

ROOT = Path(__file__).resolve().parents[2]


class PreparedAletheTests(unittest.TestCase):
    def test_already_assumed_unit_is_absent_from_resolution_and_its_slice(self):
        replay = NumberedClauses(
            ["", "p", "q", "r"],
            [(), (1,), (-1, 2, 3), (-3,), (-2,), (1,)],
            ["", "unused-p", "c", "nr", "nq", "p"],
        )
        # Under the negation of (-p or q), the first hint p is already true.
        steps, used = replay.resolution_slice("6 -1 2 0 1 2 3 0\n7 0 5 4 6 0")
        self.assertEqual(steps[6][1], [2, 3])
        self.assertNotIn(1, used)
        lines = replay.write_resolution(steps, used, True, "r")
        self.assertIn(":premises (nr c)", lines[0])

    def test_publication_keeps_transitive_quoted_definitions(self):
        problem = SourceClauses("(declare-const p Bool)", "", publication=True)
        problem.header = [
            "(define-fun |inner name| () Bool p)\n",
            "(define-fun unused () Bool p)\n",
            "(define-fun outer () Bool (not |inner name|))\n",
        ]
        proof = problem.write_proof(["(assume a outer)\n"])
        self.assertEqual(
            proof.splitlines(),
            [problem.header[0].strip(), problem.header[2].strip(), "(assume a outer)"],
        )

    @unittest.skipUnless(os.environ.get("CADICAL"), "set CADICAL for prepared replay")
    def test_publication_only_justifies_selected_v2_clauses(self):
        source = (
            "(declare-const p Bool)(declare-const q Bool)(assert p)(assert (not p))"
        )
        prepared = "(assert p)(assert (not p))(assert q)"
        prefix = "(primo-source-prefix-v2 (bindings p q) (cnf (clause 1)(clause -1)(clause 2)) (theory))"
        for publication, expected in [(True, 2), (False, 3)]:
            with (
                self.subTest(publication=publication),
                tempfile.TemporaryDirectory() as tmp,
            ):
                proof, receipt = complete(
                    source,
                    prepared,
                    prefix,
                    "",
                    os.environ["CADICAL"],
                    Path(tmp),
                    publication=publication,
                )
                self.assertEqual(receipt["justified_prepared"], expected)
                self.assertEqual("prepared.2.sub" in proof, not publication)

    def test_only_format_native_bridges_used_by_the_source_trace(self):
        problem = SourceClauses("(assert (not (<= 0 1)))", "", publication=True)
        steps = parse(
            "(step needed (cl (<= 0 1)) :rule la_generic :args (1.0))"
            "(step unused (cl (<= 0 2)) :rule la_generic :args (1.0))"
        )
        with patch.object(problem, "native_line", wraps=problem.native_line) as render:
            problem.build("", native_groups=((None, step) for step in steps))
            render.assert_not_called()
            (assumption,) = problem.assumptions
            selected = min(problem.native)
            trace = f"{len(problem.clauses)} 0 {assumption} {selected} 0"
            proof, used, _ = problem.complete(trace)
            self.assertEqual(used, [selected])
            render.assert_called_once()
            self.assertIn("(step needed ", proof)
            self.assertNotIn("(step unused ", proof)

    def test_publication_uses_refl_for_identical_real_and_bool_operands(self):
        for sort in ("Real", "Bool"):
            source = f"(declare-const x {sort})(assert (not (= x x)))"
            problem = SourceClauses(source, "", publication=True)
            problem.build("")
            self.assertEqual(sum(":rule refl)" in line for line in problem.lines), 1)
            self.assertFalse(
                any(":rule la_disequality" in line for line in problem.lines)
            )

    def test_gate_cannot_alias_an_existing_variable(self):
        source = "(declare-const p Bool)(assert p)"
        prepared = "(declare-fun g () Bool)(assert p)(assert g)"
        prefix = (
            "(primo-source-prefix-v2 (bindings p) (cnf (clause 1)(clause 1)) (theory))"
        )
        with self.assertRaisesRegex(ValueError, "numbering"):
            _, bindings, cnf, theory = read_prefix(prefix)
            read_exports(SourceClauses(source, ""), prepared, bindings, cnf, theory, "")

    def test_v3_definitions_and_native_proof_share_one_numbered_clause(self):
        source = "(declare-const g Bool)(declare-const |x y| Real)"
        prepared = (
            "(declare-fun |x y| () Real)(declare-fun inner () Real)"
            "(declare-fun outer () Real)(assert (<= outer 0))"
        )
        sidecar = (
            "(step n.sum (cl (< 0 1)) :rule la_generic :args (1.0))\n"
            "(step n.weak (cl (< 0 1) (<= outer 0)) :rule weakening :premises (n.sum))\n"
            "(step n (cl (<= outer 0) (< 0 1)) :rule reordering :premises (n.weak))\n"
        )
        prefix = (
            "(primo-source-prefix-v3 (bindings (:define-real inner (ite g |x y| 0))"
            " (:define-real outer (ite g inner 1)) (<= outer 0) (< 0 1))"
            " (cnf (clause 1)) (theory (lemma (clause 1 2) " + sidecar + ")))"
        )
        defs, bindings, cnf, theory = read_prefix(prefix)
        problem = SourceClauses(source, defs)
        refs, clauses, count, groups = read_exports(
            problem, prepared, bindings, cnf, theory, sidecar
        )
        self.assertEqual(len(refs), 3)
        self.assertEqual(clauses, [(1,), (1, 2)])
        self.assertEqual(count, 1)
        self.assertEqual(groups, [(sidecar, parse(sidecar)[-1])])
        prefix_refs, prefix_clauses, prefix_count, embedded = read_exports(
            problem, None, bindings, cnf, theory, None
        )
        self.assertEqual(
            (prefix_refs, prefix_clauses, prefix_count), (refs, clauses, count)
        )
        self.assertEqual(embedded, [(None, parse(sidecar)[-1])])
        with self.assertRaisesRegex(ValueError, "unbound prefix literal"):
            read_exports(problem, None, bindings, [["clause", "3"]], theory, None)
        with self.assertRaisesRegex(ValueError, "polarity"):
            read_exports(
                problem,
                None,
                bindings,
                cnf,
                [[theory[0][0], ["clause", "-1", "2"], *theory[0][2:]]],
                None,
            )

        mistyped = SourceClauses(source, defs.replace("ite g inner 1", "ite g inner g"))
        with self.assertRaisesRegex(Unsupported, "two Real branches"):
            read_exports(mistyped, prepared, bindings, cnf, theory, sidecar)
        with self.assertRaisesRegex(ValueError, "Real declarations"):
            read_exports(
                problem,
                prepared.replace("inner () Real", "inner () Bool"),
                bindings,
                cnf,
                theory,
                sidecar,
            )
        with self.assertRaisesRegex(ValueError, "differs"):
            read_exports(
                problem, prepared, bindings, cnf, theory, sidecar.replace("1.0", "0.0")
            )
        with self.assertRaisesRegex(ValueError, "v3 prefix"):
            read_prefix(prefix.replace("prefix-v3", "prefix-v2"))

    @unittest.skipUnless(
        os.environ.get("CADICAL") and os.environ.get("CARCARA"),
        "set CADICAL and CARCARA for the conditional transport fixture",
    )
    def test_comparison_through_swapped_conditional(self):
        source = """(set-logic QF_LRA)
(declare-const p Bool)(declare-const a Real)(declare-const b Real)
(assert (<= (+ (ite (not p) b a) 1.0) 1.0))
(assert (not (<= (+ (ite p a b) 1.0) 1.0)))
(check-sat)
"""
        atom = "(<= (+ inner 1.0) 1.0)"
        prepared = f"(declare-fun inner () Real)(assert {atom})(assert (not {atom}))"
        prefix = (
            f"(primo-source-prefix-v3 (bindings (:define-real inner (ite p a b)) {atom})"
            " (cnf (clause 1) (clause -1)) (theory))"
        )
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            args = (source, prepared, prefix, "", Path(os.environ["CADICAL"]), out)
            proof, receipt = complete(*args)
            self.assertGreater(receipt["used_conditional_bridges"], 0)
            self.assertIn("(anchor :step primo!e2e!branch", proof)
            original = out / "original.smt2"
            original.write_text(source)
            file = out / "proof.alethe"
            file.write_text(proof)
            checker = [os.environ["CARCARA"], "check", "--allow-int-real-subtyping"]
            self.assertEqual(
                check(checker, file, original, out, "full")["status"], "valid"
            )
            # With p true, a=2 and b=0 this source is satisfiable.
            original.write_text(source.replace("(not p) b a", "(not p) a b"))
            self.assertEqual(
                check(checker, file, original, out, "changed")["status"], "invalid"
            )
            self.assertIn(
                "original problem premises", (out / "changed.err").read_text()
            )

    @unittest.skipUnless(os.environ.get("CADICAL"), "set CADICAL to replay obligations")
    def test_unsat_prepared_cnf_does_not_authorize_false_source_clause(self):
        source = "(declare-const p Bool)(assert p)"
        prepared = "(assert p)(assert (not p))"
        prefix = (
            "(primo-source-prefix-v2 (bindings p) (cnf (clause 1)(clause -1)) (theory))"
        )
        with (
            tempfile.TemporaryDirectory() as tmp,
            self.assertRaisesRegex(Unsupported, "prepared.1: expected UNSAT"),
        ):
            complete(
                source, prepared, prefix, "", Path(os.environ["CADICAL"]), Path(tmp)
            )

    @unittest.skipUnless(
        os.environ.get("CARCARA") and os.environ.get("GASBURNER_ORIGINAL"),
        "set CARCARA and GASBURNER_ORIGINAL for independent checks",
    )
    def test_original_and_negative_controls(self):
        checker = [
            os.environ["CARCARA"],
            "check",
            "--allow-int-real-subtyping",
            "--expand-let-bindings",
        ]
        original = Path(os.environ["GASBURNER_ORIGINAL"])
        fixtures = ROOT / "docs/examples/alethe/gasburner-prepared"
        proof = fixtures / "complete.alethe"
        data = proof.read_text()
        for row in (
            (fixtures / "prepared.smt2.alethe").read_bytes().splitlines(keepends=True)
        ):
            self.assertEqual(proof.read_bytes().splitlines(keepends=True).count(row), 1)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            self.assertEqual(
                check(checker, proof, original, out, "full")["status"], "valid"
            )
            empty = out / "empty.smt2"
            empty.write_text(
                "\n".join(
                    serialize(form)
                    for form in parse(original.read_text())
                    if form[0] != "assert" and form[:2] != ["set-info", ":status"]
                )
            )
            self.assertEqual(
                check(checker, proof, empty, out, "source")["status"], "invalid"
            )
            self.assertIn("original problem premises", (out / "source.err").read_text())
            for label, before, after in (
                (
                    "prepared.4",
                    "(step prepared.4 (cl (not x_0))",
                    "(step prepared.4 (cl x_0)",
                ),
                ("lemma.0", "20/61 1/61 20/61 1/61", "0.0 0.0 0.0 0.0"),
            ):
                with self.subTest(step=label):
                    self.assertEqual(data.count(before), 1)
                    damaged = out / "damaged.alethe"
                    damaged.write_text(data.replace(before, after))
                    self.assertEqual(
                        check(checker, damaged, original, out, label)["status"],
                        "invalid",
                    )
                    self.assertIn(
                        f"step {label} with rule", (out / (label + ".err")).read_text()
                    )


if __name__ == "__main__":
    unittest.main()
