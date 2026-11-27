#!/usr/bin/env python3
"""Check fresh small UNSAT CNFs with CaDiCaL and both uM LRAT backends on SLURM."""

from __future__ import annotations

import argparse
import itertools
import json
import os
import random
import subprocess
from pathlib import Path

from micromath_stress import digest
from replay_checker_handoff import CADICAL_SHA256
from replay_checker_update import FUZZ_BINARIES, build_hashes
from stream_arithmetic_certificate import limited


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("checker", "build-report", "cadical", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--checker-git", required=True)
    parser.add_argument("--count", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=20261127)
    args = parser.parse_args()
    if not os.environ.get("SLURM_JOB_ID") or args.count < 1:
        parser.error("requires SLURM and a positive count")
    for name in ("checker", "build_report", "cadical", "out"):
        setattr(args, name, getattr(args, name).resolve())
    hashes = build_hashes(
        args.checker, args.build_report, args.checker_git, required=FUZZ_BINARIES
    )
    if digest(args.cadical) != CADICAL_SHA256:
        raise ValueError("unqualified reference SAT executable")
    args.out.mkdir(parents=True, exist_ok=False)
    rng = random.Random(args.seed)
    report = {
        "job_id": os.environ["SLURM_JOB_ID"],
        "checker_git": args.checker_git,
        "binary_sha256": hashes,
        "workflow_sha256": digest(Path(__file__)),
        "seed": args.seed, "count": args.count,
        "reference_sha256": CADICAL_SHA256,
        "pass": 0, "kernel_verified_proofs": 0, "failures": 0,
        "timeout": 0, "unsupported": 0, "wrong_answer": 0,
        "crash": 0, "parser_type_error": 0, "reference_disagreement": 0,
        "reference_command": "cadical -q -n --lrat --no-binary --no-factor input.cnf input.lrat",
        "generator": "All assignments blocked on 2..5 selected variables, plus random redundant clauses and permutations",
        "limits": {"address_bytes": 5368709120, "seconds": None},
    }

    def checkpoint():
        (args.out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")

    def run(command, output, expected=0, **kwargs):
        with output.open("wb") as err:
            p = subprocess.run(limited(command), stderr=err, stdout=subprocess.PIPE, check=False, **kwargs)
        if p.returncode != expected:
            report["crash"] += p.returncode < 0
            report["reference_disagreement"] += expected == 20
            report["last_exit_code"] = p.returncode
            raise RuntimeError(f"{command[0]} exited {p.returncode}: {output}")
        return p.stdout

    environment = {k: v for k, v in os.environ.items()
                   if not k.startswith("MICROMATH_")}
    checkpoint()
    for index in range(args.count):
        case = args.out / f"case-{index:04d}"
        case.mkdir()
        try:
            width = rng.randint(2, 5)
            nvars = width + rng.randint(0, 5)
            variables = rng.sample(range(1, nvars + 1), width)
            clauses = [[sign * v for sign, v in zip(signs, variables)]
                       for signs in itertools.product((-1, 1), repeat=width)]
            # All assignments on the selected variables are blocked. Random
            # extra clauses, duplicates and orderings cannot make this SAT.
            for _ in range(rng.randint(0, 24)):
                clauses.append([rng.choice((-1, 1)) * rng.randint(1, nvars)
                                for _ in range(rng.randint(1, 4))])
            rng.shuffle(clauses)
            for clause in clauses:
                rng.shuffle(clause)
            cnf, lrat, axioms, goal = [case / s for s in ("input.cnf", "input.lrat", "axioms", "goal")]
            cnf.write_text(f"p cnf {nvars} {len(clauses)}\n" + "".join(
                " ".join(map(str, c)) + " 0\n" for c in clauses))
            run([args.cadical, "-q", "-n", "--lrat", "--no-binary", "--no-factor", cnf, lrat],
                case / "reference.err", expected=20)
            run([args.checker / "build-axioms", "--boolean", axioms], case / "axioms.err")
            run([args.checker / "sat/build-challenge", axioms, cnf, goal], case / "challenge.err")
            for filters in ("0", "1"):
                proof = case / ("proof-" + filters)
                run([args.checker / "sat/prove-lrat", goal, lrat, proof, "--raw"],
                    case / ("producer-" + filters + ".err"),
                    env=dict(environment, MICROMATH_SAT_FILTERS=filters))
                result = run([args.checker / "check-solution", goal, proof],
                             case / ("kernel-" + filters + ".err"))
                if result != b"challenge proven\n":
                    raise RuntimeError("independent kernel did not prove the challenge")
                report["kernel_verified_proofs"] += 1
            report["pass"] += 1
        except BaseException as error:
            report["failures"] += 1
            report["failure_case"] = index
            report["error"] = f"{type(error).__name__}: {error}"
            checkpoint()
            raise
        else:
            # Successful small inputs need no retained proofs. Failed inputs
            # and their exact trace remain in the case directory above.
            for path in case.iterdir():
                path.unlink()
            case.rmdir()
        checkpoint()
    report["finished"] = True
    checkpoint()


if __name__ == "__main__":
    main()
