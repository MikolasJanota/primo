#!/usr/bin/env python3
"""Partition the frozen UNSAT inventory into saved replays and streamed exports."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


def prepare(inventory: dict, shards: int) -> tuple[dict, dict, dict]:
    if shards < 1:
        raise ValueError("positive shard count required")
    cases, fallback = [], []
    identities = set()
    for row in inventory["rows"]:
        identity = row["logic"], row["file"], row["input_sha256"]
        if identity in identities or row["logic"] not in ("QF_LRA", "QF_LIA"):
            raise ValueError("duplicate identity or unsupported logic")
        identities.add(identity)
        case = {
            "name": f"inventory-{len(cases)}",
            **{k: row[k] for k in ("logic", "file", "input_sha256")},
            "previous_status": row["status"],
        }
        complete = all(
            row.get(f"{kind}_sha256") and row.get(f"{kind}_bytes", 0) > 0
            for kind in ("native", "statement")
        )
        if complete:
            case["mode"] = "proof"
            prefix = (
                f"full-arithmetic-certificates-365550/{row['logic']}/"
                f"shard-{row['shard']}/run/{row['index']:03d}"
            )
            for kind, filename in (
                ("native", "native.sexp"),
                ("statement", "exported-cnf.smt2"),
            ):
                case[kind] = {
                    "path": f"{prefix}/{filename}",
                    "bytes": row[f"{kind}_bytes"],
                    "sha256": row[f"{kind}_sha256"],
                }
        else:
            case.update(mode="stream", fallback_index=len(fallback))
            # The streaming CLI filters verified rows. An explicitly selected
            # missing-input replay must survive that historical-status filter.
            fallback.append({**row, "status": "needs_reexport"})
        case["estimated_seconds"] = max(
            0.1,
            row.get("stages", {}).get("proof", {}).get("seconds", 0),
            row.get("historical_seconds", 0),
        )
        cases.append(case)
    workers: list[list[int]] = [[] for _ in range(shards)]
    loads = [0.0] * shards
    for index in sorted(
        range(len(cases)), key=lambda i: (-cases[i]["estimated_seconds"], i)
    ):
        worker = min(range(shards), key=lambda i: (loads[i], i))
        workers[worker].append(index)
        loads[worker] += cases[index]["estimated_seconds"]
    return (
        {"cases": cases, "counts": dict(Counter(c["mode"] for c in cases))},
        {"rows": fallback},
        {"workers": workers, "estimated_seconds": loads},
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--shards", type=int, default=64)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    selection, fallback, plan = prepare(
        json.loads(args.inventory.read_text()), args.shards
    )
    selection["source_inventory_sha256"] = hashlib.sha256(
        args.inventory.read_bytes()
    ).hexdigest()
    args.out.mkdir(parents=True, exist_ok=False)
    for name, data in (
        ("selection.json", selection),
        ("fallback.json", fallback),
        ("plan.json", plan),
        ("empty-replay.json", {"rows": []}),
    ):
        (args.out / name).write_text(json.dumps(data, indent=2) + "\n")
    print(json.dumps({"cases": len(selection["cases"]), **selection["counts"]}))


if __name__ == "__main__":
    main()
