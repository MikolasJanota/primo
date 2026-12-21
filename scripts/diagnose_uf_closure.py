"""Test which additional equality facts close a source abstraction. Emits no proof."""

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch

from check_lra_certificate import parse, spelling
from complete_uf_alethe import complete
from uf_source_audit import source_copy


def analyze(work, rows, atoms, cadical, _out, _retry=None, *, refine=None):
    if refine is not None:
        raise ValueError("diagnosis requires an unrefined abstraction")
    # Diagnostic variants only. A producer must still derive each extra clause.
    ids = {name: i for i, name in atoms.items()}
    symmetry, reflexive = [], []
    for i, name in atoms.items():
        if not name.startswith("(= "):
            continue
        _, left, right = parse(name)
        other = ids.get(spelling(["=", right, left]))
        if left == right:
            reflexive.append([i])
        elif other and other > i:
            symmetry.extend([[-i, other], [i, -other]])
    variants = {
        "original": [],
        "symmetry": symmetry,
        "reflexivity": reflexive,
        "both": symmetry + reflexive,
    }
    result = {
        "atoms": len(atoms),
        "clauses": len(rows),
        "pairs": len(symmetry) // 2,
        "reflexive": len(reflexive),
    }
    cnf = work / "query.cnf"
    for key, extra in variants.items():
        with cnf.open("w") as stream:
            print("p cnf", len(atoms), len(rows) + len(extra), file=stream)
            for _, clause in rows.values():
                print(*clause, 0, file=stream)
            for clause in extra:
                print(*clause, 0, file=stream)
        proc = subprocess.run(
            [
                cadical,
                "-q",
                "-n",
                "--lrat",
                "--no-binary",
                "--no-factor",
                cnf,
                work / (key + ".lrat"),
            ],
            stdout=subprocess.PIPE,
            timeout=120,
            check=False,
        )
        result[key] = [proc.returncode, proc.stdout.decode().strip()]
    print(json.dumps(result), flush=True)
    raise Diagnosed


class Diagnosed(Exception):
    """Stop before publication."""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("solver", "reader", "input"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    if not os.getenv("SLURM_JOB_ID"):
        raise SystemExit("SLURM required")
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        source = work / "source.smt2"
        source.write_text(source_copy(args.input.read_text(), {}))
        for mode in ("core", "none"):
            target = work / mode
            proc = subprocess.run(
                [
                    args.solver,
                    "--quiet",
                    "--preprocessing-mode=off",
                    "--export-cnf-reduction=" + mode,
                    "--export-alethe-fragment",
                    target,
                    args.input,
                ],
                stdout=subprocess.PIPE,
                check=True,
                timeout=120,
            )
            if proc.stdout.strip() != b"unsat":
                raise ValueError(proc.stdout)
            print(args.input.name, mode, flush=True)
            with patch("complete_uf_alethe.close", analyze):
                try:
                    complete(
                        source,
                        target.with_suffix(".alethe"),
                        work / "unused",
                        os.environ["CADICAL"],
                        os.environ["CARCARA"],
                        source=True,
                        uf_reader=args.reader,
                    )
                except Diagnosed:
                    continue
                raise ValueError("expected propositional closure")


if __name__ == "__main__":
    main()
