#!/usr/bin/env python3
"""Reference and independent-certificate gate for bounded LIA reconstruction."""

from __future__ import annotations

import argparse
import os
import random
import subprocess
import time
from collections import Counter
from pathlib import Path

from check_lia_certificate import check_file
from check_lra_certificate import parse
from micromath_stress import digest, write_json
from qualify_alethe_lia import match


def numeral(value):
    return str(value) if value >= 0 else f"(- {-value})"


def polynomial(coefficients):
    terms = [f"(* {numeral(c)} x{i})" for i, c in enumerate(coefficients) if c]
    return "(+ 0 " + " ".join(terms) + ")"


def example(rng, index):
    family = index % 5
    count = 3 if family == 2 else 2
    rows = []
    target = False
    if family == 0:
        # Affine translations and positive rescalings of the documented
        # projection-incompleteness regression; split cuts must recover these.
        tx, ty = rng.randrange(-4, 5), rng.randrange(-4, 5)
        for coefficients, bound in [
            ([11, 13], 45),
            ([-11, -13], -27),
            ([7, -9], 4),
            ([-7, 9], 10),
        ]:
            scale = rng.randrange(1, 5)
            rows.append(
                (
                    [scale * c for c in coefficients],
                    scale * (bound + coefficients[0] * tx + coefficients[1] * ty),
                )
            )
        target = True
    elif family == 1:
        odd = 2 * rng.randrange(-4, 5) + 1
        rows = [([1, 1], odd), ([-1, -1], -odd), ([1, -1], 0), ([-1, 1], 0)]
    elif family == 3:
        witness = [rng.randrange(-3, 4) for _ in range(count)]
        for _ in range(6):
            coefficients = [rng.randrange(-5, 6) for _ in range(count)]
            rows.append(
                (
                    coefficients,
                    sum(a * x for a, x in zip(coefficients, witness))
                    + rng.randrange(4),
                )
            )
    else:
        for _ in range(rng.randrange(3, 8)):
            rows.append(
                ([rng.randrange(-5, 6) for _ in range(count)], rng.randrange(-10, 11))
            )
    if not target:
        for i in range(count):
            coefficients = [0] * count
            coefficients[i] = 1
            rows.append((coefficients, 4))
            rows.append(([-c for c in coefficients], 4))
    rng.shuffle(rows)
    source = "(set-logic QF_LIA)\n" + "".join(
        f"(declare-fun x{i} () Int)\n" for i in range(count)
    )
    for coefficients, bound in rows:
        strict = rng.choice((True, False))
        source += f"(assert ({'<' if strict else '<='} {polynomial(coefficients)} {numeral(bound + int(strict))}))\n"
    return source + "(check-sat)\n", target


def run(command, timeout, prefix):
    started = time.monotonic()
    try:
        result = subprocess.run(
            list(map(str, command)),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        row = {"exit_code": result.returncode, "seconds": time.monotonic() - started}
        stdout, stderr = result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return {"timeout": True, "seconds": time.monotonic() - started}, "", ""
    prefix.with_suffix(".out").write_text(stdout)
    prefix.with_suffix(".err").write_text(stderr)
    return row, stdout, stderr


def replay_alethe(args, directory, source, certificate, options, expected, axioms):
    prepared = directory / "prepared.smt2"
    sidecar = directory / "prepared.smt2.alethe"
    challenge = directory / "challenge.umd"
    solution = directory / "proof.ump"
    checks = [
        (
            "export-alethe",
            [args.solver, *options, "--export-alethe-fragment", prepared, source],
            expected,
        ),
    ]
    if expected == "unsat":
        checks.extend(
            [
                (
                    "challenge",
                    [
                        args.alethe_um / "smt/build-lia-challenge",
                        axioms,
                        prepared,
                        challenge,
                    ],
                    None,
                ),
                (
                    "proof",
                    [
                        args.alethe_um / "smt/prove-lia",
                        challenge,
                        sidecar,
                        solution,
                        "--alethe",
                        "--raw",
                        "--cadical",
                        args.cadical,
                    ],
                    None,
                ),
                (
                    "kernel",
                    [args.alethe_um / "check-solution", challenge, solution],
                    "challenge proven",
                ),
            ]
        )
    for stage, cmd, verdict in checks:
        info, stdout, stderr = run(
            ["prlimit", "--as=5368709120", "--", *cmd], args.timeout, directory / stage
        )
        if info.get("exit_code") != 0 or (
            verdict and verdict not in (stdout + stderr).splitlines()
        ):
            raise ValueError(f"{stage} failed: {info}, {stderr[-500:]}")
        if stage == "export-alethe" and expected == "unsat":
            match(prepared, sidecar, parse(certificate.read_text()))
    if expected == "unsat":
        solution.unlink()
        challenge.unlink()
    elif prepared.exists() or sidecar.exists():
        raise ValueError("unexpected Alethe artifact for a non-UNSAT result")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("solver", "z3", "cadical", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--git", required=True)
    parser.add_argument(
        "--alethe-um",
        type=Path,
        help="also export Alethe and kernel-check each UNSAT result",
    )
    parser.add_argument("--seed", type=int, default=202611130)
    parser.add_argument("--count", type=int, default=250)
    parser.add_argument("--timeout", type=float, default=15)
    args = parser.parse_args()
    if not os.environ.get("SLURM_JOB_ID"):
        parser.error("certificate fuzz batches require SLURM")
    args.out.mkdir(parents=True, exist_ok=False)
    rng = random.Random(args.seed)
    report = {
        "git": args.git,
        "job": os.environ["SLURM_JOB_ID"],
        "seed": args.seed,
        "count": args.count,
        "timeout": args.timeout,
        "reference_command": [str(args.z3), "INPUT"],
        "native_options": [
            "--quiet",
            "--stats",
            "--preprocessing-mode=off",
            "--export-cnf-reduction=core",
        ],
        "binary_sha256": {
            name: digest(getattr(args, name)) for name in ("solver", "z3", "cadical")
        },
        "rows": [],
    }
    axioms = args.out / "axioms.umd"
    if args.alethe_um:
        subprocess.run(
            [args.alethe_um / "build-axioms", "--fragment", "finitary", axioms],
            check=True,
            timeout=args.timeout,
        )
        report["alethe_checker_sha256"] = digest(args.alethe_um / "smt/prove-lia")
    for index in range(args.count):
        directory = args.out / f"{index:04d}"
        directory.mkdir()
        source, target = example(rng, index)
        input_path, certificate = (
            directory / "input.smt2",
            directory / "certificate.sexp",
        )
        input_path.write_text(source)
        reference, refout, _ = run(
            [args.z3, input_path], args.timeout, directory / "reference"
        )
        native, output, error = run(
            [
                args.solver,
                *report["native_options"],
                "--export-cnf",
                certificate,
                input_path,
            ],
            args.timeout,
            directory / "native",
        )
        answer = [
            line
            for line in output.splitlines()
            if line in ("sat", "unsat", "unknown", "unsupported")
        ]
        expected = [
            line for line in refout.splitlines() if line in ("sat", "unsat", "unknown")
        ]
        row = {
            "index": index,
            "target_split_regression": target,
            "reference": reference,
            "native": native,
            "input_sha256": digest(input_path),
        }
        if reference.get("timeout"):
            row["status"] = "reference_timeout"
        elif (
            reference.get("exit_code") != 0
            or len(expected) != 1
            or expected[0] == "unknown"
        ):
            row["status"] = "reference_error"
        elif native.get("timeout"):
            row["status"] = "timeout"
        elif native.get("exit_code") != 0:
            row["status"] = "crash_or_rejection"
        elif (
            answer == ["unknown"]
            and ":export.main-unsat 1" in error
            and expected == ["unsat"]
            and not target
        ):
            row["status"] = "inconclusive_certificate"
        elif answer != expected:
            row["status"] = "wrong_answer_or_missing_regression_proof"
        elif answer == ["unsat"]:
            try:
                row["certificate"] = check_file(certificate, args.cadical)
                row["status"] = "verified"
            except (
                OSError,
                ValueError,
                TypeError,
                IndexError,
                KeyError,
                subprocess.TimeoutExpired,
            ) as failure:
                row["status"] = "invalid_certificate"
                row["diagnostic"] = str(failure)
        else:
            row["status"] = "sat_agrees"
        if args.alethe_um and row["status"] in (
            "verified",
            "sat_agrees",
            "inconclusive_certificate",
        ):
            try:
                replay_alethe(
                    args,
                    directory,
                    input_path,
                    certificate,
                    report["native_options"],
                    answer[0],
                    axioms,
                )
            except ValueError as failure:
                row["status"] = "invalid_alethe"
                row["diagnostic"] = str(failure)
        report["rows"].append(row)
        report["counts"] = dict(Counter(r["status"] for r in report["rows"]))
        write_json(args.out / "summary.json", report)
        if row["status"] not in (
            "verified",
            "sat_agrees",
            "inconclusive_certificate",
            "timeout",
            "reference_timeout",
        ):
            raise SystemExit(1)
    report["finished"] = True
    write_json(args.out / "summary.json", report)


if __name__ == "__main__":
    main()
