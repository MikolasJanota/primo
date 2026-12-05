#!/usr/bin/env python3
"""ddSMT predicate for an agreed UNSAT verdict with an unproved early-false prefix."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from check_gate_clause import run
from ground_rewrites import EARLY, REFUSAL


def reproduces(source, directory):
    solver = Path(os.environ["PRIMO_WORKDIR"]) / "build-slurm-rel/primo"
    um = Path(os.environ["PRIMO_PREFIX_UM"])
    prefix, challenge = directory / "prefix", directory / "challenge"
    for cmd in (
        [os.environ["PRIMO_SPLIT_REFERENCE"], "-smt2", source],
        [solver, "--quiet", "--export-source-prefix", prefix, source],
    ):
        result = run(cmd, directory)
        if result.returncode or result.stdout.strip() != "unsat":
            return False
    if "".join(prefix.read_text().split()) != "".join(EARLY.split()):
        return False
    if run(
        [
            um / "smt/build-lra-challenge",
            os.environ["PRIMO_PREFIX_AXIOMS"],
            source,
            challenge,
        ],
        directory,
    ).returncode:
        return False
    result = run(
        [
            um / "smt/prove-lra",
            challenge,
            prefix,
            directory / "proof",
            "--source-prefix",
            "--cadical",
            os.environ["PRIMO_SAT_SOLVER"],
        ],
        directory,
    )
    return result.returncode == 1 and REFUSAL in result.stdout


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        try:
            if reproduces(Path(sys.argv[1]).resolve(), Path(tmp)):
                print("unproved-early-contradiction")
                sys.exit(0)
        except subprocess.TimeoutExpired:
            pass
    sys.exit(1)
