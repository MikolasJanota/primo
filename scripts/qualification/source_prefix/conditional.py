#!/usr/bin/env python3
"""Check Boolean ITE identities and counterexamples against original QF_LRA challenges."""

import argparse
import json
from pathlib import Path

from gaussian import digest, invoke

# Each triple gives an input, the simplified term, and a nearby input for
# which that simplification fails. The candidate prefix cites the source root.
CASES = (
    ("equal-arms", "(ite c a a)", "a", "(ite c a b)"),
    ("negated-guard", "(ite (not c) a b)", "(ite c b a)", "(ite c a b)"),
    ("repeated-then", "(ite c (ite c a b) d)", "(ite c a d)", "(ite c (ite p a b) d)"),
    ("repeated-else", "(ite c a (ite c b d))", "(ite c a d)", "(ite c a (ite p b d))"),
    ("true-then", "(ite c true b)", "(or c b)", "(ite c p b)"),
    ("guard-then", "(ite c c b)", "(or c b)", "(ite c p b)"),
    ("false-else", "(ite c a false)", "(and c a)", "(ite c a p)"),
    ("guard-else", "(ite c a c)", "(and c a)", "(ite c a p)"),
    ("false-then", "(ite c false b)", "(and (not c) b)", "(ite c p b)"),
    ("true-else", "(ite c a true)", "(or (not c) a)", "(ite c a p)"),
)

LOCAL_PREFIX = """(primo-source-prefix-v4 (bindings (:early-false))
  (cnf (clause))
  (facts (source 0) (normalize false 1) (use 0 2)))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("solver", "reference", "um", "cadical", "base", "out"):
        parser.add_argument("--" + arg, type=Path, required=True)
    parser.add_argument("--require-exported-normalization", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    local_prefix = args.out / "local.prefix"
    local_prefix.write_text(LOCAL_PREFIX)
    summary = {}
    for name, before, after, altered in CASES:
        case = args.out / name
        case.mkdir()
        for arm, term, expected in (
            ("positive", before, "unsat"),
            ("counterexample", altered, "sat"),
        ):
            d = case / arm
            d.mkdir()
            source = d / "original.smt2"
            declarations = "".join(f"(declare-const {i} Bool)\n" for i in "cpabd")
            source.write_text(
                f"(set-logic QF_LRA)\n{declarations}(assert (not (= {term} {after})))\n(check-sat)\n"
            )
            reference = invoke([args.reference, "-smt2", source], d / "z3.log")
            exported = d / "exported.prefix"
            solver = invoke(
                [args.solver, "--quiet", "--export-source-prefix", exported, source],
                d / "primo.log",
            )
            if reference.strip() != expected or solver.strip() != expected:
                raise RuntimeError(f"{name}/{arm}: expected {expected}")
            challenge = d / "challenge"
            invoke(
                [args.um / "smt/build-lra-challenge", args.base, source, challenge],
                d / "challenge.log",
            )
            proof = case / "positive" / "local.proof"
            if arm == "counterexample":
                rejection = invoke(
                    [args.um / "check-solution", challenge, proof],
                    d / "kernel.log",
                    False,
                )
                if "invalid solution" not in rejection.lower():
                    raise RuntimeError(f"{name}: missing kernel rejection")
                continue
            record = {}
            for mode, prefix in (("local", local_prefix), ("exported", exported)):
                output = d / (mode + ".proof")
                log = invoke(
                    [
                        args.um / "smt/prove-lra",
                        challenge,
                        prefix,
                        output,
                        "--source-prefix",
                        "--cadical",
                        args.cadical,
                    ],
                    d / (mode + ".prove.log"),
                )
                if mode == "local" and "checked fact 2 (normalize) from 1" not in log:
                    raise RuntimeError(f"{name}: unused local normalization")
                if (
                    mode == "exported"
                    and args.require_exported_normalization
                    and "(normalize)" not in log
                ):
                    raise RuntimeError(
                        f"{name}: the automatic export omitted the local derivation"
                    )
                kernel = invoke(
                    [args.um / "check-solution", challenge, output],
                    d / (mode + ".kernel.log"),
                )
                if "challenge proven" not in kernel.splitlines():
                    raise RuntimeError(f"{name}/{mode}: missing kernel verdict")
                record[mode] = {
                    "proof": digest(output),
                    "prefix": digest(prefix),
                    "checked_normalize": "(normalize)" in log,
                }
            summary[name] = record
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    main()
