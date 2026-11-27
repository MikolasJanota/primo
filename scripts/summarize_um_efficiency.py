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


def summarize(archive: Path) -> dict:
    rows = {}
    with tarfile.open(archive) as stream:
        for member in stream:
            match = re.search(
                r"/case-(\d+)/repeat-(\d+)-(baseline|clause|both)/summary.json$", member.name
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
    expected = {(case, repeat, variant) for case in range(4) for repeat in range(3)
                for variant in ("baseline", "clause", "both")}
    if set(rows) != expected:
        raise ValueError("expected all 36 completed replay receipts")
    result = {"verified_replays": len(rows), "cases": [], "checker_revisions": {}}
    for case in range(4):
        variants, identities, steps = {}, set(), set()
        for variant in ("baseline", "clause", "both"):
            trials = [rows[case, repeat, variant] for repeat in range(3)]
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
            stages = [row["stages"]["producer"] for row in trials]
            variants[variant] = {
                "producer_seconds": statistics.median(stage["seconds"] for stage in stages),
                "producer_cpu_seconds": statistics.median(
                    stage["user_seconds"] + stage["system_seconds"] for stage in stages
                ),
                "producer_peak_rss_kib": statistics.median(stage["peak_rss_kib"] for stage in stages),
                "trial_seconds": [stage["seconds"] for stage in stages],
            }
        if len(identities) != 1 or len(steps) != 1:
            raise ValueError("input identity or proof work differs within a case")
        baseline = variants["baseline"]["producer_seconds"]
        clause = variants["clause"]["producer_seconds"]
        both = variants["both"]["producer_seconds"]
        result["cases"].append({
            "index": case, "file": rows[case, 0, "baseline"]["case"]["file"],
            "logic": rows[case, 0, "baseline"]["case"]["logic"],
            "proof_steps": list(steps.pop()), "medians": variants,
            "clause_vs_baseline_percent": 100 * (clause / baseline - 1),
            "both_vs_baseline_percent": 100 * (both / baseline - 1),
            "both_vs_clause_percent": 100 * (both / clause - 1),
        })
    for variant in ("clause", "both"):
        ratios = [case["medians"][variant]["producer_seconds"] /
                  case["medians"]["baseline"]["producer_seconds"] for case in result["cases"]]
        result[variant + "_geomean_ratio"] = math.exp(sum(map(math.log, ratios)) / len(ratios))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata-tar", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(json.dumps(summarize(args.metadata_tar), indent=2) + "\n")


if __name__ == "__main__":
    main()
