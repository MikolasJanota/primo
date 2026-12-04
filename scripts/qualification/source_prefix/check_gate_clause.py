#!/usr/bin/env python3
"""ddSMT predicate for an unproved positive clause over two conjunctions."""

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def run(cmd, directory):
    return subprocess.run(
        cmd,
        cwd=directory,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
        text=True,
        timeout=4,
    )


def reproduces(source, directory):
    solver = Path(os.environ["PRIMO_WORKDIR"]) / "build-slurm-rel/primo"
    um = Path(os.environ["PRIMO_PREFIX_UM"])
    prefix = directory / "obligations"
    for cmd in (
        [os.environ["PRIMO_SPLIT_REFERENCE"], "-smt2", source],
        [solver, "--quiet", "--export-source-prefix", prefix, source],
    ):
        result = run(cmd, directory)
        if result.returncode or result.stdout.strip() != "unsat":
            return False

    challenge = directory / "challenge"
    base = os.environ["PRIMO_PREFIX_AXIOMS"]
    if run(
        [um / "smt/build-lra-challenge", base, source, challenge], directory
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

    # Primo prints one binding per line. Real definitions consume no SAT IDs.
    bindings, cnf = prefix.read_text().split("(cnf", 1)
    terms = [
        s.strip()
        for s in bindings.splitlines()[1:]
        if not s.strip().startswith("(:define-")
    ]
    clauses = re.findall(r"\(clause\s*([^()]*)\)", cnf.split("(theory", 1)[0])
    literals = list(map(int, clauses[int(failed[1])].split()))
    return len(literals) == 2 and all(
        0 < lit <= len(terms) and terms[lit - 1].startswith("(and ") for lit in literals
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        try:
            if reproduces(Path(sys.argv[1]).resolve(), Path(tmp)):
                print("UNSAT-unproved-disjunction-of-two-conjunctions")
                sys.exit(0)
        except (subprocess.TimeoutExpired, IndexError, ValueError):
            pass
    sys.exit(1)
