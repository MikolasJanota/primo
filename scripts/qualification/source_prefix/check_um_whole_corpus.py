"""Replay hash-pinned default Alethe files against the frozen original challenges."""

import argparse
import csv
import os
import re
import subprocess
import tempfile
from pathlib import Path

from check_um_alethe_headers import digest, rows


def check(um, challenge, proof, directory, timeout):
    solution = directory / "solution"
    solution.unlink(missing_ok=True)
    diagnostic = ""
    producer = kernel = None
    trace = ""
    try:
        run = subprocess.run(
            [
                um / "smt/prove-lra",
                challenge,
                proof,
                solution,
                "--alethe",
                "--cadical",
                "/nonexistent",
            ],
            env=os.environ | {"MICROMATH_ALETHE_TRACE": "1"},
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        trace = run.stderr
        producer = run.returncode
        diagnostic = (run.stderr.strip().splitlines() or [""])[-1].replace(
            str(proof), "proof.alethe"
        )
        if producer:
            resource = producer in (-9, -24) or any(
                t in diagnostic.lower()
                for t in ("out of memory", "cannot allocate", "allocation failure")
            )
            result = (
                "resource"
                if resource
                else "reader-rejection"
                if producer == 1
                else "prover-error"
            )
        else:
            run = subprocess.run(
                [um / "check-solution", challenge, solution],
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
            kernel = run.returncode
            diagnostic = (run.stdout + run.stderr).strip()
            result = (
                "kernel-proven"
                if kernel == 0 and diagnostic == "challenge proven"
                else "kernel-error"
            )
    except subprocess.TimeoutExpired as exc:
        if producer is None:
            trace = (exc.stderr or b"").decode(errors="replace")
        result = "resource"
        diagnostic = ("producer" if producer is None else "kernel") + " timeout"
    failing_id = ""
    if result != "kernel-proven" and kernel is None:
        for line in reversed(trace.splitlines()):
            if line.startswith("Alethe command "):
                _, _, number, failing_id = line.split(maxsplit=3)
                if not re.search(r"proof\.alethe:\d+:", diagnostic):
                    diagnostic = f"proof.alethe:{number}: step {failing_id}: {diagnostic}"
                break
    construct = ""
    match = re.search(r"proof\.alethe:(\d+):", diagnostic)
    if match:
        with proof.open() as stream:
            line = next(s for n, s in enumerate(stream, 1) if n == int(match[1]))
        rule = re.search(r":rule\s+([^()\s]+)", line)
        construct = rule[1] if rule else line.strip().split()[0].lstrip("(")
    return result, construct, producer, kernel, failing_id, diagnostic


def first_inference(proof):
    # The frozen emitter writes one command per line. This inventory describes
    # written steps even when the checker stopped earlier at an assumption.
    with proof.open() as stream:
        for line in stream:
            if line.startswith("(step "):
                rule = re.search(r":rule\s+([^()\s]+)", line)
                if rule:
                    return rule[1]
            if line.startswith("(anchor "):
                return "anchor"
    raise ValueError(f"missing inference in {proof}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("defaults", "kernels", "proofs", "challenges", "um", "output"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--shards", type=int, default=1)
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()
    defaults, kernels = rows(args.defaults), rows(args.kernels)
    if {i for i, r in defaults.items() if r["verdict"] == "valid"} != kernels.keys():
        raise ValueError("frozen cohorts differ")
    if not 0 <= args.shard < args.shards:
        parser.error("invalid shard")
    with tempfile.TemporaryDirectory() as work, args.output.open("x") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            (
                "index",
                "path",
                "source_sha256",
                "alethe_sha256",
                "challenge_sha256",
                "first_written_inference",
                "result",
                "construct",
                "producer_exit",
                "kernel_exit",
                "failing_or_last_step",
                "diagnostic",
            )
        )
        for i, k in sorted(kernels.items()):
            if i % args.shards != args.shard:
                continue
            proof = args.proofs / str(i) / "proof.alethe"
            challenge = args.challenges / f"{i:04d}" / "challenge"
            ph, ch = digest(proof), digest(challenge)
            if (
                ph != defaults[i]["proof_sha256"]
                or ch != k["challenge_sha256"]
                or k["sha256"] != defaults[i]["source_sha256"]
            ):
                raise ValueError(f"frozen digest mismatch for {i}")
            writer.writerow(
                (
                    i,
                    k["path"],
                    k["sha256"],
                    ph,
                    ch,
                    first_inference(proof),
                    *check(args.um, challenge, proof, Path(work), args.timeout),
                )
            )
            out.flush()


if __name__ == "__main__":
    main()
