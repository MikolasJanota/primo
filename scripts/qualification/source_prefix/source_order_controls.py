#!/usr/bin/env python3
"""Exercise original comparison clauses under the source-prefix SLURM environment."""

import argparse
import os
import sys
from pathlib import Path

from easy_corpus import answer, digest, run_stage, save


def check(directory, family, declarations, assertion, changed_assertion):
    directory.mkdir(parents=True)
    um = Path(os.environ["PRIMO_PREFIX_UM"])
    cadical = os.environ["PRIMO_SAT_SOLVER"]
    z3 = os.environ["PRIMO_SPLIT_REFERENCE"]
    axioms = os.environ["PRIMO_PREFIX_AXIOMS"]

    def run(label, command, success=True):
        stage = run_stage(directory, label, command, 30)
        if (
            (stage["status"] == "ok") != success
            or stage["status"] == "timeout"
            or stage["rc"] < 0
        ):
            raise ValueError(f"{family}/{label}: {stage}")
        return (directory / (label + ".log")).read_text()

    def source(stem, body, verdict):
        src = directory / stem
        src.write_text(f"(set-logic QF_LRA){declarations}(assert {body})(check-sat)\n")
        label = stem + "-reference"
        run(label, [z3, "-smt2", src])
        if answer(directory / (label + ".log")) != verdict:
            raise ValueError(f"{family}/{label}: expected {verdict}")
        challenge = directory / (stem + ".challenge")
        run(
            stem + "-challenge",
            [um / "smt/build-lra-challenge", axioms, src, challenge],
        )
        return src, challenge

    def prove(challenge, sidecar, proof):
        return [
            um / "smt/prove-lra",
            challenge,
            sidecar,
            proof,
            "--alethe",
            "--cadical",
            cadical,
        ]

    src, challenge = source("original", assertion, "unsat")
    empty, sidecar, proof, trial = (
        directory / s for s in ("empty", "sidecar", "proof", "trial")
    )
    empty.write_text("")
    if (
        "s SATISFIABLE"
        not in run("without-lemmas", prove(challenge, empty, trial), False).splitlines()
    ):
        raise ValueError(
            "the Boolean abstraction must be satisfiable without the lemma"
        )
    generator = Path(__file__).with_name("source_order_clauses.py").resolve()
    run("generate", [sys.executable, generator, src, empty, sidecar])
    report = run("prove", prove(challenge, sidecar, proof))
    used = "1/2" if family == "pair" else "1/1"
    if f"{used} theory conflicts" not in report:
        raise ValueError(f"{family}: expected {used} consumed theory clauses")
    if (
        "challenge proven"
        not in run("kernel", [um / "check-solution", challenge, proof]).splitlines()
    ):
        raise ValueError(f"{family}: missing kernel verdict")
    changed, second = source("changed", changed_assertion, "sat")
    if (
        "s SATISFIABLE"
        not in run("changed-prove", prove(second, sidecar, trial), False).splitlines()
    ):
        raise ValueError("the changed abstraction must be satisfiable")
    if (
        "invalid solution"
        not in run(
            "changed-kernel", [um / "check-solution", second, proof], False
        ).splitlines()
    ):
        raise ValueError("the kernel must reject the proof on the changed challenge")
    if family == "pair":
        damaged = directory / "damaged"
        damaged.write_text(sidecar.read_text().replace("1/2", "1/3"))
        if "do not cancel" not in run(
            "bad-weight", prove(challenge, damaged, trial), False
        ):
            raise ValueError("the damaged coefficient must fail cancellation")
    save(
        directory / "result.json",
        {
            "input": digest(src),
            "sidecar": digest(sidecar),
            "proof": digest(proof),
            "changed": digest(changed),
            "used": used,
            "result": "verified",
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    out = parser.parse_args().out.resolve()
    check(out / "ground", "ground", "", "(< (+ 1 2) 3)", "(<= (+ 1 2) 3)")
    check(
        out / "pair",
        "pair",
        "(declare-const x Real)(declare-const y Real)",
        "(and (< (+ x 1) y) (<= (* 2 y) (+ (* 2 x) 2)))",
        "(and (<= (+ x 1) y) (<= (* 2 y) (+ (* 2 x) 2)))",
    )


if __name__ == "__main__":
    main()
