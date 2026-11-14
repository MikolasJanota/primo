#!/usr/bin/env python3
"""Replay native export failures, optionally pairing a frozen baseline."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import time
from pathlib import Path

from micromath_stress import digest, write_json


def classify(returncode: int, answers: list[str], stats: dict) -> str:
    # An answer printed before a failing exit is never a successful export.
    if returncode != 0:
        return "native_error"
    if answers == ["sat"]:
        return "wrong_answer"
    if answers == ["unknown"]:
        return "native_incomplete"
    if answers == ["unsat"] and ":export.final-write.us" in stats:
        return "exported"
    return "invalid_result"


def run_native(command: list[str], output, error):
    child = subprocess.Popen(command, stdout=output, stderr=error)
    try:
        _, status, usage = os.wait4(child.pid, 0)
    except BaseException:
        child.kill()
        child.wait()
        raise
    child.returncode = os.waitstatus_to_exitcode(status)
    return child.returncode, usage


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("selection", "saved", "baseline", "candidate", "out"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    parser.add_argument("--index", required=True, type=int)
    parser.add_argument("--candidate-git", required=True)
    parser.add_argument("--candidate-only", action="store_true")
    args = parser.parse_args()
    if not os.environ.get("SLURM_JOB_ID"):
        parser.error("native export replay requires SLURM")
    selection = json.loads(args.selection.read_text())
    case = selection["cases"][args.index]
    source = (args.saved / case["saved_source"]).resolve()
    if not source.is_relative_to(args.saved.resolve()):
        parser.error("input escapes frozen source root")
    if digest(source) != case["case"]["input_sha256"]:
        parser.error("source differs from frozen input")
    args.out.mkdir(parents=True, exist_ok=False)
    report = {
        "finished": False,
        "case": case,
        "job": os.environ["SLURM_JOB_ID"],
        "candidate_git": args.candidate_git,
        "baseline_git": selection["baseline_git"],
        "baseline_replayed": not args.candidate_only,
        "selection_sha256": digest(args.selection),
        "limits": {"child_address_bytes": 5368709120, "time": None},
        "output": "/dev/null; native completion only, no saved certificate or checker",
        "rows": [],
    }
    write_json(args.out / "summary.json", report)
    for label in (("candidate",) if args.candidate_only else ("baseline", "candidate")):
        binary = getattr(args, label).resolve()
        expected = (
            selection["baseline_git"] if label == "baseline" else args.candidate_git
        )
        version = subprocess.run(
            [binary, "--version"], capture_output=True, text=True, check=True
        ).stdout
        if f"git: {expected[:8]}\n" not in version:
            parser.error(f"{label} binary revision mismatch")
        directory = args.out / label
        directory.mkdir()
        command = [
            "prlimit",
            "--as=5368709120",
            "--cpu=unlimited",
            "--fsize=unlimited",
            "--",
            str(binary),
            "--quiet",
            "--stats",
            "--export-cnf-reduction=core",
            "--export-cnf",
            "/dev/null",
            str(source),
        ]
        row = {"variant": label, "binary_sha256": digest(binary), "finished": False}
        report["rows"].append(row)
        write_json(args.out / "summary.json", report)
        started = time.monotonic()
        with (directory / "native.out").open("w") as output, (
            directory / "native.err"
        ).open("w") as error:
            try:
                returncode, usage = run_native(command, output, error)
            except OSError as failure:
                row.update(finished=True, status="launch_error", diagnostic=str(failure))
                report.update(finished=True, workflow_failed=True)
                write_json(args.out / "summary.json", report)
                raise
        stderr = (directory / "native.err").read_text(errors="replace")
        answers = [
            line
            for line in (directory / "native.out").read_text().splitlines()
            if line in ("sat", "unsat", "unknown")
        ]
        stats = {
            key: int(value)
            for key, value in re.findall(r"(?m)^(:[\w.-]+) ([0-9]+)$", stderr)
        }
        write_json(
            directory / "resource.json",
            {
                "peak_rss_kib": usage.ru_maxrss,
                "user_seconds": usage.ru_utime,
                "system_seconds": usage.ru_stime,
            },
        )
        row.update(
            finished=True,
            seconds=time.monotonic() - started,
            exit_code=returncode,
            answers=answers,
            stats=stats,
            diagnostic=next(
                (x for x in reversed(stderr.splitlines()) if x and not x.startswith(":")),
                "",
            ),
            peak_rss_kib=usage.ru_maxrss,
            status=classify(returncode, answers, stats),
        )
        write_json(args.out / "summary.json", report)
        if row["status"] == "wrong_answer":
            raise SystemExit("native SAT disagrees with frozen solved-UNSAT input")
    report["finished"] = True
    write_json(args.out / "summary.json", report)


if __name__ == "__main__":
    main()
