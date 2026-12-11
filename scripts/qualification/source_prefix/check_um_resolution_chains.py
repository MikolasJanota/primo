"""Compare generated named resolution chains with Carcara and the standalone uM kernel."""

import argparse
import csv
import random
from pathlib import Path

from check_um_rational_spelling import run


def example(seed):
    rng = random.Random(seed)
    links = rng.randrange(2, 13)
    declarations, assertions, commands = [], [], []

    def atom(name):
        declarations.append(f"(declare-const {name} Bool)")
        return (name, f"(not {name})") if rng.randrange(2) else (f"(not {name})", name)

    pivots = [atom(f"p{i}") for i in range(links)]
    leaves = [atom(f"s{i}") for i in range(links + 3)]
    for i in range(links + 1):
        row = [leaves[i][0]]
        row.append(pivots[i - 1][1] if i else leaves[-2][0])
        row.append(pivots[i][0] if i < links else leaves[-1][0])
        rng.shuffle(row)
        args = " ".join(row)
        formula = f"(or {args})"
        assertions.append(f"(assert {formula})")
        commands.extend(
            [
                f"(assume a{i} {formula})",
                f"(step c{i} (cl {args}) :rule or :premises (a{i}))",
            ]
        )
    for i, (_, opposite) in enumerate(leaves):
        assertions.append(f"(assert {opposite})")
        commands.append(f"(assume u{i} {opposite})")
    order = list(range(len(leaves)))
    rng.shuffle(order)
    goal = " ".join(leaves[i][0] for i in order)
    refs = " ".join(f"c{i}" for i in range(links + 1))
    commands.append(f"(step row (cl {goal}) :rule resolution :premises ({refs}))")
    commands.append(
        "(step end (cl) :rule resolution :premises (row "
        + " ".join(f"u{i}" for i in order)
        + "))"
    )
    source = "\n".join(
        ["(set-logic QF_LRA)", *declarations, *assertions, "(check-sat)", ""]
    )
    return source, "\n".join(commands) + "\n", goal, refs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("um", "axioms", "carcara", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--count", type=int, default=4)
    parser.add_argument("--shards", type=int, default=1)
    parser.add_argument("--shard", type=int, default=0)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / f"shard-{args.shard}.csv").open("x") as f:
        writer = csv.writer(f)
        writer.writerow(("seed", "premises", "carcara", "kernel", "mutation"))
        for i in range(args.shard, args.count, args.shards):
            seed = 30000 + i
            source, proof, goal, refs = example(seed)
            d = args.output / str(i)
            d.mkdir()
            src, ch, pf, sol = (
                d / name
                for name in ("original.smt2", "challenge", "proof.alethe", "solution")
            )
            src.write_text(source)
            pf.write_text(proof)
            run([args.carcara, "check", pf, src])
            run([args.um / "smt/build-lra-challenge", args.axioms, src, ch])
            cmd = [
                args.um / "smt/prove-lra",
                ch,
                pf,
                sol,
                "--alethe",
                "--cadical",
                "/nonexistent",
            ]
            run(cmd)
            if "challenge proven" not in run([args.um / "check-solution", ch, sol]):
                raise ValueError("missing kernel verdict")
            bad = d / "bad.alethe"
            if i % 3 == 0:
                changed = proof.replace(f"({refs})", f"({refs} c0)")
            elif i % 3 == 1:
                changed = proof.replace(f"(cl {goal})", "(cl)")
            else:
                changed = proof.replace(f"(cl {goal})", f"(cl {goal} {goal})")
            bad.write_text(changed)
            cmd[2:4] = [bad, d / "bad.ump"]
            if "step row: resolution" not in run(cmd, 1):
                raise ValueError("mutation rejected outside the named resolution")
            writer.writerow(
                (seed, len(refs.split()), "accepted", "challenge proven", "rejected")
            )
            f.flush()


if __name__ == "__main__":
    main()
