#!/usr/bin/env python3
"""SLURM-only CR/LF identifier comparison and separate live-model validation.

Original fixtures follow SMT-LIB 2.7 section 3.1. Reference failures are retained
as conformance observations, not silently used as an answer oracle.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path

import benchmark_parser as measurement
import validate_incremental as scoped


def fixture(separator="\r\n", *, model=False):
    commands = [
        "(set-option :print-success false)",
        *(["(set-option :produce-models true)"] if model else []),
        "(set-logic QF_UF)",
        "(declare-fun |p\rq| () Bool)",
        "(declare-fun |p\nq| () Bool)",
        "(declare-fun |p\r\nq| () Bool)",
        "(assert (and |p\rq| (not |p\nq|) |p\r\nq|))",
        "(check-sat)",
        *(["(get-model)"] if model else []),
        "(push 1)",
        "(assert |p\nq|)",
        "(check-sat)",
        "(pop 1)",
        "(check-sat)",
    ]
    return separator.join(commands) + separator


def observe(command, directory, expected):
    directory.mkdir(parents=True)
    timed_out = False
    try:
        result = subprocess.run(command, capture_output=True, timeout=10, check=False)
        code, stdout, stderr = result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired as error:
        timed_out = True
        code, stdout, stderr = -9, error.stdout or b"", error.stderr or b""
    (directory / "stdout").write_bytes(stdout)
    (directory / "stderr").write_bytes(stderr)
    status, answers = measurement.answer_status(
        {
            "exit": code,
            "timeout": timed_out,
            "stdout": stdout.decode("utf-8", errors="replace"),
            "stderr": stderr.decode("utf-8", errors="replace"),
        }
    )
    if status == "ok" and answers != expected:
        status = "wrong-answer"
    row = {"command": command, "exit": code, "status": status, "answers": answers}
    (directory / "result.json").write_text(json.dumps(row, indent=2) + "\n")
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solver", type=Path, required=True)
    parser.add_argument("--reference", action="append", default=[], metavar="NAME=PATH")
    parser.add_argument(
        "--reference-arg", action="append", default=[], metavar="NAME=ARG"
    )
    parser.add_argument("--dolmen", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not os.environ.get("SLURM_JOB_ID"):
        parser.error("solver comparisons require SLURM")
    args.out.mkdir(parents=True, exist_ok=False)
    solver = str(args.solver.resolve())
    solver_identity = measurement.identity(args.solver)
    if f"git: {args.source_commit}" not in solver_identity["version"].splitlines():
        raise ValueError("native binary does not match source commit")
    reference_identities = {
        name: measurement.identity(Path(binary))
        for name, binary in (item.split("=", 1) for item in args.reference)
    }
    reference_args = {name: [] for name in reference_identities}
    for item in args.reference_arg:
        name, argument = item.split("=", 1)
        reference_args[name].append(argument)
    rows = []
    for layout, separator in (("lf", "\n"), ("crlf", "\r\n"), ("cr", "\r")):
        path = (args.out / (layout + ".smt2")).resolve()
        path.write_bytes(fixture(separator).encode("utf-8"))
        for version in ("2.0", "2.5", "2.6", "2.7"):
            for strict in (False, True):
                for mode in ("rebuild", "assumptions"):
                    name = f"native-{layout}-{version}-{strict}-{mode}"
                    command = [
                        solver,
                        "--quiet",
                        "--check-model",
                        "--smtlib-version=" + version,
                        "--incremental-mode=" + mode,
                    ]
                    if strict:
                        command.append("--smtlib-strict")
                    observed = observe(
                        command + [str(path)], args.out / name, ["sat", "unsat", "sat"]
                    )
                    rows.append({"profile": name, **observed})
        for reference in args.reference:
            name, binary = reference.split("=", 1)
            observed = observe(
                [str(Path(binary).resolve()), *reference_args[name], str(path)],
                args.out / f"{name}-{layout}",
                ["sat", "unsat", "sat"],
            )
            rows.append(
                {"profile": name, "reference": True, "layout": layout, **observed}
            )
    models = []
    for mode in ("rebuild", "assumptions"):
        options = argparse.Namespace(
            solver=solver,
            solver_arg=["--quiet", "--smtlib-strict", "--incremental-mode=" + mode],
            ref="unused",
            ref_arg=[],
            dolmen=str(args.dolmen.resolve()),
            timeout=10,
            dolmen_timeout=10,
            chunk_bytes=0,
        )
        outcome = scoped.validate(
            fixture(),
            args.out / f"models-{mode}",
            options,
            expected_answers=["sat", "unsat", "sat"],
        )
        models.append({"mode": mode, **outcome})
    summary = {
        "source_commit": args.source_commit,
        "slurm_job": os.environ["SLURM_JOB_ID"],
        "solver": solver_identity,
        "references": reference_identities,
        "dolmen": measurement.identity(args.dolmen),
        "fixtures": [
            {"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            for path in sorted(args.out.glob("*.smt2"))
        ],
        "rows": rows,
        "models": models,
    }
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(
        json.dumps(
            {
                "native": [r["status"] for r in rows if not r.get("reference")],
                "references": [r for r in rows if r.get("reference")],
                "models": [r["outcome"] for r in models],
            }
        )
    )
    return int(
        any(r["status"] != "ok" for r in rows if not r.get("reference"))
        or any(r["outcome"] != "pass" for r in models)
    )


if __name__ == "__main__":
    raise SystemExit(main())
