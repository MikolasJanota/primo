#!/usr/bin/env python3
"""Run a standard heap profiler on one saved uM producer input inside SLURM."""

from __future__ import annotations

import argparse
import json
import os
import platform
import signal
import subprocess
import time
from pathlib import Path

from micromath_stress import digest
from replay_checker_handoff import CADICAL_SHA256
from replay_checker_update import build_hashes
from stream_arithmetic_certificate import limited, stop_group


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("heaptrack", "massif-pages"), required=True)
    for name in ("checker", "build-report", "challenge", "certificate", "cadical", "tools", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--checker-git", required=True)
    args = parser.parse_args()
    if not os.environ.get("SLURM_JOB_ID"):
        parser.error("memory profiling requires SLURM")
    hashes = build_hashes(args.checker, args.build_report, args.checker_git)
    if digest(args.cadical) != CADICAL_SHA256:
        raise ValueError("SAT executable differs from qualified replay")
    args.out.mkdir(parents=True, exist_ok=False)
    producer = [
        args.checker / "smt/prove-lia",
        args.challenge,
        args.certificate,
        "-",
        "--raw",
        "--cadical",
        args.cadical,
    ]
    if args.mode == "heaptrack":
        command = [
            args.tools / "usr/bin/heaptrack",
            "--raw",
            "--output",
            args.out / "heaptrack",
        ]
    else:
        command = [
            "valgrind",
            "--tool=massif",
            "--pages-as-heap=yes",
            "--time-unit=ms",
            "--depth=24",
            "--threshold=0.1",
            "--max-snapshots=100",
            "--detailed-freq=1",
            f"--massif-out-file={args.out / 'massif.out'}",
            f"--log-file={args.out / 'valgrind.log'}",
        ]
    command = limited(command + producer)
    report = {
        "mode": args.mode,
        "job_id": os.environ["SLURM_JOB_ID"],
        "host": platform.node(),
        "checker_git": args.checker_git,
        "binary_sha256": hashes,
        "challenge_sha256": digest(args.challenge),
        "certificate_sha256": digest(args.certificate),
        "command": list(map(str, command)),
        "limits": {"address_bytes": 5368709120, "seconds": None, "file_bytes": None},
        "proof_acceptance": "producer-only profile; no kernel verification",
    }
    (args.out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    environment = dict(os.environ, DEBUGINFOD_URLS="")
    # Per-clause slot statistics can produce gigabytes of diagnostic text.
    # Use the debugger snapshot for capacity/live-slot counts instead.
    environment.pop("MICROMATH_SLOT_STATS", None)
    environment["LD_LIBRARY_PATH"] = str(args.tools / "usr/lib64") + (
        ":" + environment["LD_LIBRARY_PATH"] if environment.get("LD_LIBRARY_PATH") else ""
    )

    def interrupt(_signum, _frame):
        raise InterruptedError("profiling interrupted")

    signal.signal(signal.SIGTERM, interrupt)
    signal.signal(signal.SIGINT, interrupt)
    started = time.monotonic()
    with (args.out / "producer.err").open("wb") as error, open(os.devnull, "wb") as sink:
        child = subprocess.Popen(
            command, stdout=sink, stderr=error, env=environment, start_new_session=True
        )
        try:
            _, status, usage = os.wait4(child.pid, 0)
            child.returncode = os.waitstatus_to_exitcode(status)
            report.update(
                exit_code=child.returncode,
                seconds=time.monotonic() - started,
                peak_rss_kib=usage.ru_maxrss,
                user_seconds=usage.ru_utime,
                system_seconds=usage.ru_stime,
                finished=True,
            )
        finally:
            stop_group(child)
            (args.out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
