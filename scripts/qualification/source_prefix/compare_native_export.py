"""Join measured exports by original hash and replay changed, previously proven proofs."""

import argparse
import csv
import gzip
import json
from pathlib import Path

from check_corpus_case import replay
from easy_corpus import digest

DATA = Path(__file__).resolve().parents[3] / "docs/evidence/data"


def reference():
    with gzip.open(DATA / "qflra-native-source-corpus.csv.gz", "rt") as stream:
        originals = list(csv.DictReader(stream))
    with (DATA / "qflra-um-alethe-core-publications.csv").open() as stream:
        kernels = {row["source_sha256"]: row for row in csv.DictReader(stream)}
    return originals, kernels


def measurement(root, index, expected):
    row = json.loads((root / str(index) / "result.json").read_text())
    if any(row[key] != expected[key] for key in ("path", "source_sha256", "expected")):
        raise ValueError(f"mismatched measured input at {index}")
    return row


def check_kernel(args, originals, kernels):
    for i in range(args.shard, len(originals), args.shards):
        original = originals[i]
        prior = kernels.get(original["source_sha256"], {})
        if prior.get("final_kernel") not in {
            "identical-kernel-proven",
            "kernel-proven",
        }:
            continue
        if prior["final_sha256"] != original["proof_sha256"]:
            raise ValueError(f"kernel reference differs from the pinned proof at {i}")
        tested = measurement(args.candidate, i, original)
        out = args.kernel / str(i)
        out.mkdir(parents=True)
        if tested.get("check") != "valid" or not tested["passed"]:
            result = {"status": "no-checked-proof"}
        elif tested["proof_sha256"] == prior["final_sha256"]:
            result = {"status": "identical-kernel-proven"}
        else:
            source = args.corpus / original["path"]
            if digest(source) != original["source_sha256"]:
                raise ValueError(f"source hash mismatch at {i}")
            result = replay(
                out,
                source,
                args.candidate / str(i) / "proof.alethe",
                {
                    "answer": "unsat",
                    "carcara": "valid",
                    "proof_sha256": tested["proof_sha256"],
                },
                1800 if original["path"].startswith("tta_startup/") else 600,
            )
        (out / "result.json").write_text(json.dumps(result) + "\n")


def join(args, originals, kernels):
    fields = (
        "passed",
        "rc",
        "stdout",
        "check",
        "proof_sha256",
        "proof_bytes",
        "export_seconds",
        "export_peak_kib",
        "error",
        "stderr",
    )
    rows = []
    for i, original in enumerate(originals):
        prior = kernels.get(original["source_sha256"], {})
        result = {
            "index": i,
            "path": original["path"],
            "source_sha256": original["source_sha256"],
            "expected": original["expected"],
            "reference_passed": original["passed"],
            "reference_proof_sha256": original["proof_sha256"],
            "reference_kernel": prior.get("final_kernel", ""),
        }
        for name, root in (("python", args.baseline), ("native", args.candidate)):
            measured = measurement(root, i, original)
            for field in fields:
                result[f"{name}_{field}"] = measured.get(field, "")
        receipt = args.kernel / str(i) / "result.json"
        result["native_kernel"] = (
            json.loads(receipt.read_text())["status"] if receipt.exists() else ""
        )
        rows.append(result)
    with args.out.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    lost = sum(r["reference_passed"] == "True" and not r["native_passed"] for r in rows)
    pending = sum(
        r["reference_kernel"] in {"kernel-proven", "identical-kernel-proven"}
        and r["native_kernel"] not in {"kernel-proven", "identical-kernel-proven"}
        for r in rows
    )
    print(
        json.dumps(
            {
                "inputs": len(rows),
                "lost_successes": lost,
                "unmatched_kernel_successes": pending,
            }
        )
    )
    return int(bool(lost or pending))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    stages = parser.add_subparsers(dest="stage", required=True)
    kernel = stages.add_parser("kernel")
    kernel.add_argument("--corpus", type=Path, required=True)
    kernel.add_argument("--shard", type=int, default=0)
    kernel.add_argument("--shards", type=int, default=1)
    report = stages.add_parser("join")
    report.add_argument("--baseline", type=Path, required=True)
    report.add_argument("--out", type=Path, required=True)
    for stage in (kernel, report):
        stage.add_argument("--candidate", type=Path, required=True)
        stage.add_argument("--kernel", type=Path, required=True)
    args = parser.parse_args()
    originals, kernels = reference()
    if args.stage == "kernel":
        if not 0 <= args.shard < args.shards:
            parser.error("invalid shard")
        check_kernel(args, originals, kernels)
        return 0
    return join(args, originals, kernels)


if __name__ == "__main__":
    raise SystemExit(main())
