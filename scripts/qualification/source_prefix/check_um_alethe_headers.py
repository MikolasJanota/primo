"""Measure definition-header consumption on the byte-identical default QF_LRA proofs."""

import argparse
import csv
import hashlib
import subprocess
import tempfile
from pathlib import Path


def rows(path):
    with path.open() as stream:
        return {int(row["index"]): row for row in csv.DictReader(stream)}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in (
        "default_ledger",
        "kernel_ledger",
        "proofs",
        "challenges",
        "prover",
        "output",
    ):
        p.add_argument(arg, type=Path)
    p.add_argument("--shards", default=1, type=int)
    p.add_argument("--shard", default=0, type=int)
    args = p.parse_args()
    if not 0 <= args.shard < args.shards:
        p.error("invalid shard selection")
    failures = 0
    defaults, kernels = rows(args.default_ledger), rows(args.kernel_ledger)
    if {
        i for i, row in defaults.items() if row["verdict"] == "valid"
    } != kernels.keys():
        raise ValueError("default proof and original challenge selections differ")
    with args.output.open("w") as out, tempfile.TemporaryDirectory() as work:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(("index", "definitions", "first_body", "result", "diagnostic"))
        for i, kernel in sorted(kernels.items()):
            if i % args.shards != args.shard:
                continue
            proof = args.proofs / str(i) / "proof.alethe"
            challenge = args.challenges / f"{i:04d}" / "challenge"
            if (
                defaults[i]["source_sha256"] != kernel["sha256"]
                or digest(proof) != defaults[i]["proof_sha256"]
                or digest(challenge) != kernel["challenge_sha256"]
            ):
                raise ValueError(f"input digest mismatch at {i}")
            count = 0
            with proof.open("rb") as stream:
                for line, raw in enumerate(stream, 1):
                    if raw.startswith(b"(define-fun "):
                        count += 1
                    elif raw.strip():
                        break
                else:
                    raise ValueError(f"proof {i} lacks a body")
            command = raw.split(None, 1)[0].decode().lstrip("(")
            try:
                proc = subprocess.run(
                    [
                        args.prover,
                        challenge,
                        proof,
                        Path(work) / "candidate",
                        "--alethe",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=90,
                    check=False,
                )
                diagnostic = proc.stderr.strip().splitlines()[-1] if proc.stderr else ""
                reached = (
                    proc.returncode == 1
                    and diagnostic.startswith(f"{proof}:{line}: ")
                    and diagnostic.endswith("expected la_generic step")
                )
                result = (
                    "body-reached" if reached else f"unexpected-exit-{proc.returncode}"
                )
            except subprocess.TimeoutExpired:
                result, diagnostic = "timeout", ""
            writer.writerow(
                (
                    i,
                    count,
                    command,
                    result,
                    diagnostic.replace(str(proof), "proof.alethe"),
                )
            )
            out.flush()
            failures += result != "body-reached"
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
