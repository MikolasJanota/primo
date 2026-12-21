#!/usr/bin/env python3
"""Index the nonincremental QF_UF corpus once and solve its deterministic shards."""

import hashlib
import json
import os
import random
import sys
from pathlib import Path

from bench_qf_uf_full import discover_files, parse_smtlib_status, run_solver


def profile():
    mode = os.environ.get("UF_PREPROCESSING", "off")
    if mode not in ("off", "basic", "auto"):
        raise ValueError("invalid UF_PREPROCESSING")
    args = ["--quiet", "--preprocessing-mode=" + mode]
    if mode != "off":
        args.append("--no-uf-symmetry-breaking")
    return mode, args


def main():
    if not os.getenv("SLURM_JOB_ID"):
        raise SystemExit("SLURM required")
    root = Path(sys.argv[1])
    manifest = Path("inputs.txt")
    if len(sys.argv) == 2:
        paths = [str(p.relative_to(root)) for p in discover_files(root)]
        print("inputs", len(paths))
        if len(paths) != 7503:
            raise SystemExit("unexpected corpus size")
        random.Random(20261221).shuffle(paths)
        with manifest.open("x") as stream:
            stream.writelines(p + "\n" for p in paths)
        return
    shard = int(os.environ["SLURM_ARRAY_TASK_ID"])
    count = int(os.environ["SLURM_ARRAY_TASK_COUNT"])
    output = Path("solve") / os.environ["SLURM_ARRAY_JOB_ID"]
    output.mkdir(parents=True, exist_ok=True)
    mode, options = profile()
    command = [sys.argv[2], *options]
    with (output / f"{shard}.jsonl").open("x", buffering=1) as stream:
        for rel in manifest.read_text().splitlines()[shard::count]:
            path = root / rel
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            expected = parse_smtlib_status(path)
            result = run_solver(command, path, 120)
            status = result["status"]
            if status == "ok":
                status = result["answer"]
                if expected and status in ("sat", "unsat") and status != expected:
                    status = "wrong"
            row = {
                "path": rel,
                "sha256": digest,
                "expected": expected,
                "status": status,
                "preprocessing": mode,
                "answer": result["answer"],
                "seconds": result["seconds"],
                "code": result["exit_code"],
                "message": result["stderr_head"],
            }
            print(json.dumps(row), file=stream)


if __name__ == "__main__":
    main()
