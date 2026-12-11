"""Replay published proofs on fresh uM challenges from a hash-pinned batch."""

import argparse
import csv
import json
from pathlib import Path

from easy_corpus import digest, run_stage, save


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "corpus", "public", "um", "axioms", "out"):
        parser.add_argument(name, type=lambda value: Path(value).resolve())
    parser.add_argument("--shard", required=True, type=int)
    parser.add_argument("--shards", required=True, type=int)
    parser.add_argument("--timeout", type=int, default=600, help="seconds per stage")
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("timeout must be positive")
    if not 0 <= args.shard < args.shards:
        parser.error("invalid shard")
    with args.manifest.open() as stream:
        cases = list(enumerate(csv.DictReader(stream)))
    unsat = [(i, row) for i, row in cases if row["expected"] == "unsat"]
    failures = 0
    for i, row in unsat[args.shard :: args.shards]:
        directory = args.out / str(i)
        directory.mkdir(parents=True, exist_ok=False)
        source = args.corpus / row["path"]
        publication = args.public / str(i)
        proof = publication / "proof.alethe"
        receipt = json.loads((publication / "result.json").read_text())
        if (
            receipt["path"] != row["path"]
            or receipt["expected"] != "unsat"
            or digest(source) != row["sha256"]
            or receipt["source_sha256"] != row["sha256"]
        ):
            raise ValueError(f"source mismatch at index {i}")
        result = {"source_sha256": row["sha256"], "status": "no-checked-publication"}
        if receipt["passed"] and receipt.get("check") == "valid":
            if digest(proof) != receipt["proof_sha256"]:
                raise ValueError(f"proof mismatch at index {i}")
            result["proof_sha256"] = receipt["proof_sha256"]
            challenge, solution = directory / "challenge", directory / "solution"
            for name, output, command in (
                (
                    "challenge",
                    challenge,
                    [
                        args.um / "smt/build-lra-challenge",
                        args.axioms,
                        source,
                        challenge,
                    ],
                ),
                (
                    "elaboration",
                    solution,
                    [
                        args.um / "smt/prove-lra",
                        challenge,
                        proof,
                        solution,
                        "--alethe",
                        "--cadical",
                        "/nonexistent",
                    ],
                ),
                ("kernel", None, [args.um / "check-solution", challenge, solution]),
            ):
                stage = run_stage(directory, name, command, args.timeout)
                result[name] = stage
                if stage["status"] != "ok":
                    result["status"] = f"{name}-{stage['status']}"
                    break
                if output:
                    result[name + "_sha256"] = digest(output)
            else:
                verdict = (directory / "kernel.log").read_text().strip()
                result["status"] = (
                    "kernel-proven" if verdict == "challenge proven" else "kernel-error"
                )
        save(directory / "result.json", result)
        failures += result["status"] != "kernel-proven"
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
