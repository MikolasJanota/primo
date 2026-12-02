#!/usr/bin/env python3
"""Bridge completed census rows to the existing independently checked model replay."""

from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path

import benchmark_parser as measurement
from broad_smtlib_census import write_json


def export(args):
    if (args.campaign / "STOP.json").exists():
        raise ValueError("census stopped; triage before exporting replay parents")
    manifest = json.loads(args.manifest.read_text())
    entries = {e["file"]: e for e in manifest["entries"]}
    directories = sorted(args.campaign.glob("shard-*"))
    assert len(directories) == args.shards
    observed = set()
    profiles = None
    expected_sat = 0
    for directory in directories:
        metadata = json.loads((directory / "metadata.json").read_text())
        summary = json.loads((directory / "summary.json").read_text())
        assert not summary["stopped"] and metadata["shards"] == args.shards
        assert metadata["manifest_sha256"] == measurement.sha256(args.manifest)
        if profiles is None:
            profiles = metadata["profiles"]
        assert profiles == metadata["profiles"]
        profile = next(p for p in profiles if p["id"] == "candidate")
        assert (
            measurement.sha256(Path(profile["binary"]["path"]))
            == profile["binary"]["sha256"]
        )
        shard = metadata["shard"]
        selected = {e["file"]: e for e in manifest["entries"][shard :: args.shards]}
        rows = [
            json.loads(line)
            for line in (directory / "rows.jsonl").read_text().splitlines()
        ]
        keys = [(r["file"], r["profile"]) for r in rows]
        assert len(keys) == len(set(keys)) == len(selected) * len(profiles)
        assert set(keys) == {(file, p["id"]) for file in selected for p in profiles}
        candidate = [r for r in rows if r["profile"] == "candidate"]
        assert not (observed & set(selected))
        observed.update(selected)
        for row in candidate:
            assert row["input_sha256"] == entries[row["file"]]["sha256"]
            assert measurement.sha256(args.root / row["file"]) == row["input_sha256"]
            if row["status"] == "ok":
                assert (
                    row["exit"] == 0
                    and not row["timeout"]
                    and row["answers"] in (["sat"], ["unsat"])
                )
                expected_sat += row["answers"] == ["sat"]
        parent = args.out / f"shard-{shard}"
        parent.mkdir(parents=True, exist_ok=False)
        fields = ["file", "status", "answer", "exit_code", "timeout", "seconds"]
        with (parent / "answers.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            for row in candidate:
                writer.writerow(
                    {
                        "file": row["file"],
                        "status": row["status"],
                        "answer": row["answers"][0] if len(row["answers"]) == 1 else "",
                        "exit_code": row["exit"],
                        "timeout": str(row["timeout"]).lower(),
                        "seconds": row["wall_seconds"],
                    }
                )
        binary = {**profile["binary"], "version": profile["binary"]["version"].strip()}
        write_json(
            parent / "provenance.json",
            {
                "schema_version": 1,
                "status": "complete",
                "run_id": "broad-census-candidate-" + str(shard),
                "root": str(args.root.resolve()),
                "solver": binary,
                "solver_args": profile.get("args", []),
                "timeout": metadata["timeout_seconds"],
                "shards": args.shards,
                "shard_index": shard,
                "inputs": {file: entry["sha256"] for file, entry in selected.items()},
                "measurement_driver": "broad_smtlib_census.py",
                "parent_rows_sha256": measurement.sha256(directory / "rows.jsonl"),
                "parent_metadata_sha256": measurement.sha256(
                    directory / "metadata.json"
                ),
                "note": "Candidate row projection only; performance remains in the immutable census journal.",
            },
        )
    assert observed == set(entries)
    write_json(
        args.out / "export.json",
        {
            "inputs": len(observed),
            "expected_sat": expected_sat,
            "manifest_sha256": measurement.sha256(args.manifest),
            "slurm_job": os.environ["SLURM_JOB_ID"],
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "campaign", "root", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--shards", type=int, required=True)
    args = parser.parse_args()
    if "SLURM_JOB_ID" not in os.environ:
        parser.error("corpus identity verification requires SLURM")
    export(args)


if __name__ == "__main__":
    main()
