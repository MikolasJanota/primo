#!/usr/bin/env python3
"""Preserve an unsupported selected negative unit over a Real comparison in ddSMT."""

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from check_gate_clause import run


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
    failed = re.search(r"Unsupported source-prefix input\.(\d+)\b", result.stdout)
    if result.returncode != 1 or failed is None:
        return False
    bindings, cnf = prefix.read_text().split("(cnf", 1)
    if not bindings.startswith("(primo-source-prefix-v2 (bindings\n"):
        return False
    # In v2 the producer prints one binding per line, without fresh definitions.
    terms = [s.strip() for s in bindings.splitlines()[1:] if s.strip()]
    clauses = re.findall(r"\(clause\s*([^()]*)\)", cnf.split("(theory", 1)[0])
    literals = list(map(int, clauses[int(failed[1])].split()))
    return (
        len(literals) == 1
        and 1 <= -literals[0] <= len(terms)
        and terms[-literals[0] - 1].startswith("(<= ")
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        try:
            if reproduces(Path(sys.argv[1]).resolve(), Path(tmp)):
                print("unsupported-selected-negative-order-unit")
                sys.exit(0)
        except (IndexError, ValueError, subprocess.TimeoutExpired):
            pass
    sys.exit(1)
