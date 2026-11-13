#!/usr/bin/env python3
"""Replay unresolved arithmetic certificates through pipes, only inside SLURM.

No reference solver, external stage deadline, certificate file, or file-size cap.
The initial CNF prefix is spooled while its independent challenge is built. See
qf-lra-certificates.md, 'Streaming unresolved arithmetic cases'.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import platform
import signal
import subprocess
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

from certificate_cnf_statement import write_cnf_statement
from micromath_stress import digest, write_json

MEMORY_BYTES = 5 * 1024**3
BLOCK_CHARS = 65536


def unresolved_cases(ledger, replay):
    """Use the original-certificate replay, never an optimized-profile outcome."""
    rows = [dict(row) for row in ledger["rows"]]
    indexed = {(row["logic"], row["file"]): row for row in rows}
    if len(indexed) != len(rows):
        raise ValueError("duplicate inventory identity")
    for update in replay["rows"]:
        case = update["case"]
        row = indexed[case["logic"], case["file"]]
        for field in ("input_sha256", "native_sha256", "statement_sha256"):
            if row[field] != case[field]:
                raise ValueError(f"replay identity mismatch: {case['file']} {field}")
        row["status"] = update["profiles"]["original"]["status"]
    return [row for row in rows if row["status"] != "verified"]


class PrefixRecorder:
    """Record precisely the lexer's reads, including its one-character lookahead."""

    def __init__(self, source, prefix):
        self.source = source
        self.prefix = prefix

    def read(self, size):
        text = self.source.read(size)
        self.prefix.write(text)
        return text


def certificate_chunks(prefix, remaining, logic):
    """Replay the prefix then the live tail, changing only the LIA version byte."""
    prefix.seek(0)
    first = prefix.read(BLOCK_CHARS)
    if logic == "QF_LIA":
        native_header = "(primo-conflicts\n  (version 3)"
        if not first.startswith(native_header):
            raise ValueError("unexpected native LIA certificate header")
        first = first.replace("(version 3)", "(version 2)", 1)
    yield first
    for stream in (prefix, remaining):
        while text := stream.read(BLOCK_CHARS):
            yield text


def limited(command):
    return [
        "prlimit",
        f"--as={MEMORY_BYTES}",
        "--fsize=unlimited",
        "--cpu=unlimited",
        "--",
        *map(str, command),
    ]


def stop_group(process):
    # A finished producer can still have descendants. Always address its group.
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()


def interrupted(signum, frame):
    del frame
    raise InterruptedError(f"received signal {signum}")


def replay_case(args, case):
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    saved = getattr(args, "saved_sweep", None)
    if saved is not None:
        root = saved.resolve()
        source = (
            root
            / case["logic"]
            / f"shard-{int(case['shard'])}"
            / "run"
            / f"{int(case['index']):03d}"
            / "input.smt2"
        )
    else:
        root = args.corpus.resolve()
        source = root / case["file"]
    source = source.resolve()
    if not source.is_relative_to(root):
        raise ValueError("input escapes source root")
    if digest(source) != case["input_sha256"]:
        raise ValueError("input differs from frozen solved-UNSAT inventory")
    arithmetic = "lia" if case["logic"] == "QF_LIA" else "lra"
    report = {
        "status": "running",
        "finished": False,
        "case": {k: case[k] for k in ("logic", "file", "input_sha256")},
        "previous_status": case["status"],
        "job_id": os.environ["SLURM_JOB_ID"],
        "host": platform.node(),
        "workflow_git": args.workflow_git,
        "native_git": args.native_git,
        "checker_git": args.checker_git,
        "source_to_cnf_verified": False,
        "reference_check": "skipped",
        "limits": {
            "process_address_bytes": MEMORY_BYTES,
            "file_bytes": None,
            "external_stage_seconds": None,
            "native_algorithm_guards": "unchanged",
            "slurm_memory": os.environ.get("SLURM_MEM_PER_NODE"),
        },
        "binary_sha256": {
            str(path): digest(path)
            for path in (
                args.solver,
                args.cadical,
                args.micromath / "build-axioms",
                args.micromath / f"smt/build-{arithmetic}-challenge",
                args.micromath / f"smt/prove-{arithmetic}",
                args.micromath / "check-solution",
            )
        },
        "workflow_sha256": {
            name: digest(Path(__file__).with_name(name))
            for name in (
                "stream_arithmetic_certificate.py",
                "certificate_cnf_statement.py",
            )
        },
        "transport": "native pipe; disk CNF-prefix spool; raw proof pipe",
        "stages": {},
    }
    processes = {}
    started = time.monotonic()

    def checkpoint(stage):
        report["current_stage"] = stage
        report["seconds"] = time.monotonic() - started
        write_json(out / "summary.json", report)

    with ExitStack() as resources:

        def start(name, command, *, stdin=None, stdout=None, pass_fds=()):
            stderr = resources.enter_context((out / f"{name}.err").open("wb"))
            if stdout is None:
                stdout = resources.enter_context((out / f"{name}.out").open("wb"))
            command = limited(command)
            process = subprocess.Popen(
                command,
                cwd=args.micromath,
                stdin=stdin,
                stdout=stdout,
                stderr=stderr,
                start_new_session=True,
                pass_fds=pass_fds,
            )
            resources.callback(stop_group, process)
            processes[name] = process
            report["stages"][name] = {
                "command": command,
                "pid": process.pid,
                "started_seconds": time.monotonic() - started,
            }
            checkpoint(name)
            return process

        def wait(name):
            code = processes[name].wait()
            stage = report["stages"][name]
            stage["exit_code"] = code
            stage["seconds"] = time.monotonic() - started - stage["started_seconds"]
            checkpoint(name)
            return code

        try:
            axioms, challenge = out / "axioms.umd", out / "challenge.umd"
            start(
                "axioms",
                [args.micromath / "build-axioms", "--fragment", "finitary", axioms],
            )
            if wait("axioms"):
                raise RuntimeError("axiom construction failed")
            read_fd, write_fd = os.pipe()
            reader = resources.enter_context(os.fdopen(read_fd, "rb"))
            try:
                start(
                    "native",
                    [
                        args.solver,
                        "--quiet",
                        "--stats",
                        "--export-cnf",
                        f"/dev/fd/{write_fd}",
                        "--export-cnf-reduction=core",
                        source,
                    ],
                    pass_fds=(write_fd,),
                )
            finally:
                os.close(write_fd)
            native = resources.enter_context(
                io.TextIOWrapper(reader, encoding="utf-8", newline="")
            )
            prefix = resources.enter_context(
                tempfile.TemporaryFile(
                    mode="w+t",
                    encoding="utf-8",
                    newline="",
                    dir=out,
                )
            )
            statement = out / "exported-cnf.smt2"
            checkpoint("cnf_prefix")
            with statement.open("x") as output:
                report["cnf"] = write_cnf_statement(
                    PrefixRecorder(native, prefix),
                    output,
                    case["logic"],
                    prefix_only=True,
                )
            prefix.flush()
            report["prefix_bytes"] = os.fstat(prefix.fileno()).st_size
            start(
                "challenge",
                [
                    args.micromath / f"smt/build-{arithmetic}-challenge",
                    axioms,
                    statement,
                    challenge,
                ],
            )
            if wait("challenge"):
                raise RuntimeError("challenge construction failed")
            kernel = start(
                "kernel",
                [args.micromath / "check-solution", challenge, "-"],
                stdin=subprocess.PIPE,
            )
            resources.callback(kernel.stdin.close)
            producer = start(
                "producer",
                [
                    args.micromath / f"smt/prove-{arithmetic}",
                    challenge,
                    "/dev/stdin",
                    "-",
                    "--raw",
                    "--cadical",
                    args.cadical,
                ],
                stdin=subprocess.PIPE,
                stdout=kernel.stdin,
            )
            resources.callback(producer.stdin.close)
            kernel.stdin.close()
            checkpoint("certificate_transport")
            certificate_hash = hashlib.sha256()
            report["certificate_bytes"] = 0
            with producer.stdin:
                for text in certificate_chunks(prefix, native, case["logic"]):
                    block = text.encode("utf-8")
                    producer.stdin.write(block)
                    certificate_hash.update(block)
                    report["certificate_bytes"] += len(block)
            report["certificate_sha256"] = certificate_hash.hexdigest()
            for name in ("native", "producer", "kernel"):
                wait(name)
            answers = [
                line
                for line in (out / "native.out").read_text().splitlines()
                if line in ("sat", "unsat", "unknown")
            ]
            kernel_lines = (out / "kernel.out").read_text().splitlines()
            codes = {name: process.returncode for name, process in processes.items()}
            report["exit_codes"] = codes
            if any(codes.values()):
                report["status"] = "process_error"
            elif answers != ["unsat"]:
                report["status"] = "native_answer_error"
            elif (
                "challenge proven" not in kernel_lines
                or "Inconsistency proven!" in kernel_lines
            ):
                report["status"] = "kernel_rejected"
            else:
                report["status"] = "verified"
        except (OSError, ValueError, RuntimeError) as error:
            report["failure_stage"] = report["current_stage"]
            if isinstance(error, ValueError) and str(error) == "incomplete certificate":
                # EOF means the native writer closed its pipe. Let it finish
                # printing its answer/statistics before collecting its exit.
                wait("native")
            report["status"] = (
                "interrupted"
                if isinstance(error, InterruptedError)
                else "workflow_error"
            )
            report["error"] = f"{type(error).__name__}: {error}"
        finally:
            # Stop every independent group before closing pipe handles (which
            # otherwise can flush into an abandoned, full pipe).
            for process in processes.values():
                stop_group(process)
            for name, process in processes.items():
                report["stages"][name]["exit_code"] = process.returncode
            if "native" in processes:
                report["native_answers"] = [
                    line
                    for line in (out / "native.out").read_text().splitlines()
                    if line in ("sat", "unsat", "unknown")
                ]
                if (
                    report["status"] == "workflow_error"
                    and report.get("failure_stage") == "cnf_prefix"
                ):
                    report["status"] = (
                        "native_error"
                        if processes["native"].returncode
                        else "native_incomplete"
                    )
            report["finished"] = True
            checkpoint("finished")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--previous-replay", type=Path, required=True)
    parser.add_argument("--index", type=int, required=True)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--corpus", type=Path)
    inputs.add_argument("--saved-sweep", type=Path)
    for name in ("solver", "cadical", "micromath", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    for name in ("workflow-git", "native-git", "checker-git"):
        parser.add_argument(f"--{name}", required=True)
    args = parser.parse_args()
    if not os.environ.get("SLURM_JOB_ID"):
        parser.error("solver/checker replay requires SLURM")
    for name in ("solver", "cadical", "micromath", "out"):
        setattr(args, name, getattr(args, name).resolve())
    cases = unresolved_cases(
        json.loads(args.ledger.read_text()),
        json.loads(args.previous_replay.read_text()),
    )
    if not 0 <= args.index < len(cases):
        parser.error("case index outside unresolved inventory")
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, interrupted)
    report = replay_case(args, cases[args.index])
    raise SystemExit(0 if report["status"] == "verified" else 1)


if __name__ == "__main__":
    main()
