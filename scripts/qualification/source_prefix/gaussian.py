#!/usr/bin/env python3
"""Replay a selected Gaussian fact against original assertions and corrupt its dependencies."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

SOURCE = """(set-logic QF_LRA)
(declare-const x Real)
(declare-const y Real)
(declare-const z Real)
(declare-const guard Bool)
(assert (= (+ x y) 3))
(assert (= (- x y) 1))
(assert (<= (+ x z) 5))
(assert (> z 3))
(check-sat)
"""
SECOND = "(assert (= (- x y) 1))"


def invoke(cmd, log, succeeds=True):
    with log.open("wb") as stream:
        result = subprocess.run(
            cmd, stdout=stream, stderr=subprocess.STDOUT, timeout=60, check=False
        )
    if (result.returncode == 0) != succeeds or result.returncode < 0:
        raise RuntimeError(f"{cmd[0]} returned {result.returncode} (see {log})")
    return log.read_text()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("solver", "um", "base", "cadical", "reference", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)

    def run_case(name, script, expected, options=()):
        d = out / name
        d.mkdir()
        src = d / "original.smt2"
        src.write_text(script)
        ref = invoke([args.reference, "-smt2", src], d / "z3.log")
        solver = invoke(
            [
                args.solver,
                "--quiet",
                *options,
                "--export-source-prefix",
                d / "prefix",
                src,
            ],
            d / "export.log",
        )
        if ref.strip() != expected or solver.strip() != expected:
            raise RuntimeError(f"{name}: {ref!r} / {solver!r}")
        invoke(
            [args.um / "smt/build-lra-challenge", args.base, src, d / "challenge"],
            d / "challenge.log",
        )
        return d

    def prove(d, prefix, log, succeeds=True):
        return invoke(
            [
                args.um / "smt/prove-lra",
                d / "challenge",
                prefix,
                d / "proof",
                "--source-prefix",
                "--cadical",
                args.cadical,
            ],
            log,
            succeeds,
        )

    def check(d):
        if (
            "challenge proven"
            not in invoke(
                [args.um / "check-solution", d / "challenge", d / "proof"],
                d / "kernel.log",
            ).splitlines()
        ):
            raise RuntimeError(f"{d.name}: missing kernel verdict")

    base = run_case("gaussian", SOURCE, "unsat")
    prefix = (base / "prefix").read_text()
    linear = re.search(
        r"\(linear \(= x 2\) \(weight (\d+) \(/ 1 2\)\) \(weight (\d+) \(/ 1 2\)\)\)",
        prefix,
    )
    if (
        not linear
        or "(substitute (<= z 3)" not in prefix
        or not prefix.startswith("(primo-source-prefix-v4 ")
    ):
        raise RuntimeError(f"missing selected Gaussian bound: {prefix}")
    checked = prove(base, base / "prefix", base / "prove.log")
    if not all(
        re.search(rf"checked fact \d+ \({rule}\)", checked)
        for rule in ("linear", "substitute", "normalize")
    ):
        raise RuntimeError("linear, substitution and normalization must be consumed")
    check(base)
    summary = {
        "kernel_proof": digest(base / "proof"),
        "original": digest(base / "original.smt2"),
        "prefix": digest(base / "prefix"),
    }
    variants = {
        "weight": prefix.replace(linear[0], linear[0].replace("(/ 1 2)", "(/ 1 3)", 1)),
        "reference": prefix.replace("(source 1)", "(source 500)"),
        "wrong-source": prefix.replace("(source 1)", "(source 2)"),
        "unknown": prefix.replace("(linear ", "(unrecognized "),
        "conclusion": prefix.replace("(substitute (<= z 3)", "(substitute (<= z 2)"),
        "out-of-range-predecessor": prefix.replace(
            f"(weight {linear[1]} ", "(weight 500 "
        ),
        "forward-reference": prefix.replace(f"(weight {linear[1]} ", "(weight 5 "),
    }
    for name, damaged in variants.items():
        d = out / ("corrupt-" + name)
        d.mkdir()
        (d / "challenge").symlink_to(base / "challenge")
        path = d / "prefix"
        if damaged == prefix:
            raise RuntimeError(f"{name}: ineffective mutation")
        path.write_text(damaged)
        prove(d, path, d / "prove.log", False)
    for name, s in (
        ("missing", SOURCE.replace(SECOND, "")),
        ("guarded", SOURCE.replace(SECOND, "(assert (=> guard (= (- x y) 1)))")),
    ):
        d = run_case(name, s, "sat")
        prove(d, base / "prefix", d / "prove.log", False)
        invoke(
            [args.um / "check-solution", d / "challenge", base / "proof"],
            d / "kernel.log",
            False,
        )
    for name, assertions in (
        ("boolean", "(declare-const b Bool)(assert (not (=> b b)))"),
        ("arithmetic", "(declare-const x Real)(assert (< (+ x 1) x))"),
    ):
        options = (
            ("--arithmetic-atom-canonicalization",) if name == "arithmetic" else ()
        )
        d = run_case(
            name, "(set-logic QF_LRA)" + assertions + "(check-sat)", "unsat", options
        )
        text = (d / "prefix").read_text()
        replay = prove(d, d / "prefix", d / "prove.log")
        if "(:early-false)" not in text or "checked fact" not in replay:
            raise RuntimeError(
                f"{name}: expected the selected early contradiction to consume a fact"
            )
        check(d)
        summary[name + "_proof"] = digest(d / "proof")
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    main()
