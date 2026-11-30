#!/usr/bin/env python3
"""Summarize the complete interleaved uM efficiency-review receipts."""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import tarfile
from pathlib import Path


def summarize(archive: Path, variants=("baseline", "clause", "both"), *, cases=4,
              repetitions=3, allow_proof_differences=False) -> dict:
    if len(variants) < 2 or variants[0] != "baseline" or len(set(variants)) != len(variants):
        raise ValueError("distinct variants must start with baseline")
    if cases < 1 or repetitions < 1:
        raise ValueError("positive case and repetition counts required")
    rows = {}
    with tarfile.open(archive) as stream:
        for member in stream:
            match = re.search(
                r"/case-(\d+)/repeat-(\d+)-([a-z]+)/summary.json$", member.name
            )
            if not match:
                continue
            key = (int(match[1]), int(match[2]), match[3])
            if key in rows:
                raise ValueError("duplicate replay receipt")
            data = json.load(stream.extractfile(member))
            if not data.get("finished") or data.get("status") != "verified":
                raise ValueError("incomplete or unverified replay: " + member.name)
            rows[key] = data
    expected = {(case, repeat, variant) for case in range(cases) for repeat in range(repetitions)
                for variant in variants}
    if set(rows) != expected:
        raise ValueError(f"expected all {len(expected)} completed replay receipts")
    result = {"verified_replays": len(rows), "cases": [], "checker_revisions": {}}
    for case in range(cases):
        medians, identities, steps = {}, set(), set()
        variant_steps = {}
        for variant in variants:
            trials = [rows[case, repeat, variant] for repeat in range(repetitions)]
            variant_steps[variant] = []
            revisions = {row["checker_git"] for row in trials}
            if len(revisions) != 1:
                raise ValueError("mixed checker revisions")
            revision = revisions.pop()
            if result["checker_revisions"].setdefault(variant, revision) != revision:
                raise ValueError("variant revision differs across cases")
            for row in trials:
                identities.add((row["case"]["input_sha256"], row["statement_sha256"],
                                row["case"]["native"]["sha256"], row["cadical_sha256"]))
                proof = re.search(r"Proof: (\d+) exported / (\d+) generated steps",
                                  row["producer_diagnostic"])
                if not proof:
                    raise ValueError("missing proof-step counters")
                steps.add(tuple(map(int, proof.groups())))
                variant_steps[variant].append(list(map(int, proof.groups())))
            stages = [row["stages"]["producer"] for row in trials]
            medians[variant] = {
                "producer_seconds": statistics.median(stage["seconds"] for stage in stages),
                "producer_cpu_seconds": statistics.median(
                    stage["user_seconds"] + stage["system_seconds"] for stage in stages
                ),
                "producer_peak_rss_kib": statistics.median(stage["peak_rss_kib"] for stage in stages),
                "trial_seconds": [stage["seconds"] for stage in stages],
            }
        if len(identities) != 1 or (not allow_proof_differences and len(steps) != 1):
            raise ValueError("input identity or proof work differs within a case")
        baseline = medians["baseline"]["producer_seconds"]
        record = {
            "index": case, "file": rows[case, 0, "baseline"]["case"]["file"],
            "logic": rows[case, 0, "baseline"]["case"]["logic"],
            "medians": medians,
        }
        if allow_proof_differences:
            record["proof_steps_by_variant"] = variant_steps
        else:
            record["proof_steps"] = list(steps.pop())
        for variant in variants[1:]:
            record[variant + "_vs_baseline_percent"] = 100 * (
                medians[variant]["producer_seconds"] / baseline - 1)
        if "both" in medians and "clause" in medians:
            record["both_vs_clause_percent"] = 100 * (
                medians["both"]["producer_seconds"] / medians["clause"]["producer_seconds"] - 1)
        result["cases"].append(record)
    for variant in variants[1:]:
        ratios = [case["medians"][variant]["producer_seconds"] /
                  case["medians"]["baseline"]["producer_seconds"] for case in result["cases"]]
        result[variant + "_geomean_ratio"] = math.exp(sum(map(math.log, ratios)) / len(ratios))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata-tar", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--variants", nargs="+", default=["baseline", "clause", "both"])
    parser.add_argument("--cases", type=int, default=4)
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--allow-proof-differences", action="store_true",
                        help="record each proof count instead of requiring equal work")
    args = parser.parse_args()
    result = summarize(args.metadata_tar, args.variants, cases=args.cases,
                       repetitions=args.repetitions,
                       allow_proof_differences=args.allow_proof_differences)
    args.out.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
