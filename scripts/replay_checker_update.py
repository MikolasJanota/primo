#!/usr/bin/env python3
"""Pair saved arithmetic checker inputs at 5 GiB, without external stage deadlines.

Each SLURM task runs one case/profile. Complete certificates stream to the raw
producer/kernel pipe. Challenge-only and empty-certificate loading probes never
count as independently verified proofs.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import platform
import signal
import subprocess
import time
from pathlib import Path

from micromath_stress import digest, write_json
from replay_checker_handoff import CADICAL_SHA256, pipeline_status, tail
from stream_arithmetic_certificate import certificate_chunks, limited, stop_group


def saved_file(root: Path, record: dict) -> Path:
    path = (root / record["path"]).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("saved input escapes artifact root or is missing")
    if path.stat().st_size != record["bytes"]:
        raise ValueError("saved input size differs")
    if record.get("sha256") and digest(path) != record["sha256"]:
        raise ValueError("saved input hash differs")
    return path


ARITHMETIC_BINARIES = frozenset(
    ("build-axioms", "smt/build-lra-challenge", "smt/build-lia-challenge",
     "smt/prove-lra", "smt/prove-lia", "check-solution")
)
SAT_BINARIES = frozenset(("sat/build-challenge", "sat/prove-lrat"))
FUZZ_BINARIES = SAT_BINARIES | {"build-axioms", "check-solution"}


def build_hashes(
    checker: Path, report: Path, revision: str, *, required=ARITHMETIC_BINARIES
) -> dict:
    checker, report = checker.resolve(), report.resolve()
    if (
        subprocess.check_output(
            ["git", "-C", checker, "rev-parse", "HEAD"], text=True
        ).strip()
        != revision
    ):
        raise ValueError("checker revision differs")
    if (
        subprocess.check_output(
            ["git", "-C", checker, "status", "--porcelain", "--untracked-files=no"],
            text=True,
        ).strip()
        or not (report / "FINISHED").is_file()
    ):
        raise ValueError("checker build is dirty or unfinished")
    receipt_revision = (report / "revision.txt").read_text().splitlines()
    if not receipt_revision or receipt_revision[0] != revision:
        raise ValueError("build receipt revision differs from checker revision")
    hashes = {}
    for line in (report / "binaries.sha256").read_text().splitlines():
        checksum, filename = line.split(maxsplit=1)
        filename = filename.strip()
        if filename in hashes:
            raise ValueError("duplicate checker binary in build receipt")
        path = (checker / filename).resolve()
        if not path.is_relative_to(checker) or digest(path) != checksum:
            raise ValueError("checker binary differs from qualified build")
        hashes[filename] = checksum
    if set(hashes) not in (ARITHMETIC_BINARIES, ARITHMETIC_BINARIES | SAT_BINARIES):
        raise ValueError("unexpected checker binary inventory")
    if not set(required).issubset(hashes):
        raise ValueError("build receipt does not qualify the required checker binaries")
    return hashes


def kernel_markers(path: Path) -> str:
    """Inspect all kernel output without retaining the complete file."""
    markers = set()
    with path.open() as stream:
        for line in stream:
            text = line.rstrip("\r\n")
            if text in ("challenge proven", "Inconsistency proven!"):
                markers.add(text)
    return "\n".join(sorted(markers))


def send_certificate(producer, kernel, native: Path, logic: str, report: dict):
    """On interruption, stop both consumers before closing the buffering writer."""
    try:
        with native.open() as certificate:
            for chunk in certificate_chunks(certificate, io.StringIO(), logic):
                producer.stdin.write(chunk.encode())
    except BrokenPipeError:
        report["transport_broken_pipe"] = True
    except BaseException:
        for child in (producer, kernel):
            stop_group(child)
        raise
    finally:
        try:
            producer.stdin.close()
        except BrokenPipeError:
            report["transport_broken_pipe"] = True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in (
        "selection",
        "artifacts",
        "micromath",
        "build-report",
        "cadical",
        "out",
    ):
        parser.add_argument(f"--{flag}", type=Path, required=True)
    parser.add_argument("--checker-git", required=True)
    parser.add_argument("--profile", choices=("old", "new"), required=True)
    parser.add_argument("--index", type=int, required=True)
    args = parser.parse_args()
    if not os.environ.get("SLURM_JOB_ID"):
        parser.error("checker replays require SLURM")
    for flag in (
        "selection",
        "artifacts",
        "micromath",
        "build_report",
        "cadical",
        "out",
    ):
        setattr(args, flag, getattr(args, flag).resolve())
    selection = json.loads(args.selection.read_text())
    if not 0 <= args.index < len(selection["cases"]):
        parser.error("invalid case index")
    case = selection["cases"][args.index]
    if case["logic"] not in ("QF_LRA", "QF_LIA") or case["mode"] not in (
        "proof",
        "challenge_only",
        "producer_load_probe",
    ):
        parser.error("unsupported replay mode or logic")
    hashes = build_hashes(args.micromath, args.build_report, args.checker_git)
    if digest(args.cadical) != CADICAL_SHA256:
        raise ValueError("SAT executable differs from original replay")
    args.out.mkdir(parents=True, exist_ok=False)
    report = {
        "finished": False,
        "status": "checking_inputs",
        "case": case,
        "index": args.index,
        "profile": args.profile,
        "checker_git": args.checker_git,
        "binary_sha256": hashes,
        "cadical_sha256": CADICAL_SHA256,
        "selection_sha256": digest(args.selection),
        "job_id": os.environ["SLURM_JOB_ID"],
        "host": platform.node(),
        "workflow_sha256": {
            name: digest(Path(__file__).with_name(name))
            for name in (
                Path(__file__).name,
                "stream_arithmetic_certificate.py",
                "replay_checker_handoff.py",
                "micromath_stress.py",
                "replay_micromath_lra.py",
                "check_lra_certificate.py",
                "certificate_cnf_statement.py",
            )
        },
        "native_solver_rerun": False,
        "source_to_cnf_verified": False,
        "limits": {
            "child_address_bytes": 5368709120,
            "external_stage_seconds": None,
            "file_bytes": None,
            "slurm_memory_mib": os.environ.get("SLURM_MEM_PER_NODE"),
        },
        "stages": {},
    }
    children = {}
    handles = []
    started = time.monotonic()

    def checkpoint():
        write_json(args.out / "summary.json", report)

    def spawn(name, command, *, stdin=None, stdout=None):
        error = (args.out / f"{name}.err").open("wb")
        handles.append(error)
        if stdout is None:
            stdout = (args.out / f"{name}.out").open("wb")
            handles.append(stdout)
        child = subprocess.Popen(
            limited(command),
            cwd=args.micromath,
            stdin=stdin,
            stdout=stdout,
            stderr=error,
            start_new_session=True,
        )
        children[name] = child
        report["stages"][name] = {
            "command": [str(x) for x in command],
            "started_seconds": time.monotonic() - started,
        }
        report["status"] = "running_" + name
        checkpoint()
        return child

    def wait(name):
        child = children[name]
        _, status, usage = os.wait4(child.pid, 0)
        child.returncode = os.waitstatus_to_exitcode(status)
        stage = report["stages"][name]
        stage.update(
            exit_code=child.returncode,
            seconds=time.monotonic() - started - stage["started_seconds"],
            peak_rss_kib=usage.ru_maxrss,
            user_seconds=usage.ru_utime,
            system_seconds=usage.ru_stime,
        )
        checkpoint()
        return child.returncode

    def interrupted(_signum, _frame):
        raise InterruptedError("checker replay interrupted")

    for caught in (signal.SIGTERM, signal.SIGINT):
        signal.signal(caught, interrupted)
    checkpoint()
    try:
        statement = saved_file(args.artifacts, case["statement"])
        report["statement_sha256"] = digest(statement)
        native = None
        if case["mode"] == "proof":
            native = saved_file(args.artifacts, case["native"])
        axioms = args.out / "axioms.umd"
        spawn(
            "axioms",
            [args.micromath / "build-axioms", "--fragment", "finitary", axioms],
        )
        if wait("axioms"):
            report["status"] = "axioms_error"
            return
        theory = "lia" if case["logic"] == "QF_LIA" else "lra"
        challenge = args.out / "challenge.umd"
        spawn(
            "challenge",
            [
                args.micromath / f"smt/build-{theory}-challenge",
                axioms,
                statement,
                challenge,
            ],
        )
        if wait("challenge"):
            report["status"] = "challenge_error"
            return
        report["challenge_bytes"] = challenge.stat().st_size
        if case["mode"] == "challenge_only":
            report["status"] = "challenge_built"
            return
        command = [args.micromath / f"smt/prove-{theory}", challenge, "/dev/stdin", "-"]
        command += ["--raw", "--cadical", args.cadical]
        if case["mode"] == "producer_load_probe":
            # Empty certificate: diagnostic probe only, never a verified proof.
            with open(os.devnull, "rb") as empty, open(os.devnull, "wb") as sink:
                spawn("producer", command, stdin=empty, stdout=sink)
                report["status"] = (
                    "load_probe_exit_zero"
                    if wait("producer") == 0
                    else "load_probe_error"
                )
            return
        kernel = spawn(
            "kernel",
            [args.micromath / "check-solution", challenge, "-"],
            stdin=subprocess.PIPE,
        )
        producer = spawn(
            "producer", command, stdin=subprocess.PIPE, stdout=kernel.stdin
        )
        kernel.stdin.close()
        send_certificate(producer, kernel, native, case["logic"], report)
        codes = [wait("producer"), wait("kernel")]
        report["pipeline_exit_codes"] = codes
        report["status"] = pipeline_status(
            {"state": "ok" if codes == [0, 0] else "error"},
            codes,
            kernel_markers(args.out / "kernel.out"),
        )
    except BaseException as error:
        report["status"] = "workflow_error"
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        # Kill groups before closing handles that might flush into abandoned pipes.
        for child in children.values():
            stop_group(child)
        for handle in handles:
            handle.close()
        for name in ("challenge", "producer", "kernel"):
            report[name + "_diagnostic"] = tail(args.out / f"{name}.err")
        report["kernel_result"] = tail(args.out / "kernel.out")
        report.update(finished=True, seconds=time.monotonic() - started)
        checkpoint()


if __name__ == "__main__":
    main()
