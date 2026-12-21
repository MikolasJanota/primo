"""Check unchanged QG or eq_diamond UNSAT inputs with complete EUF replay."""

import argparse
import gzip
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

from uf_source_audit import certify
from uf_source_probe import EXAMPLES


def cases(manifest, family):
    with gzip.open(manifest, "rt") as stream:
        for row in map(json.loads, stream):
            if row["path"].startswith(family + "/") and row["expected"] == "unsat":
                yield row["path"], row["sha256"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "root", "solver", "um"):
        parser.add_argument(name, type=Path)
    parser.add_argument(
        "--preprocessing", choices=("off", "basic", "auto"), default="off"
    )
    subset = parser.add_mutually_exclusive_group()
    parser.add_argument(
        "--direct",
        action="store_true",
        help="export conditional proofs and forbid residual solving",
    )
    subset.add_argument("--diamonds", action="store_true")
    subset.add_argument("--examples", action="store_true")
    subset.add_argument("--selection", type=Path, help="one relative QG path per line")
    args = parser.parse_args()
    family, count = (
        ("eq_diamond", 100) if args.diamonds else ("QG-classification", 3859)
    )
    entries = list(cases(args.manifest, family))
    if len(entries) != count or len(dict(entries)) != count:
        raise ValueError("unexpected family manifest")
    if args.examples or args.selection:
        hashes = dict(entries)
        paths = (
            ["QG-classification/" + p for p in EXAMPLES]
            if args.examples
            else args.selection.read_text().splitlines()
        )
        if not paths or len(set(paths)) != len(paths):
            raise ValueError("empty or duplicate selection")
        entries = [(p, hashes[p]) for p in paths]
    task = int(os.environ["SLURM_ARRAY_TASK_ID"])
    size = int(os.environ["SLURM_ARRAY_TASK_COUNT"])
    out = Path("qg-" + os.environ["SLURM_ARRAY_JOB_ID"])
    out.mkdir(exist_ok=True)
    um = args.um.resolve()
    with (
        tempfile.TemporaryDirectory() as tmp,
        (out / f"{task}.jsonl").open("x", buffering=1) as stream,
    ):
        ax = Path(tmp) / "ax"
        subprocess.run([um / "build-axioms", "--fragment", "equality", ax], check=True)
        for rel, digest in entries[task::size]:
            path = args.root / rel
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError(rel)
            row = {"path": rel, "sha256": digest, "stage": "source"}
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                certify(
                    row,
                    path,
                    args.solver,
                    um,
                    ax,
                    Path(work),
                    preprocessing=args.preprocessing,
                    direct=args.direct,
                )
            print(json.dumps(row), file=stream)


if __name__ == "__main__":
    main()
