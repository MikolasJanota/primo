"""Select previously certified QF_LRA originals for native Auto qualification."""

import csv
import gzip
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "docs/evidence/data"
REMAINING = ROOT / "benchmarks/checker-regressions/qf-lra-remaining"


def rows(path):
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt") as stream:
        yield from csv.DictReader(stream)


def main():
    proofs = {}
    kernels = set()
    for ledger, verdict, digest in (
        (DATA / "qflra-native-alethe-80f907b0-corpus.csv.gz", "check", "source_sha256"),
        (REMAINING / "results.csv", "carcara", "sha256"),
        (REMAINING / "native-export-recursion-recheck.csv", "carcara", "source_sha256"),
    ):
        for row in rows(ledger):
            if row[verdict] != "valid":
                continue
            path = row["path"]
            if path in proofs and proofs[path] != row[digest]:
                raise ValueError(f"conflicting source hashes for {path}")
            proofs[path] = row[digest]
            if row.get("um") == "kernel-proven":
                kernels.add(path)
    for ledger, key, verdict in (
        (
            DATA / "qflra-native-alethe-8770aeb8-paired.csv.gz",
            "native_kernel",
            "kernel-proven",
        ),
        (DATA / "qflra-um-reader-v35-replay.csv", "replay", "kernel-accepted"),
        (REMAINING / "um-v35-depth-replay.csv", "outcome", "kernel-proven"),
    ):
        for row in rows(ledger):
            if row[key] == verdict:
                path = row["path"]
                if "source_sha256" in row and proofs[path] != row["source_sha256"]:
                    raise ValueError(f"kernel receipt has different source for {path}")
                kernels.add(path)
    if len(proofs) != 577 or len(kernels) != 544 or kernels - proofs.keys():
        raise ValueError(
            "historical ledger union differs from the approved qualification cohort"
        )
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("index", "path", "sha256", "expected", "require_kernel"))
    for index, (path, digest) in enumerate(sorted(proofs.items())):
        writer.writerow((index, path, digest, "unsat", int(path in kernels)))


if __name__ == "__main__":
    main()
