#!/usr/bin/env python3
"""Summarize preserved census journals without running any solver."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path


def solved(row):
    return (
        row["status"] == "ok"
        and row["exit"] == 0
        and not row["timeout"]
        and row["answers"] in (["sat"], ["unsat"])
    )


def aggregate(rows, timeout):
    successful = [r for r in rows if solved(r)]
    penalties = [r["wall_seconds"] if solved(r) else 2 * timeout for r in rows]
    return {
        "observed_rows": len(rows),
        "statuses": dict(sorted(Counter(r["status"] for r in rows).items())),
        "solved": len(successful),
        "sat": sum(r["answers"] == ["sat"] for r in successful),
        "unsat": sum(r["answers"] == ["unsat"] for r in successful),
        "par2_sum_seconds": sum(penalties),
        "par2_mean_seconds": statistics.mean(penalties) if penalties else None,
        "solved_median_seconds": (
            statistics.median(r["wall_seconds"] for r in successful)
            if successful
            else None
        ),
    }


def summarize(campaign, manifest_path, shards, allow_incomplete=False):
    raw_manifest = manifest_path.read_bytes()
    if manifest_path.suffix == ".gz":
        raw_manifest = gzip.decompress(raw_manifest)
    manifest_sha = hashlib.sha256(raw_manifest).hexdigest()
    entries = {e["file"]: e for e in json.loads(raw_manifest)["entries"]}
    rows = {}
    profiles = None
    timeout = None
    finished = []
    journals = {}
    metadata_hashes = {}
    discarded_fragments = {}
    for directory in sorted(campaign.glob("shard-*")):
        raw_metadata = (directory / "metadata.json").read_bytes()
        metadata = json.loads(raw_metadata)
        metadata_hashes[directory.name] = hashlib.sha256(raw_metadata).hexdigest()
        assert metadata["manifest_sha256"] == manifest_sha
        assert metadata["shards"] == shards
        if profiles is None:
            profiles = metadata["profiles"]
            timeout = metadata["timeout_seconds"]
        assert profiles == metadata["profiles"]
        assert timeout == metadata["timeout_seconds"]
        shard = metadata["shard"]
        assert 0 <= shard < shards and directory.name == f"shard-{shard}"
        expected = set(list(entries)[shard::shards])
        path = directory / "rows.jsonl"
        raw = path.read_bytes()
        # A live snapshot may end inside the final journal record.
        lines = raw.splitlines(keepends=True)
        if lines and not lines[-1].endswith(b"\n") and allow_incomplete:
            discarded_fragments[directory.name] = len(lines.pop())
        for line in lines:
            row = json.loads(line)
            key = (row["file"], row["profile"])
            assert key not in rows
            assert row["file"] in expected
            assert row["profile"] in {p["id"] for p in profiles}
            assert row["input_sha256"] == entries[row["file"]]["sha256"]
            assert row["logic"] == entries[row["file"]]["logic"]
            assert math.isfinite(row["wall_seconds"]) and row["wall_seconds"] >= 0
            rows[key] = row
        if (directory / "summary.json").exists():
            summary = json.loads((directory / "summary.json").read_text())
            if not summary["stopped"]:
                finished.append(shard)
        journals[directory.name] = hashlib.sha256(raw).hexdigest()
    assert profiles is not None
    expected_rows = len(entries) * len(profiles)
    complete = (
        len(rows) == expected_rows
        and len(finished) == shards
        and not (campaign / "STOP.json").exists()
        and not discarded_fragments
    )
    if not allow_incomplete and not complete:
        raise ValueError(
            "incomplete or stopped census; use --allow-incomplete for triage"
        )
    groups = defaultdict(list)
    for row in rows.values():
        parts = Path(row["file"]).parts
        family = parts[2] if len(parts) > 3 else "(root)"
        groups[("profile", row["profile"])].append(row)
        groups[("logic", row["logic"], row["profile"])].append(row)
        groups[("family", row["logic"], family, row["profile"])].append(row)
    comparisons = {}
    ids = [p["id"] for p in profiles]
    for reference in ids:
        if reference == "candidate":
            continue
        pairs = [
            (rows[(name, reference)], rows[(name, "candidate")])
            for name in entries
            if (name, reference) in rows and (name, "candidate") in rows
        ]
        both = [(a, b) for a, b in pairs if solved(a) and solved(b)]
        agreed = [(a, b) for a, b in both if a["answers"] == b["answers"]]
        timed = [
            (a, b) for a, b in agreed if max(a["wall_seconds"], b["wall_seconds"]) >= 1
        ]
        ratios = [
            max(b["wall_seconds"], 1e-9) / max(a["wall_seconds"], 1e-9)
            for a, b in timed
        ]
        comparisons[reference] = {
            "paired_rows": len(pairs),
            "both_solved": len(both),
            "both_solved_and_agree": len(agreed),
            "decisive_disagreements": [
                {
                    "file": a["file"],
                    "reference": a["answers"],
                    "candidate": b["answers"],
                }
                for a, b in both
                if a["answers"] != b["answers"]
            ],
            "candidate_only_solved": [
                b["file"] for a, b in pairs if solved(b) and not solved(a)
            ],
            "reference_only_solved": [
                a["file"] for a, b in pairs if solved(a) and not solved(b)
            ],
            "timing_pairs_at_least_one_second": len(timed),
            "candidate_over_reference_geomean": math.exp(
                statistics.mean(map(math.log, ratios))
            )
            if ratios
            else None,
            "timing_note": "Single-pass provisional timings; paired successful rows with either runtime >=1s only.",
        }
    return {
        "status": "complete" if complete else "incomplete",
        "manifest_sha256": manifest_sha,
        "expected_inputs": len(entries),
        "expected_rows": expected_rows,
        "observed_rows": len(rows),
        "complete_shards": sorted(finished),
        "timeout_seconds": timeout,
        "profile_ids": ids,
        "profiles": profiles,
        "journal_sha256": journals,
        "metadata_sha256": metadata_hashes,
        "discarded_trailing_fragment_bytes": discarded_fragments,
        "summary": {
            "/".join(k): aggregate(v, timeout) for k, v in sorted(groups.items())
        },
        "comparisons": comparisons,
        "note": "PAR2 denominators are observed rows only. An incomplete census is diagnostic, never full-corpus qualification. SAT model validation is a separate stage.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--shards", type=int, default=64)
    parser.add_argument("--allow-incomplete", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = summarize(args.campaign, args.manifest, args.shards, args.allow_incomplete)
    args.out.write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                k: v
                for k, v in report.items()
                if k in ("status", "observed_rows", "expected_rows")
            }
        )
    )


if __name__ == "__main__":
    main()
