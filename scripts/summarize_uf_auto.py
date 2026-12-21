"""Join Auto solve, proof and Dolmen receipts with the v45 and v47 Off runs."""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

from summarize_uf_source import indexed, models, records, summarize, timing

DATA = Path("docs/evidence/data")
CHECKED = {"challenge", "replay", "kernel", "verified"}


def normalize(receipt):
    if receipt["preprocessing"] != "auto":
        raise ValueError("unexpected proof profile")
    if receipt["stage"] == "verified":
        if (
            "kernel_s" not in receipt
            or not receipt["alethe_sha256"]
            or "reason" in receipt
        ):
            raise ValueError("missing kernel receipt")
        return
    reason = receipt["reason"]
    if any(
        s in reason for s in ("MemoryError", "memory allocation of", "std::bad_alloc")
    ):
        reason = "allocation failure"
    elif "timed out after 120 seconds" in reason:
        if "residual.smt2" in reason:
            reason = "residual Primo timeout"
        elif "complete.alethe" in reason and "carcara" in reason:
            reason = "internal Carcara timeout"
        else:
            reason = "child timeout"
    elif "EUF source reader rejected let bindings" in reason:
        reason = "EUF source reader rejected let bindings"
    elif "Boolean proof budget exceeded" in reason:
        reason = "Boolean proof budget exceeded"
    receipt["reason"] = reason.split("\nCommand ")[0]


def paired(rows):
    def outcome(stage):
        if stage == "verified":
            return "kernel"
        return "Carcara only" if stage in CHECKED else "no checked proof"

    pairs = Counter()
    recoveries = Counter()
    transitions = Counter()
    gained = lost = 0
    for row in rows:
        before = row["off_stage"]
        after = row.get("proof", {}).get("stage", row["status"])
        pairs[f"{outcome(before)} -> {outcome(after)}"] += 1
        transitions[f"{before} -> {after}"] += 1
        gained += after == "verified" and before != "verified"
        lost += before == "verified" and after != "verified"
        if row["off_replay_timeout"]:
            recoveries[after] += 1
    return {
        "kernel_gained": gained,
        "kernel_lost": lost,
        "pairs": pairs,
        "transitions": transitions,
        "off_replay_timeouts": recoveries,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("output", type=Path)
    for job in ("index", "solve", "proof", "models"):
        parser.add_argument("--" + job, required=True)
    args = parser.parse_args()
    root = args.snapshot
    with gzip.open(DATA / "uf-source-corpus-v45.jsonl.gz", "rt") as stream:
        off = indexed(map(json.loads, stream))
    with gzip.open(DATA / "uf-qg-v47.jsonl.gz", "rt") as stream:
        qg = indexed(map(json.loads, stream))
    manifest = root / "inputs.txt"
    hashes = {}
    for line in (root / f"slurm-{args.index}.out").read_text().splitlines():
        if len(line.split()[0]) == 64:
            digest, name = line.split()
            hashes[Path(name).name] = digest
    if hashlib.sha256(manifest.read_bytes()).hexdigest() != hashes["inputs.txt"]:
        raise ValueError("manifest digest mismatch")
    paths = manifest.read_text().splitlines()
    solve = indexed(records(root / "solve" / args.solve))
    proof = indexed(records(root / "proof" / args.proof))
    model = indexed(models(root / "models" / args.models))
    if paths != list(off) or len(paths) != 7503 or solve.keys() != off.keys():
        raise ValueError("incomplete or changed corpus")
    rows = []
    for path in paths:
        old, row = off[path], solve[path]
        if row["preprocessing"] != "auto" or any(
            row[k] != old[k] for k in ("sha256", "expected")
        ):
            raise ValueError(path)
        row["tags"] = old["tags"]
        if row["status"] != "timeout":
            if (
                row["status"] != row["expected"]
                or row["code"] != 0
                or row["answer"] != row["status"]
            ):
                raise ValueError(row)
            if row["status"] == "sat":
                row["model"] = model.pop(path)
            else:
                row["proof"] = proof.pop(path)
                normalize(row["proof"])
        if row["expected"] == "unsat":
            previous = old.get("proof", {})
            if path.startswith("QG-classification/"):
                baseline = qg.pop(path)
                if baseline["sha256"] != row["sha256"]:
                    raise ValueError(path)
                previous = baseline.get("retry", baseline["first"])
            row["off_stage"] = previous.get("stage", old["status"])
            row["off_replay_timeout"] = (
                row["off_stage"] == "replay" and previous.get("reason") == "timeout"
            )
        rows.append({"path": path, **row})
    if proof or model or qg:
        raise ValueError("unexpected extra receipts")
    raw = "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows).encode()
    if b"/home/" in raw or b"/tmp/" in raw:
        raise ValueError("unredacted path")
    compressed = gzip.compress(raw, mtime=0)
    families = sorted({p.split("/")[0] for p in paths})
    unsat = [r for r in rows if r["expected"] == "unsat"]
    summary = dict(
        **summarize(rows),
        solver=timing(rows),
        off_v45_solver=timing(list(off.values())),
        baseline="v47 QG and v45 other families, by path and digest",
        **paired(unsat),
        solver_pairs=Counter(
            f"{off[r['path']]['status']} -> {r['status']}" for r in rows
        ),
        stage_seconds={
            stage: round(sum(r.get("proof", {}).get(stage + "_s", 0) for r in rows), 3)
            for stage in (
                "export",
                "complete",
                "carcara",
                "challenge",
                "replay",
                "kernel",
            )
        },
        families={
            f: summarize([r for r in rows if r["path"].split("/")[0] == f])
            for f in families
        },
        qg=paired([r for r in unsat if r["path"].startswith("QG-classification/")]),
        sha256=dict(hashes, rows_gz=hashlib.sha256(compressed).hexdigest()),
    )
    args.output.with_suffix(".jsonl.gz").write_bytes(compressed)
    args.output.with_suffix(".json").write_text(
        json.dumps(summary, sort_keys=True, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
