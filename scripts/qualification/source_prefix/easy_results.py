#!/usr/bin/env python3
"""Join the frozen QF_LRA cohort, solver screens, proof checks and Dolmen verdicts."""

import argparse
import csv
import json
from pathlib import Path


def load(path):
    return json.loads(path.read_text())


def proof_result(out, index, proof):
    status = proof["result"]
    if status != "prove_exit":
        return status
    log = (out / "proof" / f"case-{index:04d}" / "prove.log").read_text(
        errors="replace"
    )
    if "original source does not establish a contradiction" in log:
        return "unproved_early_contradiction"
    if "defined folding operator" in log:
        return "folding_operator_error"
    return status


def collect(out):
    rows = []
    models = {}
    for summary in sorted((out / "models").glob("shard-*/summary.csv")):
        with summary.open(newline="") as stream:
            for entry in csv.DictReader(stream):
                path = entry["file"].split("/QF_LRA/")[-1]
                if path in models:
                    raise ValueError(f"duplicate model result: {path}")
                models[path] = entry
    for status, folder in (("unsat", out), ("sat", out / "sat")):
        for index, src in enumerate(load(folder / "cohort.json")):
            screen = load(folder / "screen" / f"{src['screen_index']:04d}.json")
            stats = load(folder / "stats" / f"{index:04d}.json")
            for receipt in (screen, stats):
                if receipt["sha256"] != src["sha256"] or receipt["path"] != src["path"]:
                    raise ValueError(f"input mismatch: {src['path']}")
            if screen["result"] != "eligible":
                raise ValueError(f"ineligible input: {src['path']}")
            row = {
                "path": src["path"],
                "family": src["path"].split("/")[0],
                "expected": status,
                "bytes": src["bytes"],
                "sha256": src["sha256"],
                "z3_s": screen["z3"]["seconds"],
                "primo_s": screen["primo"]["seconds"],
                "stats_result": stats["result"],
                "eliminated_variables": stats.get("counters", {}).get("variables"),
                "folded_atoms": stats.get("counters", {}).get("atoms-folded"),
            }
            if status == "sat":
                model = models.pop(src["path"])
                row["result"] = model["validator"] + "_" + model["outcome"]
                row["model_check_s"] = model["validation_seconds"]
            else:
                proof = load(out / "proof" / f"{index:04d}.json")
                if proof["sha256"] != src["sha256"]:
                    raise ValueError(f"proof input mismatch: {src['path']}")
                row["result"] = proof_result(out, index, proof)
                row["first_unproved_input"] = proof.get("first_unproved_input")
                for stage in ("export", "challenge", "prove", "kernel"):
                    row[stage + "_s"] = proof.get(stage, {}).get("seconds")
                for key in ("proof_bytes", "proof_sha256"):
                    row[key] = proof.get(key)
            rows.append(row)
    if models or len({r["sha256"] for r in rows}) != len(rows):
        raise ValueError("unmatched or duplicate cohort rows")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    rows = collect(args.out)
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with args.csv.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
