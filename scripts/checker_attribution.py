#!/usr/bin/env python3
"""Attribute arithmetic checker costs to immutable certificate byte ranges.

Three streamed runs: qualified control, observed producer, observed kernel.
All streams must have identical hashes and independently accepted conclusions.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import signal
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from arithmetic_certificate_index import index_certificate
from micromath_stress import digest, invoke, write_json
from profile_checker_medium import TIME_FORMAT, time_metrics, verified_build
from replay_checker_handoff import CADICAL_SHA256, pipeline_status, tail
from replay_remaining_checker_failures import checked_copy

FIELDS = (
    "id",
    "parent",
    "conflict",
    "item",
    "phase",
    "start",
    "end",
    "producer_cpu_ns",
    "producer_wall_ns",
    "exclusive_steps",
    "producer_exclusive_cpu_ns",
    "expression",
)
PIPE = r"""
set -uo pipefail
export TIME="$8"
prlimit --as=3221225472 --fsize=268435456 -- \
 "$7" -o "$6/producer.time" "$1" "$2" "$3" - --raw --cadical "$4" 2> "$6/producer.err" |
 "${10}" "$9" "$6/proof.json" |
prlimit --as=3221225472 --fsize=268435456 -- \
 "$7" -o "$6/kernel.time" "$5" "$2" - > "$6/kernel.out" 2> "$6/kernel.err"
codes=("${PIPESTATUS[@]}")
printf '%s %s %s\n' "${codes[0]}" "${codes[1]}" "${codes[2]}" > "$6/exit-status.txt"
if (( codes[0] || codes[1] || codes[2] )); then exit 1; fi
grep -Fxq 'challenge proven' "$6/kernel.out"
! grep -Fxq 'Inconsistency proven!' "$6/kernel.out"
"""


def scopes(path):
    with path.open() as stream:
        result = []
        for row in csv.DictReader(stream, fieldnames=FIELDS):
            result.append(
                {
                    key: value if key == "phase" else int(value)
                    for key, value in row.items()
                }
            )
    ids = {r["id"]: r for r in result}
    if len(ids) != len(result) or not result:
        raise ValueError("empty or duplicate scope IDs")
    children = defaultdict(list)
    for row in result:
        if (
            row["start"] > row["end"]
            or row["producer_cpu_ns"] < 0
            or row["producer_wall_ns"] < 0
        ):
            raise ValueError("invalid scope measurements")
        parent = row["parent"]
        if parent:
            if parent not in ids or parent >= row["id"]:
                raise ValueError("missing parent or cyclic scope")
            outer = ids[parent]
            if (
                not outer["start"] <= row["start"] <= row["end"] <= outer["end"]
                or outer["conflict"] != row["conflict"]
            ):
                raise ValueError("scope not contained in parent")
            children[parent].append(row)
        elif row["phase"] not in ("conflict-lra", "conflict-lia"):
            raise ValueError("unexpected root scope")
    for row in result:
        direct = sorted(children[row["id"]], key=lambda r: r["id"])
        for left, right in zip(direct, direct[1:]):  # noqa: RUF007 -- compute nodes use Python 3.9
            if left["end"] > right["start"]:
                raise ValueError("overlapping sibling scopes")
        if row["exclusive_steps"] != row["end"] - row["start"] - sum(
            c["end"] - c["start"] for c in direct
        ):
            raise ValueError("step accounting does not partition")
        if row["producer_exclusive_cpu_ns"] != row["producer_cpu_ns"] - sum(
            c["producer_cpu_ns"] for c in direct
        ):
            raise ValueError("CPU accounting does not partition")
    roots = sorted((r for r in result if not r["parent"]), key=lambda r: r["id"])
    for left, right in zip(roots, roots[1:]):  # noqa: RUF007 -- compute nodes use Python 3.9
        if left["end"] > right["start"]:
            raise ValueError("overlapping root scopes")
    return result, children


def kernel_points(path, required):
    points = {}
    with path.open() as stream:
        previous = -1
        cpu, wall = -1, -1
        for row in csv.reader(stream):
            step, current_cpu, current_wall = map(int, row)
            if step <= previous or current_cpu < cpu or current_wall < wall:
                raise ValueError("kernel clocks or boundaries not monotone")
            points[step] = current_cpu, current_wall
            previous, cpu, wall = step, current_cpu, current_wall
    if set(points) != set(required):
        raise ValueError("kernel did not measure the requested complete boundary set")
    return points


def join_costs(rows, children, points, inputs):
    records = {r["index"]: r for r in inputs}
    for row in rows:
        record = records[row["conflict"]]
        if row["phase"] in ("cut", "premise"):
            limit = len(record["cuts"]) if row["phase"] == "cut" else record["premises"]
            if not 0 <= row["item"] < limit:
                raise ValueError("scope input index out of bounds")
        start_cpu, start_wall = points[row["start"]]
        end_cpu, end_wall = points[row["end"]]
        row["kernel_cpu_ns"] = end_cpu - start_cpu
        row["kernel_wall_ns"] = end_wall - start_wall
    for row in rows:
        row["kernel_exclusive_cpu_ns"] = row["kernel_cpu_ns"] - sum(
            c["kernel_cpu_ns"] for c in children[row["id"]]
        )
        if row["kernel_exclusive_cpu_ns"] < 0:
            raise ValueError("negative exclusive kernel CPU")
    return rows


def summarize(rows, total_steps, points, inputs):
    roots = [r for r in rows if not r["parent"]]
    cuts = [r for r in rows if r["phase"] == "cut"]
    phases = defaultdict(
        lambda: {"calls": 0, "steps": 0, "producer_cpu_ns": 0, "kernel_cpu_ns": 0}
    )
    for row in rows:
        phase = phases[row["phase"]]
        phase["calls"] += 1
        phase["steps"] += row["exclusive_steps"]
        phase["producer_cpu_ns"] += row["producer_exclusive_cpu_ns"]
        phase["kernel_cpu_ns"] += row["kernel_exclusive_cpu_ns"]
    covered = sum(r["end"] - r["start"] for r in roots)
    if covered > total_steps or sum(p["steps"] for p in phases.values()) != covered:
        raise ValueError("attribution failed to partition proof steps")
    records = {r["index"]: r for r in inputs}

    def annotated(row):
        result = dict(row)
        record = records[row["conflict"]]
        result["source"] = {
            key: record[key]
            for key in ("index", "start", "end", "sha256", "premises", "shape")
        }
        if row["phase"] == "cut":
            result["source"]["cut"] = record["cuts"][row["item"]]
        return result

    ranks = {}
    for name, candidates in (("conflicts", roots), ("cuts", cuts)):
        ranks[name] = {}
        for metric in ("producer_cpu_ns", "kernel_cpu_ns"):
            ordered = sorted(candidates, key=lambda r: r[metric], reverse=True)
            total = sum(r[metric] for r in candidates)
            ranks[name][metric] = {
                "total": total,
                "top10_share": sum(r[metric] for r in ordered[:10]) / total
                if total
                else 0,
                "rows": [annotated(r) for r in ordered[:20]],
            }
    return {
        "covered_steps": covered,
        "unattributed_steps": total_steps - covered,
        "kernel_replay_cpu_ns": points[total_steps][0] - points[0][0],
        "producer_conflict_cpu_ns": sum(r["producer_cpu_ns"] for r in roots),
        "kernel_conflict_cpu_ns": sum(r["kernel_cpu_ns"] for r in roots),
        "proved_conflicts": len(roots),
        "proved_cuts": len(cuts),
        "exclusive_phases": dict(phases),
        "rankings": ranks,
    }


def trace_build(checker, build, revision):
    if (
        subprocess.check_output(
            ["git", "-C", str(checker), "rev-parse", "HEAD"], text=True
        ).strip()
        != revision
    ):
        raise ValueError("trace checkout revision changed")
    patch = json.loads((build / "patch.json").read_text())
    changed = set(
        subprocess.check_output(
            ["git", "-C", str(checker), "diff", "--name-only"], text=True
        ).splitlines()
    )
    if changed != set(patch):
        raise ValueError("unexpected trace checkout edits")
    for name, record in patch.items():
        if digest(checker / name) != record["after_sha256"]:
            raise ValueError("measurement hooks changed")
    hashes = {}
    for line in (build / "binaries.sha256").read_text().splitlines():
        value, name = line.split(maxsplit=1)
        if (
            name not in ("smt/prove-lra", "smt/prove-lia", "check-solution")
            or digest(checker / name) != value
        ):
            raise ValueError("trace binary changed")
        hashes[name] = value
    if len(hashes) != 3:
        raise ValueError("incomplete trace build")
    return hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in (
        "selection",
        "saved",
        "checker",
        "build-report",
        "trace-checker",
        "trace-build",
        "cadical",
        "time-tool",
        "out",
    ):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--index", type=int, required=True)
    parser.add_argument("--checker-git", required=True)
    parser.add_argument("--workflow-git", required=True)
    args = parser.parse_args()
    if not os.environ.get("SLURM_JOB_ID"):
        parser.error("SLURM allocation required")
    for key in (
        "selection",
        "saved",
        "checker",
        "build_report",
        "trace_checker",
        "trace_build",
        "cadical",
        "time_tool",
        "out",
    ):
        setattr(args, key, getattr(args, key).resolve())
    case = json.loads(args.selection.read_text())["rows"][args.index]
    relative = Path(case["primary_case"])
    if (
        relative.is_absolute()
        or ".." in relative.parts
        or case["logic"] not in ("QF_LRA", "QF_LIA")
    ):
        raise ValueError("unsafe arithmetic selection")
    source = args.saved / relative
    for file, key in (
        ("native.sexp", "native"),
        ("input.smt2", "input"),
        ("exported-cnf.smt2", "statement"),
    ):
        if digest(source / file) != case[key + "_sha256"]:
            raise ValueError("saved input changed")
    if digest(args.cadical) != CADICAL_SHA256:
        raise ValueError("SAT executable changed")
    checker_hashes = verified_build(args.checker, args.build_report, args.checker_git)
    trace_hashes = trace_build(args.trace_checker, args.trace_build, args.checker_git)
    args.out.mkdir(parents=True, exist_ok=False)
    report = {
        "status": "started",
        "finished": False,
        "case": case,
        "index": args.index,
        "workflow_git": args.workflow_git,
        "checker_git": args.checker_git,
        "checker_sha256": checker_hashes,
        "trace_sha256": trace_hashes,
        "selection_sha256": digest(args.selection),
        "workflow_sha256": {
            p.name: digest(p)
            for p in Path(__file__).parent.iterdir()
            if p.suffix in (".py", ".cpp", ".sbatch")
        },
        "job_id": os.environ["SLURM_JOB_ID"],
        "stages": {},
    }

    def checkpoint():
        write_json(args.out / "summary.json", report)

    def interrupted(_signal, _frame):
        raise InterruptedError("attribution cancelled")

    for caught in (signal.SIGTERM, signal.SIGINT):
        signal.signal(caught, interrupted)
    checkpoint()
    try:
        native = source / "native.sexp"
        certificate = native
        if case["logic"] == "QF_LIA":
            certificate = source / "micromath-v2.sexp"
            if not certificate.exists():
                from replay_checker_medium import integer_envelope

                certificate = args.out / "micromath-v2.sexp"
                integer_envelope(native, certificate)
            report["compatibility_sha256"] = checked_copy(native, certificate)
        theory = "lia" if case["logic"] == "QF_LIA" else "lra"
        inputs = list(index_certificate(native))
        with (args.out / "certificate-index.jsonl").open("x") as output:
            for row in inputs:
                output.write(json.dumps(row) + "\n")
        report["indexed_conflicts"] = len(inputs)
        axioms, challenge = args.out / "axioms.umd", args.out / "challenge.umd"
        for name, command, seconds in (
            (
                "axioms",
                [args.checker / "build-axioms", "--fragment", "finitary", axioms],
                30,
            ),
            (
                "challenge",
                [
                    args.checker / f"smt/build-{theory}-challenge",
                    axioms,
                    source / "exported-cnf.smt2",
                    challenge,
                ],
                60,
            ),
        ):
            result = invoke(
                [
                    "prlimit",
                    "--as=3221225472",
                    "--fsize=268435456",
                    "--",
                    *map(str, command),
                ],
                args.out,
                args.out / name,
                seconds,
            )
            report[name] = result
            checkpoint()
            if result["state"] != "ok":
                raise ValueError(name + " construction failed")
        proof_reference, expected_steps = None, None
        observed_scopes = None
        points = args.out / "boundaries.txt"
        for label, producer, kernel in (
            ("control", args.checker, args.checker),
            ("producer-trace", args.trace_checker, args.checker),
            ("kernel-trace", args.checker, args.trace_checker),
        ):
            target = args.out / label
            target.mkdir()
            trace_path = target / "trace.csv"
            result = {"status": "started"}
            report["stages"][label] = result
            checkpoint()
            command = [
                "env",
                f"MM_TRACE_OUT={trace_path}",
                f"MM_TRACE_POINTS={points}",
                "bash",
                "-c",
                PIPE,
                "attribute-checker",
                str(producer / f"smt/prove-{theory}"),
                str(challenge),
                str(certificate),
                str(args.cadical),
                str(kernel / "check-solution"),
                str(target),
                str(args.time_tool),
                TIME_FORMAT,
                str(Path(__file__).with_name("stream_proof_digest.py")),
                sys.executable,
            ]
            result["pipeline"] = invoke(command, target, target / "pipeline", 300)
            codes = [int(x) for x in tail(target / "exit-status.txt").split()]
            result["exit_codes"] = codes
            result["kernel_result"] = tail(target / "kernel.out")
            normalized_codes = (
                [codes[0], codes[2]] if len(codes) == 3 and codes[1] == 0 else []
            )
            result["status"] = pipeline_status(
                result["pipeline"], normalized_codes, result["kernel_result"]
            )
            checkpoint()
            if result["status"] != "verified":
                raise ValueError(label + " proof pipeline failed")
            result["time"] = {
                process: time_metrics(target / f"{process}.time")
                for process in ("producer", "kernel")
            }
            result["proof"] = json.loads((target / "proof.json").read_text())
            diagnostic = tail(target / "producer.err")
            match = re.search(
                r"Proof: (\d+) exported / (\d+) generated steps", diagnostic
            )
            if not match or match[1] != match[2]:
                raise ValueError("expected a complete raw proof")
            result["steps"] = int(match[1])
            if label == "control":
                proof_reference, expected_steps = result["proof"], result["steps"]
            elif (
                result["proof"] != proof_reference or result["steps"] != expected_steps
            ):
                raise ValueError("instrumentation changed the proof stream")
            if label == "producer-trace":
                observed_scopes, children = scopes(trace_path)
                boundaries = {
                    0,
                    expected_steps,
                    *(r[k] for r in observed_scopes for k in ("start", "end")),
                }
                if min(boundaries) != 0 or max(boundaries) != expected_steps:
                    raise ValueError("scope outside raw proof")
                points.write_text("".join(f"{n}\n" for n in sorted(boundaries)))
            if label == "kernel-trace":
                measured = kernel_points(trace_path, boundaries)
                rows = join_costs(observed_scopes, children, measured, inputs)
                with (args.out / "attribution.jsonl").open("x") as output:
                    for row in rows:
                        output.write(json.dumps(row) + "\n")
                report["attribution"] = summarize(
                    rows, expected_steps, measured, inputs
                )
            checkpoint()
        report.update(status="attributed", finished=True)
        checkpoint()
    except BaseException as error:
        report.update(status="workflow_error", error=str(error))
        checkpoint()
        raise


if __name__ == "__main__":
    main()
