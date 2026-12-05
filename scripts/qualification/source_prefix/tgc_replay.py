#!/usr/bin/env python3
"""Replay TGC early refutations and challenge the producer and kernel independently."""

import argparse
import os
from pathlib import Path

from easy_corpus import digest, replay, run_stage, screen
from ground_rewrites import EARLY

TGC = ("tgc_io-safe-1.smt2", "tgc_io-nosafe-1.smt2")
SAFE_PROPERTY = (
    "(or (and (and ?v_7 x_19) (or x_16 ?v_27)) (and (and ?v_0 x_1) (or x_4 ?v_23)))"
)
REPLAY = "reconstructing the original Boolean CNF for LRAT replay"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--reduced", type=Path, help="additional delta-debugged safe input"
    )
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    um = Path(os.environ["PRIMO_PREFIX_UM"])
    tools = {
        "primo": Path(os.environ["PRIMO_WORKDIR"]) / "build-slurm-rel/primo",
        "z3": os.environ["PRIMO_SPLIT_REFERENCE"],
        "cadical": os.environ["PRIMO_SAT_SOLVER"],
        "um": um,
        "base": os.environ["PRIMO_PREFIX_AXIOMS"],
    }
    sources = [Path(os.environ["PRIMO_CORPUS"]) / "sal/tgc" / name for name in TGC]
    if args.reduced:
        sources.append(args.reduced.resolve())
    for source in sources:
        directory = out / source.stem
        directory.mkdir()
        row = {}
        if screen(source, directory, row, tools, "unsat") != "eligible":
            raise ValueError(f"{source}: verdict disagreement or screen failure")
        if replay(source, directory, row, tools) != "verified":
            raise ValueError(f"{source}: proof incomplete")
        actual = "".join((directory / "prefix").read_text().split())
        if actual != "".join(EARLY.split()):
            raise ValueError(f"{source}: expected an early-false prefix")
        log = (directory / "prove.log").read_text()
        if REPLAY not in log or "0/0 theory conflicts" not in log:
            raise ValueError(
                f"{source}: expected original-CNF replay with zero conflict lemmas"
            )
        print(source.name, digest(source), row["proof_sha256"], row["proof_bytes"])

    # Removing the safety property leaves the original transition system.
    directory = out / "weakened"
    directory.mkdir()
    original = sources[0].read_text()
    if original.count(SAFE_PROPERTY) != 1:
        raise ValueError("the expected TGC safety property has changed")
    weaker = directory / "input.smt2"
    weaker.write_text(
        original.replace(SAFE_PROPERTY, "true").replace(":status unsat", ":status sat")
    )
    if screen(weaker, directory, {}, tools, "sat") != "eligible":
        raise ValueError("weakened TGC must admit a model in both solvers")
    challenge = directory / "challenge"
    if run_stage(
        directory,
        "build",
        [um / "smt/build-lra-challenge", tools["base"], weaker, challenge],
        30,
    )["rc"]:
        raise ValueError("weakened challenge build failed")

    genuine = out / sources[0].stem

    def prove(target, sat):
        return [
            um / "smt/prove-lra",
            target,
            genuine / "prefix",
            directory / "attempt",
            "--source-prefix",
            "--cadical",
            sat,
        ]

    rejected = run_stage(directory, "sat", prove(challenge, tools["cadical"]), 30)
    if (
        rejected["rc"] != 1
        or "source abstraction is SAT" not in (directory / "sat.log").read_text()
    ):
        raise ValueError("expected SAT rejection of original early-false marker")
    rejected = run_stage(
        directory,
        "old-proof",
        [um / "check-solution", challenge, genuine / "proof"],
        30,
    )
    if (
        rejected["rc"] != 1
        or "invalid solution"
        not in (directory / "old-proof.log").read_text().splitlines()
    ):
        raise ValueError("expected saved proof to fail on the weakened source")

    # A purported UNSAT exit supplies no derivation of the empty clause.
    fake = directory / "spurious-unsat"
    fake.write_text('#!/bin/sh\nfor path do :; done\n: > "$path"\nexit 20\n')
    fake.chmod(0o755)
    rejected = run_stage(
        directory, "empty-trace", prove(genuine / "challenge", fake), 30
    )
    if (
        rejected["rc"] != 1
        or "no empty clause or global contradiction was proved"
        not in (directory / "empty-trace.log").read_text()
    ):
        raise ValueError("expected an LRAT rejection for a spurious UNSAT exit")
    print("SAT weakening, cross-challenge proof and spurious LRAT controls passed")


if __name__ == "__main__":
    main()
