"""Recheck the public Alethe CLI on frozen originals or seeded affine contradictions."""

import argparse
import csv
import json
import os
import random
import signal
import subprocess
import time
from pathlib import Path

from compare_carcara import check
from easy_corpus import digest

DATA = Path(__file__).resolve().parents[3] / "docs/evidence/data"


def generated(index):
    rng = random.Random(20261210 + index)
    a, b = rng.sample(range(1, 200), 2)
    k = rng.randrange(1, 101)
    c = rng.randrange(-1000, 1000)
    # Positively scaled bounds have a common boundary; the strict arm excludes it.
    expr = f"(+ (* {a}.0 x) (* {b}.0 y))"
    rhs = str(c) if c >= 0 else f"(- {-c})"
    op = ">" if index % 2 else ">="
    return (
        f"(set-logic QF_LRA)(declare-const x Real)(declare-const y Real)"
        f"(assert (<= {expr} {rhs}))(assert ({op} (* {k}.0 {expr}) (* {k}.0 {rhs})))"
        "(check-sat)\n"
    )


def measured_export(command, directory, timeout):
    # wait4 reports the peak RSS for this invocation, including waited-for
    # descendants, independently of earlier exports and checker runs.
    start = time.monotonic()
    with (
        (directory / "export.out").open("wb") as stdout,
        (directory / "export.err").open("wb") as stderr,
        subprocess.Popen(
            command, stdout=stdout, stderr=stderr, start_new_session=True
        ) as proc,
    ):
        while True:
            pid, status, usage = os.wait4(proc.pid, os.WNOHANG)
            if pid:
                break
            if time.monotonic() - start >= timeout:
                os.killpg(proc.pid, signal.SIGKILL)
                _, status, usage = os.wait4(proc.pid, 0)
                proc.returncode = os.waitstatus_to_exitcode(status)
                raise subprocess.TimeoutExpired(command, timeout)
            time.sleep(0.005)
        proc.returncode = os.waitstatus_to_exitcode(status)
        elapsed = time.monotonic() - start
    result = subprocess.CompletedProcess(
        command,
        proc.returncode,
        (directory / "export.out").read_text(errors="replace"),
        (directory / "export.err").read_text(errors="replace"),
    )
    return result, {
        "export_seconds": round(elapsed, 6),
        "export_peak_kib": usage.ru_maxrss,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--corpus", type=Path)
    parser.add_argument(
        "--manifest",
        type=Path,
        help="CSV with path, sha256 and expected columns for --corpus",
    )
    parser.add_argument(
        "--measure-export",
        action="store_true",
        help="Record elapsed time and peak RSS of each export using Linux wait4",
    )
    parser.add_argument("--generated", type=int)
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=1)
    args = parser.parse_args()
    if not 0 <= args.shard < args.shards or bool(args.corpus) == bool(args.generated):
        parser.error("select either a corpus or generated cases and a valid shard")
    rows = []
    if args.manifest:
        if not args.corpus:
            parser.error("--manifest requires --corpus")
        with args.manifest.open() as stream:
            rows = [
                (r["path"], r["sha256"], r["expected"]) for r in csv.DictReader(stream)
            ]
        if not rows or any(expected not in {"sat", "unsat"} for _, _, expected in rows):
            parser.error("manifest must contain cases with SAT or UNSAT expectations")
    elif args.corpus:
        for filename, expected in (
            ("qflra-alethe-originals.csv", "unsat"),
            ("qflra-frozen-sat-models.csv", "sat"),
        ):
            with (DATA / filename).open() as stream:
                for r in csv.DictReader(stream):
                    rows.append(
                        (r["path"], r.get("source_sha256") or r["sha256"], expected)
                    )
    else:
        rows = [
            (str(i), "", "unsat" if i % 2 else "sat") for i in range(args.generated)
        ]

    failures = 0
    for i in range(args.shard, len(rows), args.shards):
        path, sha, expected = rows[i]
        out = args.out / str(i)
        out.mkdir(parents=True)
        if args.corpus:
            original = args.corpus / path
            if digest(original) != sha:
                raise ValueError(f"source digest mismatch: {path}")
        else:
            original = out / "original.smt2"
            original.write_text(generated(i))
        proof = out / "proof.alethe"
        result = {"path": path, "source_sha256": digest(original), "expected": expected}
        try:
            if not args.corpus:
                ref = subprocess.run(
                    [os.environ["Z3"], original],
                    capture_output=True,
                    check=False,
                    text=True,
                    timeout=30,
                )
                if ref.returncode or ref.stdout.strip() != expected:
                    raise ValueError(f"reference disagreement: {ref}")
            command = [os.environ["PRIMO"], "--export-alethe", proof, original]
            if args.measure_export:
                proc, metrics = measured_export(command, out, 480)
                result.update(metrics)
            else:
                proc = subprocess.run(
                    command, capture_output=True, check=False, text=True, timeout=480
                )
            passed = proc.returncode == 0 and proc.stdout.strip() == expected
            result.update(
                rc=proc.returncode,
                stdout=proc.stdout.strip(),
                stderr=proc.stderr[-1500:],
            )
            if proof.exists():
                verdict = check(
                    [
                        os.environ["CARCARA"],
                        "check",
                        "--allow-int-real-subtyping",
                        "--expand-let-bindings",
                        "--apply-function-defs",
                    ],
                    proof,
                    original,
                    out,
                    "independent",
                )
                result.update(
                    check=verdict["status"],
                    proof_sha256=digest(proof),
                    proof_bytes=proof.stat().st_size,
                )
                passed &= expected == "unsat" and verdict["status"] == "valid"
            else:
                passed &= expected == "sat"
        except (ValueError, subprocess.TimeoutExpired) as err:
            passed = False
            result["error"] = str(err)
        (out / "result.json").write_text(json.dumps(result | {"passed": passed}) + "\n")
        failures += not passed
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
