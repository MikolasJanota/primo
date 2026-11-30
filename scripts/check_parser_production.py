#!/usr/bin/env python3
"""Audit parser solve measurements and replay every complete native SAT profile.

This correctness stage never contributes time to the original measurements.
The scoped interpreter preserves query identity and asks Dolmen about the model
returned by the same live session, rather than replacing it with fresh solves.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

import benchmark_parser as measurement
import validate_incremental as scoped


def load_runs(directories):
    metadata = [json.loads((d / "metadata.json").read_text()) for d in directories]
    rows = [
        json.loads(line)
        for d in directories
        for line in (d / "rows.jsonl").read_text().splitlines()
    ]
    measurement.validate_runs(metadata, rows)
    if metadata[0]["phase"] != "solve":
        raise ValueError("expected production solve measurements")
    recover_observed_answers(directories, rows)
    return metadata[0], rows


def parent_file_identities(directories):
    return [
        {
            "shard": json.loads((d / "metadata.json").read_text())["shard"],
            "directory": d.name,
            "metadata_sha256": measurement.sha256(d / "metadata.json"),
            "rows_sha256": measurement.sha256(d / "rows.jsonl"),
        }
        for d in directories
    ]


def recover_observed_answers(directories, rows):
    by_artifact = {
        path.stem: path
        for directory in directories
        for path in directory.glob("*.stdout")
    }
    for row in rows:
        if row["status"] == "not-run-after-failure":
            continue
        path = by_artifact.get(row["artifact"])
        if path is None:
            raise ValueError("missing original stdout for answer audit")
        text = path.read_text()
        alternatives = []
        for legacy in (False, True):
            answers = []
            try:
                items = measurement.response_items(
                    text, legacy=legacy, prefix=row["status"] != "ok"
                )
            except ValueError:
                continue
            for item in items:
                if item in {"sat", "unsat", "unknown"}:
                    answers.append(item)
                elif item != "success" and (
                    not item.startswith("(") or re.match(r"\(\s*error(?:\s|\))", item)
                ):
                    # Do not shift query identities after an error/invalid item.
                    break
            alternatives.append(answers)
        if not alternatives or any(a != alternatives[0] for a in alternatives):
            raise ValueError("ambiguous legacy/modern stdout framing")
        row["observed_answers"] = alternatives[0]
        row["stdout_sha256"] = measurement.sha256(path)


def answer_disagreements(rows):
    """Compare every observed decisive query, including prefixes before timeout."""
    by_query = defaultdict(lambda: defaultdict(set))
    for row in rows:
        for query, answer in enumerate(
            row.get("observed_answers", row.get("answers", []))
        ):
            if answer in {"sat", "unsat"}:
                by_query[(row["file"], query)][answer].add(row["profile"])
    return [
        {
            "file": file,
            "query": query,
            "answers": {a: sorted(p) for a, p in answers.items()},
        }
        for (file, query), answers in sorted(by_query.items())
        if len(answers) > 1
    ]


def select_sat_profiles(metadata, rows):
    profiles = {p["id"]: p for p in metadata["profiles"]}
    return [
        (file, profile, value["work_check"])
        for (file, _mode, _transport, profile), value in sorted(
            measurement.aggregate(rows).items()
        )
        if value["status"] == "ok"
        and "sat" in value["work_check"]
        and not profiles[profile].get("reference", False)
    ]


def replay(args):
    if "SLURM_JOB_ID" not in os.environ:
        raise ValueError("model replay requires SLURM")
    metadata, rows = load_runs(args.inputs)
    profiles = {p["id"]: p for p in metadata["profiles"]}
    entries = {e["file"]: e for e in metadata["entries"]}
    disagreements = answer_disagreements(rows)
    if disagreements:
        raise ValueError(f"answer disagreements block replay: {disagreements!r}")
    selected = select_sat_profiles(metadata, rows)
    args.out.mkdir(parents=True, exist_ok=False)
    identity = {
        "slurm_job": os.environ["SLURM_JOB_ID"],
        "manifest_sha256": metadata["manifest_sha256"],
        "parent_driver_sha256": metadata["driver_sha256"],
        "parent_files": parent_file_identities(args.inputs),
        "script_sha256": measurement.sha256(Path(__file__)),
        "scoped_driver_sha256": measurement.sha256(Path(scoped.__file__)),
        "shard": args.shard,
        "shards": args.shards,
        "timeout": args.timeout,
        "dolmen_timeout": args.dolmen_timeout,
        "expected_all_profiles": len(selected),
        "expected_all_sat_queries": sum(a.count("sat") for _, _, a in selected),
        "expected_shard_profiles": sum(
            i % args.shards == args.shard for i in range(len(selected))
        ),
        "dolmen": measurement.identity(args.dolmen),
        "profiles": {},
        "observed_answer_audit": [
            {
                "file": r["file"],
                "profile": r["profile"],
                "trial": r["trial"],
                "status": r["status"],
                "answers": r.get("observed_answers", []),
                "stdout_sha256": r.get("stdout_sha256"),
            }
            for r in rows
            if r["status"] != "not-run-after-failure"
        ],
    }
    (args.out / "identity.json").write_text(json.dumps(identity, indent=2) + "\n")
    results = []
    for index, (file, profile, answers) in enumerate(selected):
        if index % args.shards != args.shard:
            continue
        p = profiles[profile]
        solver = p["binary"]["path"]
        if profile not in identity["profiles"]:
            actual = measurement.identity(solver)
            if actual["sha256"] != p["binary"]["sha256"]:
                raise ValueError("recorded native binary was replaced")
            identity["profiles"][profile] = actual
            (args.out / "identity.json").write_text(
                json.dumps(identity, indent=2) + "\n"
            )
        path = (args.root / file).resolve()
        path.relative_to(args.root.resolve())
        source = path.read_bytes()
        if hashlib.sha256(source).hexdigest() != entries[file]["sha256"]:
            raise ValueError("recorded input was replaced")
        # CR and LF are token content inside quoted symbols, not just layout.
        text = source.decode("utf-8")
        del source  # Do not retain a second full input buffer during model replay.
        query_count = sum(
            head[0] == "check-sat" for _, _, head in scoped.command_spans(text)
        )
        if query_count != len(answers):
            raise ValueError(f"missing/extra original query answers: {file}")
        options = argparse.Namespace(
            solver=solver,
            solver_arg=p.get("solver_args", ["--quiet"]),
            ref="unused-with-recorded-answer-oracle",
            ref_arg=[],
            dolmen=str(args.dolmen),
            timeout=args.timeout,
            dolmen_timeout=args.dolmen_timeout,
            chunk_bytes=0,
        )
        directory = args.out / f"profile-{index:04d}"
        result = scoped.validate(text, directory, options, expected_answers=answers)
        row = {
            "file": file,
            "profile": profile,
            "input_sha256": entries[file]["sha256"],
            "solver_args": options.solver_arg,
            "expected_answers": answers,
            "expected_sat_queries": answers.count("sat"),
            "artifact": directory.name,
            "result": result,
        }
        results.append(row)
        with (args.out / "rows.jsonl").open("a") as output:
            output.write(json.dumps(row) + "\n")
        if result["outcome"] != "pass":
            break  # Preserve the first blocker; no promotion on partial coverage.
    identity["outcomes"] = dict(Counter(r["result"]["outcome"] for r in results))
    identity["completed_profiles"] = len(results)
    identity["direct_dolmen_sat_queries"] = sum(
        q["answer"] == "sat" and q["outcome"] == "pass"
        for r in results
        for q in r["result"]["queries"]
    )
    (args.out / "summary.json").write_text(json.dumps(identity, indent=2) + "\n")
    return int(
        len(results) != identity["expected_shard_profiles"]
        or any(r["result"]["outcome"] != "pass" for r in results)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, nargs="+", required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--dolmen", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--shards", type=int, default=1)
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("--dolmen-timeout", type=float, default=60)
    args = parser.parse_args()
    if (
        not 0 <= args.shard < args.shards
        or args.timeout <= 0
        or args.dolmen_timeout <= 0
    ):
        parser.error("invalid shard or timeout")
    return replay(args)


if __name__ == "__main__":
    raise SystemExit(main())
