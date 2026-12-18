"""Run time <corpus>, then validate <corpus> <timing job> after the array.

Use --array=0-63 for the pilot. For the frozen 200 cases, export
PRIMO_BOUND_SET=full and use --array=0-399 --mem=10G in both stages.
For Bofill scheduling use PRIMO_BOUND_SET=bofill and --array=0-651 --mem=10G.
Repeat scheduling with PRIMO_BOUND_ORDER=1 for the reverse order in both stages.
For validation append retry job IDs in order after the original timing job.
Set PRIMO_BOUND_SWEEP=1 for the five-way cutoff comparison on full or bofill.
PRIMO_BOUND_SWEEP=small selects 1, 2 and 4 instead of 8, 16 and 50.
Each input rotates the order, then reverses it for the second repeat.
"""

import hashlib
import json
import os
import re
import resource
import socket
import subprocess
import sys
import time
from pathlib import Path

CASES = (
    "tightrhombus-273-245-0",
    "tightrhombus-273-245-1",
    "tightrhombus-273-245-2",
    "tightrhombus-273-245-3",
    "ring_2exp10_4vars_2ite_unsat",
    "ring_2exp10_4vars_3ite_unsat",
    "cut_lemma_01_010",
    "cut_lemma_01_003",
    "prime_cone_unsat_11",
    "prime_cone_unsat_12",
    "prime_cone_unsat_15",
    "convert-jpg2gif-query-1185",
    "convert-jpg2gif-query-1196",
    "convert-jpg2gif-query-1348",
    "15-7.slack",
    "prime_cone_sat_10",
)
SUITE = os.environ.get("PRIMO_BOUND_SET", "pilot")
FULL = SUITE != "pilot"
MANIFEST, LIMIT = {
    "pilot": (Path("benchmarks/lia-hybrid-20261111/selection.json"), 90),
    "full": (Path("benchmarks/qflia-defaults-20261119/timing.json"), 120),
    "bofill": (Path("benchmarks/lia-cubes-20261108/inventory.tsv"), 60),
}[SUITE]
SOLVER = Path("build-slurm-rel/primo")
SWEEP = os.environ.get("PRIMO_BOUND_SWEEP", "")
if SWEEP not in ("", "1", "small"):
    raise ValueError("Invalid cutoff sweep")
CUTOFFS = (1, 2, 4) if SWEEP == "small" else (8, 16, 50)


def scheduling_cases(path):
    return [
        {"file": name, "sha256": digest}
        for name, digest in (
            line.split("\t")
            for line in path.read_text().splitlines()
            if line.startswith("bofill-scheduling/")
        )
    ]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def measure(source, flags, expected):
    # Each invocation uses a fresh process for independent child peak RSS.
    if FULL:
        resource.setrlimit(resource.RLIMIT_AS, (8 << 30, 8 << 30))
    start = time.monotonic_ns()
    try:
        proc = subprocess.run(
            [SOLVER, *flags, source], capture_output=True, timeout=LIMIT, check=False
        )
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "wall_ns": time.monotonic_ns() - start}
    wall = time.monotonic_ns() - start
    answer = proc.stdout.decode().strip()
    if (
        FULL
        and proc.returncode == 2
        and answer in {"", '(error "std::bad_alloc")'}
        and proc.stderr.strip() == b"std::bad_alloc"
    ):
        return {
            "status": "memory",
            "wall_ns": wall,
            "peak_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
            "diagnostic": proc.stderr.decode()[-500:],
        }
    if proc.returncode or answer not in {expected, "unknown"}:
        raise RuntimeError(
            (source, flags, proc.returncode, answer, proc.stderr[-1000:])
        )
    return {
        "wall_ns": wall,
        "status": answer,
        "peak_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        "stats": {
            k: int(v)
            for k, v in re.findall(
                r"^:(\S+) (\d+)$", proc.stderr.decode(), re.MULTILINE
            )
        },
    }


def slot_directory(parents, slot):
    """Later retry arrays replace whole pairs, never just one profile."""
    for directory in reversed(parents):
        path = directory / str(slot)
        if path.is_dir():
            return path
    raise FileNotFoundError(slot)


def sweep_order(index, repeat):
    profiles = ["off", *map(str, CUTOFFS), "0"]
    start = index % len(profiles)
    order = profiles[start:] + profiles[:start]
    return order[::-1] if repeat else order


def profile_flags(profile):
    flags = ["--quiet", "--stats", "--cadical-option=seed=0"]
    if profile != "off":
        flags.append("--lia-bound-lemmas")
        if profile != "on":
            flags.append("--lia-bound-lemma-cutoff=" + profile)
    return flags


def main():
    mode, root, *args = sys.argv[1:]
    if mode == "single":
        print(json.dumps(measure(Path(root), args[1:], args[0])))
        return
    slot = int(os.environ["SLURM_ARRAY_TASK_ID"])
    job = os.environ["SLURM_ARRAY_JOB_ID"]
    if FULL:
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if SUITE == "bofill":
        entries = scheduling_cases(MANIFEST)
        if len(entries) != 652 or not 0 <= slot < len(entries):
            raise ValueError(slot)
        repeat, index = int(os.environ.get("PRIMO_BOUND_ORDER", "0")), slot
        if repeat not in (0, 1):
            raise ValueError(repeat)
        case = entries[index]
        source = Path(root) / "QF_LIA" / case["file"]
        (expected,) = re.findall(
            r"^\(set-info :status (sat|unsat)\)$", source.read_text(), re.MULTILINE
        )
        case = dict(case, expected=expected, label_source="declared")
    elif FULL:
        entries = json.loads(MANIFEST.read_text())["cases"]
        if len(entries) != 200 or not 0 <= slot < 400:
            raise ValueError(slot)
        repeat, index = divmod(slot, len(entries))
        case = entries[index]
        # Single unknown reference in the frozen manifest. Verify the declared
        # answer against the checked-in, hash-matched status input.
        if case["expected"] == "unknown":
            retained = MANIFEST.parent / "status-inputs" / "QF_LIA" / case["file"]
            if (
                sha(retained) != case["sha256"]
                or "(set-info :status unsat)" not in retained.read_text().splitlines()
            ):
                raise ValueError(case)
            case = dict(case, expected="unsat", label_source="declared")
    else:
        entries = json.loads(MANIFEST.read_text())["cases"]
        repeat, index = divmod(slot, len(CASES))
        (case,) = [
            x
            for x in entries
            if x["logic"] == "QF_LIA"
            and x["repetition"] == 0
            and not x["file"].startswith("rings/")
            and Path(x["file"]).stem == CASES[index]
        ]
    source = Path(root) / "QF_LIA" / case["file"]
    if sha(source) != case["sha256"]:
        raise ValueError(source)
    binary = sha(SOLVER)
    out = Path("results") / f"lia-links-{job}" / str(slot)
    out.mkdir(parents=True)
    order = ["off", "on"]
    if (repeat + index) % 2:
        order.reverse()
    if SWEEP:
        if not FULL:
            raise ValueError("Cutoff sweep requires full or bofill")
        order = sweep_order(index, repeat)
    for profile in order:
        flags = profile_flags(profile)
        metadata = {
            "case": case,
            "solver": binary,
            "flags": flags,
            "manifest": sha(MANIFEST),
        }
        filename = profile + ".json"
        if mode == "time":
            row = json.loads(
                subprocess.check_output(
                    [
                        sys.executable,
                        __file__,
                        "single",
                        source,
                        case["expected"],
                        *flags,
                    ]
                )
            )
            row.update(
                metadata,
                host=socket.gethostname(),
                slot=slot,
                repeat=repeat,
                order=order,
                job=job,
                profile=profile,
            )
            (out / filename).write_text(json.dumps(row) + "\n")
        elif mode == "validate":
            parent = (
                slot_directory([Path("results") / f"lia-links-{j}" for j in args], slot)
                / filename
            )
            row = json.loads(parent.read_text())
            if any(row[k] != v for k, v in metadata.items()):
                raise ValueError(parent)
            if row["status"] == "sat":
                subprocess.run(
                    [
                        sys.executable,
                        "scripts/validate_model.py",
                        "--solver",
                        SOLVER,
                        *["--solver-arg=" + arg for arg in flags],
                        "--solver-arg=--check-model",
                        "--expect-sat",
                        "--require-dolmen-pass",
                        "--dolmen-arg=--strict=false",
                        "--timeout",
                        "180" if FULL else "120",
                        "--dolmen-timeout",
                        "60" if FULL else "45",
                        "--out",
                        out / profile,
                        source,
                    ],
                    check=True,
                )
        else:
            raise ValueError(mode)


if __name__ == "__main__":
    main()
