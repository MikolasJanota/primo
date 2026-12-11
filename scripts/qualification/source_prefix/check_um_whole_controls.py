"""Exercise source-bound Alethe assumptions and stand-alone kernel replay."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("um", "axioms", "proof", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    short = args.proof.read_text()
    assertion = "(not (= x x))"
    compound = "(and p q)"
    alias = "(define-fun A () Bool (not (= x x)))\n"
    commands = []

    def run(name, command, expected, diagnostic=""):
        p = subprocess.run(command, capture_output=True, text=True, timeout=60)
        commands.append(
            dict(
                name=name,
                command=list(map(str, command)),
                exit=p.returncode,
                output=p.stdout + p.stderr,
            )
        )
        (args.output / "commands.json").write_text(json.dumps(commands, indent=2))
        if p.returncode != expected or diagnostic not in p.stdout + p.stderr:
            raise RuntimeError(commands[-1])

    def challenge(name, assertions):
        source = args.output / (name + ".smt2")
        source.write_text(
            "(set-logic QF_LRA)\n(declare-fun x () Real)\n"
            "(declare-fun p () Bool)\n(declare-fun q () Bool)\n"
            + "".join(f"(assert {term})\n" for term in assertions)
            + "(check-sat)\n"
        )
        result = args.output / (name + ".umd")
        run(name, [args.um / "smt/build-lra-challenge", args.axioms, source, result], 0)
        return result

    def replay(name, original, body, expected=""):
        proof = args.output / (name + ".alethe")
        proof.write_text(body)
        solution = args.output / (name + ".ump")
        run(
            name,
            [
                args.um / "smt/prove-lra",
                original,
                proof,
                solution,
                "--alethe",
                "--cadical",
                "/nonexistent",
            ],
            int(bool(expected)),
            expected,
        )
        if not expected:
            run(
                name,
                [args.um / "check-solution", original, solution],
                0,
                "challenge proven",
            )
        return solution

    single = challenge("single", [assertion])
    solution = replay("single", single, short)
    multiple = challenge("multiple", [compound, assertion, assertion])
    replay("compound-duplicate", multiple, "(assume both (and p q))\n" + short)
    replay("alias", multiple, alias + short.replace(assertion, "A"))
    replay(
        "unasserted",
        multiple,
        "(assume alien p)\n" + short,
        "step alien: formula is not",
    )
    replay(
        "incomplete", single, short.rsplit("(step end", 1)[0], "missing derived empty"
    )
    replay(
        "duplicate-id",
        single,
        short.replace("step eq", "step src"),
        "duplicate proof ID",
    )
    replay(
        "forward",
        single,
        short.replace("(src eq)", "(src later)"),
        "forward resolution",
    )
    replay("anchor", single, "(anchor :step sub)\n" + short, "unsupported anchor")
    changed = challenge("changed", ["(= x x)"])
    replay("changed", changed, short, "step src: formula is not")
    run("changed kernel", [args.um / "check-solution", changed, solution], 1)
    for path in sorted(args.output.iterdir()):
        print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)


if __name__ == "__main__":
    main()
