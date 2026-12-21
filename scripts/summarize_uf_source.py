"""Join the v45 SLURM receipts to the archived QF_UF manifest and publish coverage."""

import argparse
import csv
import gzip
import hashlib
import json
import math
import statistics
from collections import Counter
from pathlib import Path


def indexed(rows):
    result = {}
    for row in rows:
        name = row.pop("path")
        if name in result:
            raise ValueError(f"duplicate: {name}")
        result[name] = row
    return result


def records(directory):
    for file in directory.glob("*.jsonl"):
        yield from map(json.loads, file.read_text().splitlines())


def models(directory):
    for file in directory.glob("*/summary.csv"):
        with file.open() as stream:
            for row in csv.DictReader(stream):
                row["path"] = row.pop("file").split("/QF_UF/")[-1]
                if (
                    row["answer"],
                    row["outcome"],
                    row["validator"],
                    row["solver_exit"],
                    row["dolmen_exit"],
                ) != ("sat", "pass", "dolmen", "0", "0"):
                    raise ValueError(row)
                yield row


def timing(rows):
    times = sorted(
        float(r["seconds"]) for r in rows if r["status"] in ("sat", "unsat", "ok")
    )
    n = len(times)
    misses = len(rows) - n
    return {
        "solved": n,
        "unsolved": misses,
        "median_s": statistics.median(times),
        "p95_s": times[math.ceil(n * 0.95) - 1],
        "max_s": times[-1],
        "par2_mean_s": round((sum(times) + 240 * misses) / len(rows), 6),
    }


def summarize(rows):
    counts = Counter()
    failures = Counter()
    for row in rows:
        counts["inputs"] += 1
        counts[row["status"]] += 1
        for tag in row["tags"]:
            counts[tag] += 1
            counts["expected_" + row["expected"] + "_" + tag] += 1
        if {"boolean_argument", "predicate"}.issubset(row["tags"]):
            counts["expected_" + row["expected"] + "_both"] += 1
        if "model" in row:
            counts["dolmen"] += 1
        if "proof" not in row:
            continue
        proof = row["proof"]
        stage = proof["stage"]
        if stage not in ("source", "export"):
            counts["exported"] += 1
        if stage in ("challenge", "replay", "kernel", "verified"):
            counts["carcara"] += 1
        if stage == "verified":
            counts["verified"] += 1
        else:
            reason = proof["reason"]
            failures[f"{stage}: {reason}"] += 1
        if proof["sorts"] > 1 and proof["used"] == 1 and "let" in proof["features"]:
            counts["multiple_sorts_one_in_signatures_and_let"] += 1
    return {"counts": counts, "first_failure": failures}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--baseline",
        type=Path,
        default=Path("benchmarks/uniform120-20261109/report/timing.csv.gz"),
    )
    args = parser.parse_args()
    root = args.snapshot
    with gzip.open(args.baseline, "rt") as stream:
        old = indexed(
            dict(path=r["file"], **r)
            for r in csv.DictReader(stream)
            if r["logic"] == "QF_UF" and r["profile"] == "primo"
        )
    paths = (root / "inputs.txt").read_text().splitlines()
    solve = indexed(records(root / "solve/569036"))
    signatures = indexed(records(root / "signatures/569531"))
    proof = indexed(records(root / "proof/569168"))
    model = indexed(models(root / "models/569169"))
    if signatures.keys() != old.keys():
        raise ValueError("incomplete signature scan")
    if (
        len(paths) != 7503
        or len(old) != len(paths)
        or set(paths) != old.keys()
        or solve.keys() != old.keys()
    ):
        raise ValueError("incomplete or inconsistent corpus")
    rows = []
    for path in paths:
        row = solve[path]
        reference = old[path]
        if (
            row["sha256"] != reference["sha256"]
            or row["expected"] != reference["expected"]
        ):
            raise ValueError(path)
        signature = signatures.pop(path)
        if signature["sha256"] != row["sha256"]:
            raise ValueError(path)
        row["tags"] = signature["tags"]
        status = row["status"]
        if status != "timeout" and (status != row["expected"] or row["code"] != 0):
            raise ValueError(row)
        if status == "unsat":
            receipt = proof.pop(path)
            if "reason" in receipt:
                receipt["reason"] = receipt["reason"].split("\nCommand ")[0]
                if receipt["reason"].endswith("MemoryError"):
                    receipt["reason"] = "MemoryError"
            if receipt["stage"] == "verified" and not (
                "kernel_s" in receipt
                and "alethe_sha256" in receipt
                and "reason" not in receipt
            ):
                raise ValueError(receipt)
            row["proof"] = receipt
        elif status == "sat":
            row["model"] = model.pop(path)
        rows.append(dict(path=path, **row))
    if model or proof or signatures:
        raise ValueError("unexpected extra receipts")
    probe = json.loads((root / "probe-569449.json").read_text())
    for sample in probe["rows"]:
        if sample["original_sha256"] != old[sample["path"]]["sha256"]:
            raise ValueError(sample)
    hashes = {}
    for line in (root / "slurm-569035.out").read_text().splitlines():
        if len(line.split()[0]) == 64:
            digest, name = line.split()
            hashes[Path(name).name] = digest
    if (
        hashlib.sha256((root / "inputs.txt").read_bytes()).hexdigest()
        != hashes["inputs.txt"]
    ):
        raise ValueError("manifest digest")
    families = sorted({r["family"] for r in old.values()})
    raw = "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows).encode()
    if b"/home/" in raw or b"/tmp/" in raw:
        raise ValueError("unredacted path")
    compressed = gzip.compress(raw, mtime=0)
    summary = dict(
        **summarize(rows),
        solver=timing(rows),
        uniform120_historical=timing(list(old.values())),
        families={
            f: summarize([r for r in rows if old[r["path"]]["family"] == f])
            for f in families
        },
        sha256=dict(
            hashes, **probe["tools"], rows_gz=hashlib.sha256(compressed).hexdigest()
        ),
        diagnostic_only=probe["rows"],
    )
    args.output.with_suffix(".jsonl.gz").write_bytes(compressed)
    args.output.with_suffix(".json").write_text(
        json.dumps(summary, sort_keys=True, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
