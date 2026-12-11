"""Replay weighted binary clauses through the empty clause and mutate one coefficient."""

import argparse
import csv
from pathlib import Path

from check_um_rational_spelling import run


def example(i):
    k = 2 + i // 6
    x = f"(* {k}.0 x)"
    if i % 6 < 2:
        a, b = f"(<= {x} 0.0)", "(> x 0.0)"
        weights = ["1.0", f"{k}.0"]
    elif i % 6 < 4:
        a, b = f"(= {x} 0.0)", "(> x 0.0)"
        weights = ["(- 1.0)", f"{k}.0"]
    else:
        a, b = f"(= {x} 0.0)", "(< x 0.0)"
        weights = ["1.0", f"{k}.0"]
    # Rescale the same ray using nonintegral rational or decimal arguments.
    # Primo writes unary minus for an equality multiplier.
    if i // 6 % 3 == 1:
        weights = [
            w.replace("1.0", "1/2") if j == 0 else f"{k}/2"
            for j, w in enumerate(weights)
        ]
    elif i // 6 % 3 == 2:
        weights = [
            w.replace("1.0", "0.5") if j == 0 else f"{k / 2:.1f}"
            for j, w in enumerate(weights)
        ]
    if i % 2:
        a, b = b, a
        weights.reverse()
    return a, b, weights


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("um", "axioms", "carcara", "output"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--count", type=int, default=6)
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=1)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / f"cases-{args.shard}.csv").open("x") as f:
        writer = csv.writer(f)
        writer.writerow(("case", "carcara", "kernel", "mutation"))
        for i in range(args.shard, args.count, args.shards):
            a, b, weights = example(i)
            d = args.output / str(i)
            d.mkdir()
            source, proof, ch, solution = (
                d / s
                for s in ("original.smt2", "proof.alethe", "challenge", "solution")
            )
            source.write_text(
                f"(set-logic QF_LRA)(declare-const x Real)(assert {a})(assert {b})(check-sat)\n"
            )
            body = (
                f"(assume a {a})\n(assume b {b})\n"
                f"(step w (cl (not {a}) (not {b})) :rule la_generic :args ({' '.join(weights)}))\n"
                f"(step r (cl (not {b})) :rule resolution :premises (w a))\n"
                "(step end (cl) :rule resolution :premises (r b))\n"
            )
            proof.write_text(body)
            run([args.carcara, "check", "--allow-int-real-subtyping", proof, source])
            run([args.um / "smt/build-lra-challenge", args.axioms, source, ch])
            cmd = [
                args.um / "smt/prove-lra",
                ch,
                proof,
                solution,
                "--alethe",
                "--cadical",
                "/nonexistent",
            ]
            run(cmd)
            if "challenge proven" not in run(
                [args.um / "check-solution", ch, solution]
            ):
                raise ValueError("missing kernel verdict")
            bad = d / "bad.alethe"
            bad.write_text(body.replace(":args (" + weights[0], ":args (0.0"))
            cmd[2:4] = [bad, d / "bad.ump"]
            if "weighted variables do not cancel" not in run(cmd, 1):
                raise ValueError(
                    "incorrect coefficient was not rejected at cancellation"
                )
            writer.writerow((i, "accepted", "challenge proven", "rejected"))
            f.flush()


if __name__ == "__main__":
    main()
