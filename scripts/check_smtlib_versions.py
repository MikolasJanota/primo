#!/usr/bin/env python3
"""Differential merge gate for the version/policy matrix, using original alias mutations."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import socket
import subprocess
import time
from collections import Counter
from pathlib import Path

from check_smtlib_lexical_conformance import generated_alias_cases

VERSIONS = ("2.0", "2.5", "2.6", "2.7")


def cases(count, seed):
    for index, original in enumerate(generated_alias_cases(count, seed)):
        version = VERSIONS[index % len(VERSIONS)]
        strict = bool((index // len(VERSIONS)) % 2)
        # Every generated declaration has an atomic name/sort. Use the common
        # 2.0 declaration grammar so reference answer comparison needs no
        # version-specific extensions from the reference solver.
        text = re.sub(
            r"\(declare-const ([^()]+) ([^() ]+)\)",
            r"(declare-fun \1 () \2)",
            original["input"],
        )
        yield {
            **original,
            "version": version,
            "strict": strict,
            "pin": bool((index // 8) % 2),
            "input": f"(set-info :smt-lib-version {version})\n" + text,
        }


def run(command, text, timeout):
    start = time.monotonic()
    try:
        process = subprocess.run(
            command,
            input=text,
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
        return {
            "exit": process.returncode,
            "stdout": process.stdout,
            "stderr": process.stderr,
            "seconds": time.monotonic() - start,
        }
    except subprocess.TimeoutExpired as error:
        return {
            "exit": None,
            "stdout": (error.stdout or b"").decode(errors="replace"),
            "stderr": (error.stderr or b"").decode(errors="replace"),
            "seconds": time.monotonic() - start,
        }


def classify(result, expected):
    # Inspect termination first: a printed answer never rescues a failed process.
    code = result["exit"]
    if code is None:
        return "timeout"
    if code < 0:
        return "crash"
    output = result["stdout"]
    if code != 0:
        if "unsupported" in output:
            return "unsupported"
        if "(error " in output:
            return "parser-or-type-error"
        return "process-error"
    if "(error " in output:
        return "parser-or-type-error"
    if "unsupported" in output:
        return "unsupported"
    answers = re.findall(r"(?m)^\s*(sat|unsat|unknown)\s*$", output)
    if "unknown" in answers:
        return "unknown"
    return "pass" if answers == expected else "wrong-answer"


def identity(command):
    result = subprocess.run(
        [command, "--version"], text=True, capture_output=True, timeout=20, check=True
    )
    path = Path(command).resolve()
    return {
        "path": str(path),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "version": result.stdout + result.stderr,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solver", type=Path, required=True)
    parser.add_argument("--ref", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--solver-arg", action="append", default=[])
    parser.add_argument("--count", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=20261129)
    parser.add_argument("--timeout", type=float, default=5)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.count < 1 or args.timeout <= 0:
        parser.error("count and timeout must be positive")
    solver = str(args.solver.resolve())
    reference = str(args.ref.resolve())
    identities = {"solver": identity(solver), "reference": identity(reference)}
    if f"git: {args.source_commit}" not in identities["solver"]["version"].splitlines():
        parser.error("solver revision does not match --source-commit")
    args.out.mkdir(parents=True, exist_ok=False)
    metadata = {
        "source_commit": args.source_commit,
        "generator": "generated_alias_cases",
        "seed": args.seed,
        "count": args.count,
        "timeout_seconds": args.timeout,
        "host": socket.gethostname(),
        "slurm_job": os.environ.get("SLURM_JOB_ID"),
        "tools": identities,
        "solver_command": [
            solver,
            "--quiet",
            "--max-theory-conflicts=1000",
            *args.solver_arg,
        ],
        "reference_command": [reference, "-smt2", "-in"],
    }
    (args.out / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    statuses = (
        "pass",
        "wrong-answer",
        "crash",
        "parser-or-type-error",
        "timeout",
        "unsupported",
        "process-error",
        "unknown",
        "reference-disagreement",
    )
    totals = Counter(dict.fromkeys(statuses, 0))
    candidate_counts = Counter(dict.fromkeys(statuses, 0))
    reference_counts = Counter(dict.fromkeys(statuses, 0))
    matrix = Counter()
    fields = [
        "id",
        "logic",
        "version",
        "strict",
        "pinned",
        "status",
        "candidate_status",
        "reference_status",
        "solver_exit",
        "ref_exit",
        "solver_seconds",
        "ref_seconds",
        "input_sha256",
    ]
    with (args.out / "answers.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for case in cases(args.count, args.seed):
            options = [
                "--smtlib-version=" + (case["version"] if case["pin"] else "auto")
            ]
            if case["strict"]:
                options.append("--smtlib-strict")
            candidate = run(
                metadata["solver_command"] + options, case["input"], args.timeout
            )
            ref = run(metadata["reference_command"], case["input"], args.timeout)
            ref_status = classify(ref, case["answers"])
            status = classify(candidate, case["answers"])
            candidate_status = status
            candidate_counts[candidate_status] += 1
            reference_counts[ref_status] += 1
            if ref_status != "pass":
                status = (
                    "reference-disagreement"
                    if ref_status == "wrong-answer"
                    else "reference-" + ref_status
                )
            totals[status] += 1
            matrix[
                f"{case['version']}/{'strict' if case['strict'] else 'compat'}/{status}"
            ] += 1
            writer.writerow(
                {
                    "id": case["id"],
                    "logic": case["group"],
                    "version": case["version"],
                    "strict": case["strict"],
                    "pinned": case["pin"],
                    "status": status,
                    "candidate_status": candidate_status,
                    "reference_status": ref_status,
                    "solver_exit": candidate["exit"],
                    "ref_exit": ref["exit"],
                    "solver_seconds": candidate["seconds"],
                    "ref_seconds": ref["seconds"],
                    "input_sha256": hashlib.sha256(case["input"].encode()).hexdigest(),
                }
            )
            stream.flush()
            if status != "pass":
                failure = args.out / "failures" / case["id"]
                failure.mkdir(parents=True)
                (failure / "input.smt2").write_text(case["input"])
                (failure / "processes.json").write_text(
                    json.dumps({"candidate": candidate, "reference": ref}, indent=2)
                    + "\n"
                )
    summary = {
        "counts": dict(totals),
        "candidate_counts": dict(candidate_counts),
        "reference_counts": dict(reference_counts),
        "matrix": dict(matrix),
        "total": sum(totals.values()),
    }
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary), flush=True)
    return 0 if totals["pass"] == args.count else 1


if __name__ == "__main__":
    raise SystemExit(main())
