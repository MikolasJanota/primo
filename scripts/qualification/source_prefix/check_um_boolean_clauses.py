"""Replay focused Boolean rule fixtures against their original kernel challenge."""

import argparse
import json
from pathlib import Path

from check_um_rational_spelling import run


def examples():
    for rule, literal, opposite in [
        ("true", "true", "(not true)"),
        ("false", "(not false)", "false"),
    ]:
        yield (
            rule,
            [opposite],
            [f"(assume a {opposite})"],
            (f"(step tested (cl {literal}) :rule {rule})"),
            "(tested a)",
            f"(step tested (cl {opposite}) :rule {rule})",
        )
    literals = ["a", "b", "(or c d)", "e", "f"]
    formula = f"(or {' '.join(literals)})"
    assumptions = [formula] + [f"(not {v})" for v in literals]
    yield (
        "or",
        assumptions,
        [f"(assume u{i} {v})" for i, v in enumerate(assumptions)],
        f"(step tested (cl {' '.join(literals)}) :rule or :premises (u0))",
        "(tested u1 u2 u3 u4 u5)",
        "(step tested (cl a b c d e f) :rule or :premises (u0))",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("um", "axioms", "carcara", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    for rule, assertions, before, step, refs, mutation in examples():
        directory = args.output / rule
        directory.mkdir(parents=True)
        source, challenge, proof, solution = (
            directory / name
            for name in ("original.smt2", "challenge", "proof.alethe", "solution")
        )
        declarations = [f"(declare-const {x} Bool)" for x in "abcdef"]
        source.write_text(
            "\n".join(
                [
                    "(set-logic QF_LRA)",
                    *declarations,
                    *(f"(assert {v})" for v in assertions),
                    "(check-sat)",
                    "",
                ]
            )
        )
        closing = f"(step end (cl) :rule resolution :premises {refs})"
        proof.write_text("\n".join([*before, step, closing, ""]))
        carcara = run([args.carcara, "check", proof, source]).strip()
        if carcara != "valid":
            raise ValueError(carcara)
        run([args.um / "smt/build-lra-challenge", args.axioms, source, challenge])
        command = [
            args.um / "smt/prove-lra",
            challenge,
            proof,
            solution,
            "--alethe",
            "--cadical",
            "/nonexistent",
        ]
        run(command)
        kernel = run([args.um / "check-solution", challenge, solution]).strip()
        if kernel != "challenge proven":
            raise ValueError(kernel)
        bad = directory / "bad.alethe"
        bad.write_text("\n".join([*before, mutation, closing, ""]))
        command[2:4] = [bad, directory / "bad.ump"]
        diagnostic = run(command, 1)
        if "step tested:" not in diagnostic:
            raise ValueError(diagnostic)
        (directory / "receipt.json").write_text(
            json.dumps(
                {"kernel": kernel, "carcara": carcara, "mutation": diagnostic.strip()}
            )
            + "\n"
        )


if __name__ == "__main__":
    main()
