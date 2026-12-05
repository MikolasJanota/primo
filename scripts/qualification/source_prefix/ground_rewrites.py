#!/usr/bin/env python3
"""Check ground-fold controls and replay the early failures in an easy-corpus CSV."""

import argparse
import csv
import os
from pathlib import Path

from easy_corpus import digest, replay, run_stage, save, screen

# SAT controls challenge the same early-false certificate with a true assertion.
CONTROLS = [
    ("literal", "unsat", "(= 1 0)"),
    ("distinct-numerals", "unsat", "(= 2 3)"),
    ("boolean-equality", "unsat", "(not (= (< (+ 1 1) 3) (<= 0 1)))"),
    ("strict", "unsat", "(< 1 0)"),
    ("reflexive", "sat", "(= 1 1)"),
    ("true-strict", "sat", "(< 0 1)"),
    ("non-strict", "unsat", "(<= 2 (- 3))"),
    ("equal-negative", "unsat", "(not (= (- 3) (- 3)))"),
    ("nested", "unsat", "(or (< (+ (/ 1 2) (/ 1 2)) 1) (not (<= (- 3) (- 2))))"),
    ("nested-true", "sat", "(= (+ (/ 1 2) (/ 1 2)) 1)"),
    ("negated-order", "unsat", "(not (< (- 3) (/ 1 2)))"),
    ("reverse-substitution", "unsat", "(and (= 2 t) (< (+ t 2) 1))"),
    ("and-substitution", "unsat", "(and (= t 0) (not (<= t 1)))"),
    ("guarded-substitution", "sat", "(and (or (= t 0) (= t 2)) (not (<= t 1)))"),
]
EARLY = "(primo-source-prefix-v1 (bindings (:early-false)) (cnf (clause)))\n"
REFUSAL = "original source does not establish a contradiction"


def challenge_sat(src, directory, row, tools):
    prefix = directory / "prefix"
    prefix.write_text(EARLY)
    challenge = directory / "challenge"
    um = tools["um"]
    row["challenge"] = run_stage(
        directory,
        "challenge",
        [um / "smt/build-lra-challenge", tools["base"], src, challenge],
        30,
    )
    if row["challenge"]["status"] != "ok":
        return "challenge_error"
    row["prove"] = run_stage(
        directory,
        "prove",
        [
            um / "smt/prove-lra",
            challenge,
            prefix,
            directory / "proof",
            "--source-prefix",
            "--cadical",
            tools["cadical"],
        ],
        30,
    )
    if row["prove"]["rc"] == 1 and REFUSAL in (directory / "prove.log").read_text():
        return "rejected"
    return "unexpected_producer_result"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, help="frozen easy-corpus results.csv")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    tools = {
        "primo": Path(os.environ["PRIMO_WORKDIR"]) / "build-slurm-rel/primo",
        "z3": os.environ["PRIMO_SPLIT_REFERENCE"],
        "um": Path(os.environ["PRIMO_PREFIX_UM"]),
        "base": os.environ["PRIMO_PREFIX_AXIOMS"],
        "cadical": os.environ["PRIMO_SAT_SOLVER"],
    }
    inputs = []
    for name, expected, formula in CONTROLS:
        declaration = "(declare-const t Real)\n" if " t" in formula else ""
        data = f"(set-logic QF_LRA)\n{declaration}(assert {formula})\n(check-sat)\n".encode()
        inputs.append((name, expected, data, None))
    if args.baseline:
        with args.baseline.open(newline="") as stream:
            for index, row in enumerate(csv.DictReader(stream)):
                if row["result"] != "unproved_early_contradiction":
                    continue
                src = Path(os.environ["PRIMO_CORPUS"]) / row["path"]
                if digest(src) != row["sha256"]:
                    raise ValueError(f"input changed: {src}")
                inputs.append(
                    (f"case-{index:04}", "unsat", src.read_bytes(), row["path"])
                )

    failures = []
    for name, expected, data, path in inputs:
        directory = out / name
        directory.mkdir()
        src = directory / "input.smt2"
        src.write_bytes(data)
        row = {"name": name, "expected": expected, "path": path, "sha256": digest(src)}
        result = screen(src, directory, row, tools, expected)
        if result == "eligible":
            if expected == "sat":
                result = challenge_sat(src, directory, row, tools)
            else:
                result = replay(src, directory, row, tools)
                if (
                    result == "prove_exit"
                    and row["prove"]["rc"] == 1
                    and REFUSAL in (directory / "prove.log").read_text()
                ):
                    result = "unproved"
        row["result"] = result
        save(directory / "result.json", row)
        print(name, expected, result, path or "", sep="\t", flush=True)
        allowed = {"rejected"} if expected == "sat" else {"verified"}
        if path:
            allowed.add("unproved")
        if result not in allowed:
            failures.append(name)
    if failures:
        raise SystemExit("Failed checks: " + ", ".join(failures))


if __name__ == "__main__":
    main()
