"""Reproduce the full QF_LRA Auto evaluation in a fresh SLURM results directory.

Run manifest, ordinary (array 0-599), select, then proof (0-749) and models
(0-299). Export CORPUS, PRIMO, CARCARA, CADICAL, UM, AXIOMS, DOLMEN and Z3.
Use a separate directory for each attempt and pin the same binaries throughout.
"""

import argparse
import csv
import json
import os
import subprocess
import sys
from pathlib import Path

from check_corpus_case import replay
from check_default_export import measured_export
from easy_corpus import digest
from native_auto_manifest import DATA, REMAINING, rows

SCRIPTS = Path(__file__).resolve().parents[2]


def manifest():
    with Path("manifest.csv").open("x") as stream:
        writer = csv.writer(stream)
        writer.writerow(["path", "sha256", "expected"])
        for source in (
            DATA / "qflra-native-alethe-80f907b0-corpus.csv.gz",
            REMAINING / "results.csv",
        ):
            for row in rows(source):
                writer.writerow(
                    [
                        row["path"],
                        row.get("source_sha256") or row["sha256"],
                        row["expected"],
                    ]
                )


def checked_path(row):
    path = Path(os.environ["CORPUS"]) / row["path"]
    if digest(path) != row["sha256"]:
        raise ValueError(f"source digest mismatch: {path}")
    return path


def ordinary(index, count):
    for i, row in enumerate(rows(Path("manifest.csv"))):
        if i % count != index:
            continue
        path = checked_path(row)
        directory = Path("ordinary") / str(i)
        directory.mkdir(parents=True)
        cmd = [os.environ["PRIMO"], "--quiet", "--preprocessing-mode=auto", path]
        try:
            proc, metrics = measured_export(cmd, directory, 120)
            answer = proc.stdout.strip()
            if proc.returncode or answer not in {"sat", "unsat", "unknown"}:
                answer = "error"
            result = {
                "answer": answer,
                "rc": proc.returncode,
                "seconds": metrics["export_seconds"],
                "peak_kib": metrics["export_peak_kib"],
                "stderr": proc.stderr[:500],
            }
        except subprocess.TimeoutExpired:
            result = {"answer": "timeout", "seconds": 120}
        (directory / "result.json").write_text(json.dumps(row | result))


def select():
    with Path("unsat.csv").open("x") as proofs, Path("sat.txt").open("x") as models:
        writer = csv.writer(proofs)
        writer.writerow(["path", "sha256", "expected"])
        for i, row in enumerate(rows(Path("manifest.csv"))):
            result = json.loads((Path("ordinary") / str(i) / "result.json").read_text())
            if any(row[key] != result[key] for key in row):
                raise ValueError(f"ordinary input mismatch at {i}")
            answer = result["answer"]
            if answer not in {"sat", "unsat"}:
                continue
            if row["expected"] and answer != row["expected"]:
                raise ValueError(f"reference disagreement at {i}")
            if answer == "sat":
                print(row["path"], file=models)
            else:
                writer.writerow([row["path"], row["sha256"], answer])


def proof(index, count):
    cases = list(rows(Path("unsat.csv")))
    if len(cases) > count:
        raise ValueError("use at least one array task per UNSAT case")
    if index >= len(cases):
        return
    row = cases[index]
    path = checked_path(row)
    command = [
        sys.executable,
        Path(__file__).with_name("check_default_export.py"),
        "proof",
        "--corpus",
        os.environ["CORPUS"],
        "--manifest",
        "unsat.csv",
        "--measure-export",
        "--shards",
        str(count),
        "--shard",
        str(index),
    ]
    # A failed export is a measured outcome. A missing receipt is a harness error.
    subprocess.run(command, check=False)
    directory = Path("proof").resolve() / str(index)
    result = json.loads((directory / "result.json").read_text())
    if result["source_sha256"] != row["sha256"]:
        raise ValueError(f"published input mismatch at {index}")
    if result["passed"]:
        publication = {
            "answer": result["stdout"],
            "carcara": result["check"],
            "proof_sha256": result["proof_sha256"],
        }
        limit = 1800 if row["path"].startswith("tta_startup/") else 600
        receipt = replay(
            directory, path, directory / "proof.alethe", publication, limit
        )
        (directory / "replay.json").write_text(json.dumps(receipt))


def models(index, count):
    inputs = {r["path"]: r for r in rows(Path("manifest.csv"))}
    for path in Path("sat.txt").read_text().splitlines()[index::count]:
        checked_path(inputs[path])
    subprocess.run(
        [
            sys.executable,
            SCRIPTS / "validate_model.py",
            "--solver",
            os.environ["PRIMO"],
            "--solver-arg=--quiet",
            "--solver-arg=--preprocessing-mode=auto",
            "--expect-sat",
            "--require-dolmen-pass",
            "--timeout",
            "300",
            "--dolmen-timeout",
            "120",
            "--dolmen",
            os.environ["DOLMEN"],
            "--dolmen-arg=--strict=false",
            "--z3",
            os.environ["Z3"],
            "--manifest",
            "sat.txt",
            "--root",
            os.environ["CORPUS"],
            "--shards",
            str(count),
            "--shard-index",
            str(index),
            "--out",
            f"models/{index}",
        ],
        check=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "stage", choices=("manifest", "ordinary", "select", "proof", "models")
    )
    stage = parser.parse_args().stage
    if stage == "manifest":
        manifest()
    elif stage == "select":
        select()
    else:
        task = int(os.environ["SLURM_ARRAY_TASK_ID"])
        size = int(os.environ["SLURM_ARRAY_TASK_COUNT"])
        {"ordinary": ordinary, "proof": proof, "models": models}[stage](task, size)
