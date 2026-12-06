#!/usr/bin/env python3
"""Check two selected equality substitutions in the same original inequality."""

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
    results = {}
    for name, first, second in (
        ("original", "(= x 2)", "(= y 3)"),
        ("without-x", "true", "(= y 3)"),
        ("without-y", "(= x 2)", "true"),
        ("guarded-x", "(=> g (= x 2))", "(= y 3)"),
        ("guarded-y", "(= x 2)", "(=> g (= y 3))"),
    ):
        d = args.out / name
        d.mkdir()
        src = d / "input.smt2"
        src.write_text(
            "(set-logic QF_LRA)\n(declare-const g Bool)\n"
            + "".join(f"(declare-const {x} Real)\n" for x in "xyz")
            + f"(assert {first})\n(assert {second})\n"
            + "(assert (<= (+ x y z) 6))\n(assert (> z 1))\n(check-sat)\n"
        )
        expected = "unsat" if name == "original" else "sat"
        assert invoke([args.reference, "-smt2", src], d / "z3.log").strip() == expected
        prefix, challenge, proof = (d / n for n in ("prefix", "challenge", "proof"))
        assert (
            invoke(
                [args.solver, "--quiet", "--export-source-prefix", prefix, src],
                d / "export.log",
            ).strip()
            == expected
        )
        invoke(
            [args.um / "smt/build-lra-challenge", args.base, src, challenge],
            d / "challenge.log",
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
        kernel = args.um / "check-solution"
        if name != "original":
            old = args.out / "original"
            invoke([kernel, challenge, old / "proof"], d / "kernel.log", False)
            invoke([*prove[:2], old / "prefix", *prove[3:]], d / "prove.log", False)
            results[name] = "SAT; original prefix and proof rejected"
            continue
        log = invoke(prove, d / "prove.log")
        assert (
            "challenge proven"
            in invoke([kernel, challenge, proof], d / "kernel.log").splitlines()
        )
        steps = re.findall(
            r"input\.(\d+) checked fact (\d+) \(substitute\) from (\d+),(\d+)", log
        )
        assert (
            len(steps) == 2
            and steps[0][0] == steps[1][0]
            and steps[0][1] == steps[1][2]
            and steps[0][3] != steps[1][3]
        ), steps
        text = prefix.read_text()
        assert text.startswith("(primo-source-prefix-v4 ")
        changed = d / "swapped-equality.prefix"
        bad, n = re.subn(
            rf"(\(substitute [^\n]+ {steps[1][2]} ){steps[1][3]}\)",
            rf"\g<1>{steps[0][3]})",
            text,
        )
        assert n == 1 and bad != text
        changed.write_text(bad)
        invoke(
            [*prove[:2], changed, d / "bad.proof", *prove[4:]], d / "swapped.log", False
        )
        results[name] = {
            "input": digest(src),
            "prefix": digest(prefix),
            "proof": digest(proof),
            "steps": steps,
        }
    (args.out / "summary.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
