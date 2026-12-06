"""Rebuild every frozen original challenge and replay a receipt-pinned proof with uM."""

import argparse
import json
from pathlib import Path

from easy_corpus import digest, run_stage, save


def replay(row, index, directories, root, um, axioms, out):
    source = root / row["path"]
    key = f"{index:04d}"
    out = out / key
    out.mkdir(parents=True)
    metadata = {"index": index, "path": row["path"], "sha256": row["sha256"]}
    if digest(source) != row["sha256"] or source.stat().st_size != row["bytes"]:
        raise ValueError(f"mismatched frozen original {index}")
    for directory in directories:
        prior = directory / key
        if not (prior / "result.json").is_file():
            continue
        receipt = json.loads((prior / "result.json").read_text())
        if receipt["result"] != "verified":
            continue
        if (
            receipt["sha256"] != row["sha256"]
            or digest(prior / "proof") != receipt["proof_sha256"]
        ):
            raise ValueError(f"source or proof hash mismatch in {prior}")
        metadata.update(producer=directory.name, proof_sha256=receipt["proof_sha256"])
        challenge = out / "challenge"
        build = run_stage(
            out,
            "challenge",
            [um / "smt/build-lra-challenge", axioms, source, challenge],
            120,
        )
        metadata["challenge"] = build
        if build["rc"] != 0:
            return metadata | {"result": "challenge_failed"}
        metadata["challenge_sha256"] = digest(challenge)
        if metadata["challenge_sha256"] != receipt["challenge_sha256"]:
            raise ValueError(
                f"new original challenge differs from producer receipt {prior}"
            )
        kernel = run_stage(
            out, "kernel", [um / "check-solution", challenge, prior / "proof"], 120
        )
        verified = (
            kernel["rc"] == 0
            and "challenge proven" in (out / "kernel.log").read_text().splitlines()
        )
        return metadata | {
            "kernel": kernel,
            "result": "verified" if verified else "kernel_failed",
        }
    return metadata | {"result": "missing_proof"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "root", "um", "axioms", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("receipts", nargs="+", type=Path)
    parser.add_argument("--shards", type=int, default=1)
    parser.add_argument("--shard", type=int, default=0)
    args = parser.parse_args()
    if not 0 <= args.shard < args.shards:
        parser.error("invalid shard selection")
    rows = json.loads(args.manifest.read_text())
    if not rows or len({r["path"] for r in rows}) != len(rows):
        raise ValueError("empty manifest or duplicate frozen path")
    passed = True
    for i, row in enumerate(rows):
        if i % args.shards == args.shard:
            result = replay(
                row,
                i,
                [d.resolve() for d in args.receipts],
                args.root.resolve(),
                args.um.resolve(),
                args.axioms.resolve(),
                args.out.resolve(),
            )
            save(args.out / f"{i:04d}/result.json", result)
            passed &= result["result"] == "verified"
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
