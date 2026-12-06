#!/usr/bin/env python3
"""Check optional interval propagation against original-source Real challenges."""

import argparse
import json
import re
from pathlib import Path

from gaussian import digest, invoke


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("solver", "reference", "um", "base", "cadical", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    summary = {}
    for family, rows in (
        ("strict", ["(< (+ x y) 5)", "(>= y 2)", "(>= x 3)"]),
        ("chained", ["(<= (+ x y) 5)", "(<= (- z y) 2)", "(>= z 4)", "(> x 3)"]),
    ):
        for arm in ("original", "removed", "guarded", "closed"):
            actual = rows.copy()
            if arm == "removed":
                del actual[-2]
            elif arm == "guarded":
                actual[-2] = "(=> g " + actual[-2] + ")"
            elif arm == "closed":
                actual = [
                    r.replace("(< ", "(<= ").replace("(> ", "(>= ") for r in actual
                ]
            d = args.out / (family + "-" + arm)
            d.mkdir()
            src = d / "input.smt2"
            src.write_text(
                "(set-logic QF_LRA)\n(declare-const g Bool)\n"
                + "".join(f"(declare-const {x} Real)\n" for x in "xyz")
                + "".join(f"(assert {r})\n" for r in [*actual, "(<= x 100)"])
                + "(check-sat)\n"
            )
            expected = "unsat" if arm == "original" else "sat"
            assert (
                invoke([args.reference, "-smt2", src], d / "z3.log").strip() == expected
            )
            prefix, challenge, proof = (d / n for n in ("prefix", "challenge", "proof"))
            log = invoke(
                [
                    args.solver,
                    "--quiet",
                    "--stats",
                    "--preprocess-bound-tightening",
                    "--export-source-prefix",
                    prefix,
                    src,
                ],
                d / "export.log",
            )
            assert expected in log.splitlines()
            invoke(
                [args.um / "smt/build-lra-challenge", args.base, src, challenge],
                d / "challenge.log",
            )
            checker = args.um / "check-solution"
            if arm != "original":
                old = args.out / (family + "-original")
                invoke([checker, challenge, old / "proof"], d / "kernel.log", False)
                summary[d.name] = {"reference": expected, "old_proof_rejected": True}
                continue
            assert re.search(
                rf":preprocessing\.bounds\.conflict-proof-rows\s+{len(rows)}\b", log
            )
            text = prefix.read_text()
            assert (
                "la_generic" in text
                and "(:early-false)" not in text
                and "(<= x 100)" not in text
            )
            prove = [
                args.um / "smt/prove-lra",
                challenge,
                prefix,
                proof,
                "--source-prefix",
                "--cadical",
                args.cadical,
            ]
            assert "arithmetic theorem at LRAT input" in invoke(prove, d / "prove.log")
            assert (
                "challenge proven"
                in invoke([checker, challenge, proof], d / "kernel.log").splitlines()
            )
            # Zeroing all weights destroys the contradiction in both examples.
            bad, n = re.subn(
                r":args \(([^()]*)\)",
                lambda m: ":args (" + " ".join("0" for _ in m[1].split()) + ")",
                text,
            )
            assert n == 1 and bad != text
            damaged = d / "wrong-weights.prefix"
            damaged.write_text(bad)
            invoke(
                [*prove[:2], damaged, d / "bad.proof", *prove[4:]],
                d / "bad-weights.log",
                False,
            )
            summary[d.name] = {
                "input": digest(src),
                "prefix": digest(prefix),
                "proof": digest(proof),
                "support_rows": len(rows),
            }
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    main()
