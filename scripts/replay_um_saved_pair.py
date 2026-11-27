#!/usr/bin/env python3
"""Replay a saved uM challenge/witness pair through the raw producer/kernel pipe."""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import time
from pathlib import Path

from micromath_stress import digest
from replay_checker_handoff import CADICAL_SHA256, pipeline_status, tail
from replay_checker_update import build_hashes, kernel_markers
from stream_arithmetic_certificate import limited, stop_group


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("checker", "build-report", "challenge", "certificate", "cadical", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--checker-git", required=True)
    parser.add_argument("--logic", choices=("lia", "lra"), required=True)
    args = parser.parse_args()
    if not os.environ.get("SLURM_JOB_ID"):
        parser.error("saved checker replays require SLURM")
    hashes = build_hashes(args.checker, args.build_report, args.checker_git)
    if digest(args.cadical) != CADICAL_SHA256:
        raise ValueError("SAT executable differs from qualified replay")
    args.out.mkdir(parents=True, exist_ok=False)
    report = {
        "checker_git": args.checker_git,
        "binary_sha256": hashes,
        "job_id": os.environ["SLURM_JOB_ID"],
        "challenge_sha256": digest(args.challenge),
        "certificate_sha256": digest(args.certificate),
        "limits": {"address_bytes": 5368709120, "seconds": None, "file_bytes": None},
        "native_solver_rerun": False,
        "source_to_cnf_verified": False,
        "stages": {},
    }
    children = {}
    handles = []
    started = time.monotonic()

    def checkpoint():
        (args.out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")

    def spawn(name, command, **kwargs):
        error = (args.out / (name + ".err")).open("wb")
        handles.append(error)
        command = limited(command)
        children[name] = subprocess.Popen(
            command, stderr=error, start_new_session=True, **kwargs
        )
        report["stages"][name] = {"command": command, "started": time.monotonic()}
        checkpoint()
        return children[name]

    def wait(name):
        child = children[name]
        _, status, usage = os.wait4(child.pid, 0)
        child.returncode = os.waitstatus_to_exitcode(status)
        stage = report["stages"][name]
        stage.update(
            exit_code=child.returncode,
            seconds=time.monotonic() - stage.pop("started"),
            peak_rss_kib=usage.ru_maxrss,
            user_seconds=usage.ru_utime,
            system_seconds=usage.ru_stime,
        )
        checkpoint()
        return child.returncode

    def interrupted(_signum, _frame):
        raise InterruptedError("saved replay interrupted")

    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, interrupted)
    try:
        output = (args.out / "kernel.out").open("wb")
        handles.append(output)
        environment = dict(os.environ)
        environment.pop("MICROMATH_SLOT_STATS", None)
        environment["MICROMATH_FILTER_PROFILE"] = "1"
        kernel = spawn(
            "kernel", [args.checker / "check-solution", args.challenge, "-"],
            stdin=subprocess.PIPE, stdout=output, env=environment,
        )
        spawn(
            "producer",
            [args.checker / ("smt/prove-" + args.logic), args.challenge, args.certificate,
             "-", "--raw", "--cadical", args.cadical],
            stdout=kernel.stdin, env=environment,
        )
        kernel.stdin.close()
        codes = [wait("producer"), wait("kernel")]
        report["pipeline_exit_codes"] = codes
        report["status"] = pipeline_status(
            {"state": "ok" if codes == [0, 0] else "error"}, codes,
            kernel_markers(args.out / "kernel.out"),
        )
    except BaseException as error:
        report["status"] = "workflow_error"
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        for child in children.values():
            stop_group(child)
        for handle in handles:
            handle.close()
        report["producer_diagnostic"] = tail(args.out / "producer.err")
        report["kernel_result"] = tail(args.out / "kernel.out")
        report["seconds"] = time.monotonic() - started
        report["finished"] = True
        checkpoint()


if __name__ == "__main__":
    main()
