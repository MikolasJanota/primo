"""Check cache reuse across assumption formulas and reject a different rational."""

import argparse
import csv
import random
import re
import subprocess
from pathlib import Path


def run(command, expected=0):
    p = subprocess.run(command, capture_output=True, text=True, timeout=60, check=False)
    log = p.stdout + p.stderr
    if p.returncode != expected:
        raise RuntimeError(f"{command} returned {p.returncode}: {log}")
    return log


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("um", "axioms", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--shards", type=int, default=1)
    parser.add_argument("--shard", type=int, default=0)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / f"shard-{args.shard}.csv").open("x") as report:
        writer = csv.writer(report)
        writer.writerow(
            (
                "case",
                "source",
                "written",
                "reductions",
                "division_hits",
                "transport_hits",
                "kernel",
                "negative",
            )
        )
        for i in range(args.shard, args.count, args.shards):
            rng = random.Random(28000 + i)
            n = rng.randint(1, 100)
            if i == 0:
                original, written = "1", "1.0"
            elif i == 1:
                original, written = "0", "0.0"
            elif i == 2:
                original, written = str(n), f"(/ {n} 1)"
            elif i % 2:
                original, written = f"(/ {2 * n + 1} 2)", f"{n}.500"
            else:
                original, written = str(n), f"{n}.00"
            d = args.output / str(i)
            d.mkdir()
            source, proof, ch, solution = (
                d / s for s in ("source.smt2", "proof.alethe", "challenge", "solution")
            )
            source.write_text(
                f"(set-logic QF_LRA)(declare-const x Real)\n(assert (<= x {original}))\n"
                f"(assert (not (= (+ x {original}) (+ x {original}))))(check-sat)\n"
            )
            body = (
                f"(define-fun q () Real {written})\n(define-fun t () Real (+ x q))\n"
                "(assume bound (<= x q))\n(assume again (<= x q))\n(assume neg (not (= t t)))\n"
                "(step r (cl (= t t)) :rule refl)\n(step end (cl) :rule resolution :premises (r neg))\n"
            )
            proof.write_text(body)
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
            log = run(cmd)
            match = re.search(
                r"(\d+) reductions, (\d+) cached division hits, (\d+) cached transports",
                log,
            )
            if (
                not match
                or min(map(int, match.groups())) < 1
                or (i == 0 and int(match[1]) != 1)
            ):
                raise ValueError(log)
            if "challenge proven" not in run(
                [args.um / "check-solution", ch, solution]
            ):
                raise ValueError("missing kernel verdict")
            bad = d / "bad.alethe"
            bad.write_text(body.replace(written, "1.1", 1))
            cmd[2], cmd[3] = bad, d / "bad.ump"
            if "step bound: formula is not an original assertion" not in run(cmd, 1):
                raise ValueError("mutation failed at an unexpected step")
            if i == 0:
                # Exercise a miss after the legitimate transports are resident.
                warm = d / "warm-bad.alethe"
                warm.write_text(
                    body.replace("(step r ", "(assume altered (<= x 1.1))\n(step r ")
                )
                cmd[2] = warm
                if "step altered: formula is not an original assertion" not in run(
                    cmd, 1
                ):
                    raise ValueError("different rational reused a cached premise")
            writer.writerow(
                (i, original, written, *match.groups(), "challenge proven", "rejected")
            )
            report.flush()


if __name__ == "__main__":
    main()
