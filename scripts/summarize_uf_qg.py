"""Reconcile original QG proof attempts and targeted retries by path and digest."""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

from qualify_uf_qg import cases

NO_REFUTATION = "cannot complete prepared proof: prepared abstraction was not refuted"


def read_jobs(folders, expected):
    rows = {}
    for folder in folders:
        for shard in sorted(folder.glob("*.jsonl")):
            for row in map(json.loads, shard.read_text().splitlines()):
                name = row.pop("path")
                if name in rows or row.pop("sha256") != expected[name]:
                    raise ValueError(f"duplicate or changed input: {name}")
                if row["sorts"] != 2 or row["used"] != 1 or row["features"] != ["let"]:
                    raise ValueError(f"unexpected signature: {name}")
                row["job"] = folder.name.removeprefix("qg-")
                if row["stage"] == "verified":
                    if (
                        "kernel_s" not in row
                        or not row["alethe_sha256"]
                        or "reason" in row
                    ):
                        raise ValueError(f"missing kernel receipt: {name}")
                else:
                    message = row["reason"]
                    if (
                        "MemoryError" in message
                        or "memory allocation of" in message
                        or "std::bad_alloc" in message
                    ):
                        row["reason"] = "allocation failure"
                    elif "timed out after 120 seconds" in message:
                        row["reason"] = "child timeout"
                    elif "Boolean proof budget exceeded" in message:
                        row["reason"] = "Boolean proof budget exceeded"
                rows[name] = row
    return rows


def counts(rows):
    summary = Counter()
    for r in rows:
        summary["attempts"] += 1
        if r["stage"] != "export":
            summary["exported"] += 1
        if r["stage"] in ("challenge", "replay", "kernel", "verified"):
            summary["carcara"] += 1
        if r["stage"] == "verified":
            summary["verified"] += 1
        else:
            summary[r["stage"] + ": " + r["reason"]] += 1
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("retries", nargs="+", type=Path)
    parser.add_argument(
        "--resume", action="append", type=Path, default=[],
        help="additional first-pass directory for interrupted tasks",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("docs/evidence/data/uf-source-corpus-v45.jsonl.gz"),
    )
    args = parser.parse_args()
    expected = dict(cases(args.manifest))
    first = read_jobs([args.baseline, *args.resume], expected)
    second = read_jobs(args.retries, expected)
    if len(expected) != 3859 or first.keys() != expected.keys():
        raise ValueError("incomplete first pass")
    failed = {
        k
        for k, r in first.items()
        if r["stage"] == "complete" and r.get("reason") == NO_REFUTATION
    }
    if second.keys() != failed:
        raise ValueError(
            "retry selection must cover exactly the unrefuted abstractions"
        )
    final = first | second
    records = []
    for path, sha in expected.items():
        row = {"path": path, "sha256": sha, "first": first[path]}
        if path in second:
            row["retry"] = second[path]
        records.append(json.dumps(row, sort_keys=True) + "\n")
    raw = "".join(records).encode()
    if b"/home/" in raw or b"/tmp/" in raw:
        raise ValueError("review diagnostics with private paths")
    data = gzip.compress(raw, mtime=0)
    summary = {
        "first": counts(first.values()),
        "retry": counts(second.values()),
        "combined": counts(final.values()),
        "by_family": {
            k: counts(r for name, r in final.items() if name.split("/")[1] == k)
            for k in sorted({p.split("/")[1] for p in expected})
        },
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    args.output.with_suffix(".jsonl.gz").write_bytes(data)
    args.output.with_suffix(".json").write_text(
        json.dumps(summary, sort_keys=True, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
