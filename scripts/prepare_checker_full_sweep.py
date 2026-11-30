#!/usr/bin/env python3
"""Partition the frozen UNSAT inventory into saved replays and streamed exports."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import tarfile
from collections import Counter
from pathlib import Path


def schedule(cases: list[dict], shards: int) -> dict:
    if shards < 1:
        raise ValueError("positive shard count required")
    workers: list[list[int]] = [[] for _ in range(shards)]
    loads = [0.0] * shards
    for index in sorted(
        range(len(cases)), key=lambda i: (-cases[i]["estimated_seconds"], i)
    ):
        worker = min(range(shards), key=lambda i: (loads[i], i))
        workers[worker].append(index)
        loads[worker] += cases[index]["estimated_seconds"]
    return {"workers": workers, "estimated_seconds": loads}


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
    return (
        {"cases": cases, "counts": dict(Counter(c["mode"] for c in cases))},
        {"rows": fallback},
        schedule(cases, shards),
    )


def prepare_upstream(inventory: dict, audit: dict, saved: dict, workspace: dict,
                     shards: int) -> tuple[dict, dict, dict, dict]:
    """Reuse pinned pairs; exclude only terminal native failures from the same inventory.

    This is deterministic experiment selection, not a solver algorithm. Historical
    stream comparisons may involve a different certificate from saved-pair replays.
    """
    selection, old_fallback, _ = prepare(inventory, shards)

    def identity(case):
        return case["logic"], case["file"], case["input_sha256"]

    original = {identity(c): c for c in selection["cases"]}
    previous = {}
    for row in audit["cases"]:
        key = identity(row["case"])
        if key in previous or not row["finished"]:
            raise ValueError("audit must contain distinct terminal cases")
        previous[key] = row
    if set(previous) != set(original):
        raise ValueError("audit identities differ from source inventory")
    excluded_statuses = {"native_error", "native_incomplete"}
    replacements = {}
    for source, artifact_set in ((saved, "saved"), (workspace, "workspace-results")):
        for case in source["cases"]:
            key = identity(case)
            if key not in original or key in replacements:
                raise ValueError("replacement must identify one original case")
            if previous[key]["status"] in excluded_statuses:
                raise ValueError("cannot replace an excluded native failure")
            if original[key]["mode"] != "stream" or case["mode"] != "proof":
                raise ValueError("replacement must be a complete proof for an original stream")
            for kind in ("native", "statement"):
                if not case[kind].get("sha256") or case[kind].get("bytes", 0) <= 0:
                    raise ValueError("replacement requires both pinned input identities")
            replacements[key] = {**copy.deepcopy(case), "artifact_set": artifact_set}
    cases, fallback, excluded = [], [], []
    for index, original_case in enumerate(selection["cases"]):
        key = identity(original_case)
        old = previous[key]
        if old["status"] in excluded_statuses:
            excluded.append({"full_sweep_index": index, "case": original_case,
                             "status": old["status"]})
            continue
        case = replacements.get(key, copy.deepcopy(original_case))
        case.update(full_sweep_index=index, previous_full_status=old["status"],
                    estimated_seconds=max(0.1, old.get("seconds") or 0.1))
        case.setdefault("artifact_set", "saved")
        if case["mode"] == "stream":
            row = old_fallback["rows"][original_case["fallback_index"]]
            case["fallback_index"] = len(fallback)
            fallback.append(row)
        cases.append(case)
    selected = {"cases": cases, "counts": dict(Counter(c["mode"] for c in cases)),
                "artifact_sets": dict(Counter(c["artifact_set"] for c in cases
                                              if c["mode"] == "proof")),
                "original_cases": len(original), "excluded_native_cases": len(excluded)}
    return selected, {"rows": fallback}, schedule(cases, shards), {"cases": excluded}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--shards", type=int, default=64)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--previous-audit-tar", type=Path)
    parser.add_argument("--saved-pairs", type=Path)
    parser.add_argument("--workspace-pairs", type=Path)
    args = parser.parse_args()
    inventory = json.loads(args.inventory.read_text())
    retry_inputs = (args.previous_audit_tar, args.saved_pairs, args.workspace_pairs)
    excluded = None
    if any(retry_inputs):
        if not all(retry_inputs):
            parser.error("upstream retry requires audit, saved pairs and workspace pairs")
        with tarfile.open(args.previous_audit_tar) as stream:
            audit = json.load(stream.extractfile("final-audit.json"))
        selection, fallback, plan, excluded = prepare_upstream(
            inventory, audit, json.loads(args.saved_pairs.read_text()),
            json.loads(args.workspace_pairs.read_text()), args.shards,
        )
        selection["retry_source_sha256"] = {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in retry_inputs
        }
    else:
        selection, fallback, plan = prepare(inventory, args.shards)
    selection["source_inventory_sha256"] = hashlib.sha256(
        args.inventory.read_bytes()
    ).hexdigest()
    args.out.mkdir(parents=True, exist_ok=False)
    if excluded is not None:
        (args.out / "excluded.json").write_text(json.dumps(excluded, indent=2) + "\n")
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
