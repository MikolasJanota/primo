#!/usr/bin/env python3
"""Check selected conjunction paths, source-sensitive controls and malformed prefixes."""

import argparse
import json
import re
from pathlib import Path

from gaussian import digest, invoke


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("solver", "reference", "um", "base", "cadical", "fixtures", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    results = {}
    fixtures = sorted(args.fixtures.glob("*-negative-unit.smt2"))
    if len(fixtures) != 2:
        raise ValueError("expected both frozen reductions")
    for fixture in fixtures:
        source = fixture.read_text().replace(
            "(assert", "(declare-const g Bool)\n(assert", 1
        )
        # The nested arm exercises a path across two written And nodes.
        nested = source.replace("(and (= s 0) ", "(and (and (= s 0) ", 1).replace(
            " (not (<=", ") (not (<=", 1
        )
        collapsed = nested.replace("(assert ", "(assert (and true ", 1).replace(
            "\n(check-sat)", ")\n(check-sat)", 1
        )
        # Shadow a different outer value. Only the body entails its conjuncts.
        scoped = (
            source.replace("(assert ", "(assert (let ((c 1)) (let ((c 0)) ", 1)
            .replace("(= s 0)", "(= s c)")
            .replace("\n(check-sat)", "))\n(check-sat)", 1)
        )
        # The parallel RHS for "body" sees outer c=0. Inner c=1 and the
        # unused contradictory binding must have no effect on the challenge.
        alias = (
            source.replace(
                "(assert ",
                "(assert (let ((c 0)) (let ((c 1) (unused (= s 99)) (body ",
                1,
            )
            .replace("(= s 0)", "(= s c)")
            .replace("\n(check-sat)", ") body)))\n(check-sat)", 1)
        )
        for arm, script, expected_path in (
            ("original", source, "L"),
            ("nested", nested, "LL"),
            ("collapsed", collapsed, "RLL"),
            ("scoped", scoped, "L"),
            ("alias", alias, "L"),
        ):
            d = args.out / (fixture.stem + "-" + arm)
            d.mkdir()
            src = d / "input.smt2"
            src.write_text(script)
            prefix = d / "prefix"
            challenge = d / "challenge"
            proof = d / "proof"
            if (
                invoke([args.reference, "-smt2", src], d / "reference.log").strip()
                != "unsat"
            ):
                raise ValueError(d)
            invoke(
                [args.solver, "--quiet", "--export-source-prefix", prefix, src],
                d / "export.log",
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
            log = invoke(prove, d / "prove.log")
            if (
                "challenge proven"
                not in invoke(
                    [args.um / "check-solution", challenge, proof], d / "kernel.log"
                ).splitlines()
            ):
                raise RuntimeError(d)
            text = prefix.read_text()
            match = re.search(r"\(project \(= s 0\) (\d+) ([LR]+)\)", text)
            if (
                not text.startswith("(primo-source-prefix-v5 ")
                or not match
                or match[2] != expected_path
                or not re.search(
                    rf"\(project\) from \d+ path {expected_path}$", log, re.MULTILINE
                )
                or "(substitute)" not in log
            ):
                raise ValueError(
                    f"{d}: intended projection and substitution were not consumed"
                )
            controls = {
                "other-child": match[0].replace(expected_path + ")", "R)"),
                "over-descent": match[0].replace(
                    expected_path + ")", expected_path + "L)"
                ),
                "path-alphabet": match[0].replace(expected_path + ")", "Z)"),
                "forward-reference": match[0].replace(" " + match[1] + " ", " 999 "),
                "wrong-target": match[0].replace("(= s 0)", "(= s 1)"),
            }
            for name, row in controls.items():
                changed = d / (name + ".prefix")
                changed.write_text(text.replace(match[0], row, 1))
                invoke(
                    [*prove[:2], changed, d / (name + ".proof"), *prove[4:]],
                    d / (name + ".log"),
                    False,
                )
            for name, premise in (("removed", "true"), ("guarded", "(=> g (= s 0))")):
                altered = d / (name + ".smt2")
                altered.write_text(
                    script.replace(
                        "(= s c)" if arm in {"scoped", "alias"} else "(= s 0)", premise
                    )
                )
                if (
                    invoke(
                        [args.reference, "-smt2", altered], d / (name + "-z3.log")
                    ).strip()
                    != "sat"
                ):
                    raise RuntimeError(altered)
                target = d / (name + ".challenge")
                invoke(
                    [args.um / "smt/build-lra-challenge", args.base, altered, target],
                    d / (name + "-challenge.log"),
                )
                invoke(
                    [*prove[:1], target, prefix, d / (name + ".proof"), *prove[4:]],
                    d / (name + "-prove.log"),
                    False,
                )
                invoke(
                    [args.um / "check-solution", target, proof],
                    d / (name + "-kernel.log"),
                    False,
                )
            results[d.name] = {
                "input": digest(src),
                "prefix": digest(prefix),
                "proof": digest(proof),
                "controls": list(controls) + ["removed", "guarded"],
            }
    (args.out / "summary.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
