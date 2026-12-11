"""Check rule 11 boundary cases on the whole-proof entry point."""

import argparse
from pathlib import Path

from check_um_rational_spelling import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("um", "axioms", "output"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    args.output.mkdir()
    a, b = "(= x 0.0)", "(> x 0.0)"
    for name, literal, weights, error in (
        ("negative-decimal", b, "-0.5 0.5", ""),
        ("negative-rational", b, "-1/2 1/2", ""),
        ("wrong-sign", b, "0.5 0.5", "weighted variables do not cancel"),
        ("wrong-arity", b, "-1.0", "weight count differs"),
        ("zero-denominator", b, "-1/0 1.0", "expected positive Real weight"),
        ("non-real", b, "-1 1.0", "expected positive Real weight"),
        (
            "both-closed",
            "(>= x 0.0)",
            "-1.0 1.0",
            "weighted sum is not a contradiction",
        ),
        ("only-equalities", "(= x 1.0)", "-1.0 1.0", ""),
        ("reversed-equalities", "(= x 1.0)", "1.0 -1.0", ""),
        ("negative-inequality", b, "-1.0 -1.0", ""),
        (
            "zero-strict",
            "(>= x 0.0)",
            "0.0 -1.0 1.0",
            "weighted sum is not a contradiction",
        ),
    ):
        d = args.output / name
        d.mkdir()
        source, proof, ch, solution = [
            d / k for k in ("source.smt2", "proof", "challenge", "solution")
        ]
        source.write_text(
            f"(set-logic QF_LRA)(declare-const x Real)(assert {a})(assert {literal})(check-sat)"
        )
        extra = "(not (> x 0.0)) " if name == "zero-strict" else ""
        proof.write_text(
            f"(assume a {a})\n(assume b {literal})\n"
            f"(step row (cl {extra}(not {a}) (not {literal})) :rule la_generic :args ({weights}))\n"
            f"(step r (cl (not {literal})) :rule resolution :premises (row a))\n"
            "(step end (cl) :rule resolution :premises (r b))\n"
        )
        run([args.um / "smt/build-lra-challenge", args.axioms, source, ch])
        log = run(
            [
                args.um / "smt/prove-lra",
                ch,
                proof,
                solution,
                "--alethe",
                "--cadical",
                "/nonexistent",
            ],
            int(bool(error)),
        )
        if error:
            if error not in log:
                raise ValueError(log)
        elif "challenge proven" not in run([args.um / "check-solution", ch, solution]):
            raise ValueError(name)
        print(name, error or "challenge proven")


if __name__ == "__main__":
    main()
