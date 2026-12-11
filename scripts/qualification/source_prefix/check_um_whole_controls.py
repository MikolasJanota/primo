"""Exercise source-bound Alethe assumptions and stand-alone kernel replay."""

import argparse
import hashlib
import json
import random
import subprocess
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("um", "axioms", "proof", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--default", type=Path)
    parser.add_argument("--original-challenge", type=Path)
    parser.add_argument("--generated", type=int, default=0)
    parser.add_argument("--seed", type=int, default=27001)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    short = args.proof.read_text()
    assertion = "(not (= x x))"
    compound = "(and p q)"
    alias = "(define-fun A () Bool (not (= x x)))\n"
    commands = []

    def run(name, command, expected, diagnostic=""):
        p = subprocess.run(
            command, capture_output=True, text=True, timeout=60, check=False
        )
        commands.append(
            {
                "name": name,
                "command": list(map(str, command)),
                "exit": p.returncode,
                "output": p.stdout + p.stderr,
            }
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
    if args.default:
        default = args.default.read_text()
        original = args.original_challenge or single
        replay("default", original, default)
        for name, old, new, diagnostic in (
            (
                "definition",
                "Bool (not primo!e2e!t2)",
                "Bool primo!e2e!t2",
                "not an original assertion",
            ),
            ("weight", ":args (1.0)", ":args (0.0)", "expected positive Real weight"),
            (
                "premise",
                "(primo!e2e!s4 primo!e2e!a0)",
                "(primo!e2e!s4 primo!e2e!s5)",
                "step r6: resolution",
            ),
            (
                "conclusion",
                "(cl (not primo!e2e!t4))",
                "(cl primo!e2e!t4)",
                "repeated residual differs",
            ),
        ):
            if default.count(old) != 1:
                raise ValueError(f"unexpected archived proof in {name} control")
            replay(name, original, default.replace(old, new), diagnostic)
    rng = random.Random(args.seed)
    for i in range(args.generated):
        # Each challenge has a different shared Real term. The generated proof
        # uses a proof-local alias, and the negative changes its asserted term.
        k, m = rng.sample(range(1, 10000), 2)
        term = f"(+ (* x {k}) {m})"
        fact = f"(not (= {term} {term}))"
        tag = f"generated-{i}"
        items = [compound, fact, "p", fact]
        rng.shuffle(items)
        ch = challenge(tag, items)
        header = f"(define-fun t () Real {term})\n"
        body = header + short.replace("x x", "t t")
        replay(tag, ch, body)
        replay(
            tag + "-bad",
            ch,
            body.replace("(assume src (not (= t t)))", "(assume src q)"),
            "step src: formula is not",
        )
    for path in sorted(args.output.iterdir()):
        print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)


if __name__ == "__main__":
    main()
