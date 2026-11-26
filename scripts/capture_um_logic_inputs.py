#!/usr/bin/env python3
"""Capture four NEC diagnostic inputs and validate their unchanged integer witnesses.

The compact duplicate envelope omits only the CNF body. uM trusts the separate
saved challenge and explicitly ignores this duplicated body. It is not a
standalone certificate of the native CNF. The complete original is kept gzipped.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import subprocess
from pathlib import Path

from check_lia_certificate import validate
from check_lra_certificate import parse
from micromath_stress import digest
from stream_arithmetic_certificate import limited


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("selection", "fallback", "saved", "original", "solver", "out"):
        parser.add_argument("--" + flag, type=Path, required=True)
    parser.add_argument("--index", type=int, required=True)
    args = parser.parse_args()
    if not os.environ.get("SLURM_JOB_ID"):
        parser.error("diagnostic captures require SLURM")
    case = json.loads(args.selection.read_text())["cases"][args.index]
    row = json.loads(args.fallback.read_text())["rows"][case["fallback_index"]]
    source = (
        args.saved
        / row["logic"]
        / f"shard-{row['shard']}"
        / "run"
        / f"{row['index']:03d}"
        / "input.smt2"
    )
    if digest(source) != case["input_sha256"]:
        raise ValueError("frozen input differs")
    args.out.mkdir(parents=True, exist_ok=False)
    read_fd, write_fd = os.pipe()
    command = limited(
        [
            args.solver,
            "--quiet",
            "--stats",
            "--export-cnf",
            f"/dev/fd/{write_fd}",
            "--export-cnf-reduction=core",
            source,
        ]
    )
    raw_hash, mapped_hash = hashlib.sha256(), hashlib.sha256()
    raw_bytes = clauses = 0
    section = "prefix"
    report = {
        "case": case,
        "job_id": os.environ["SLURM_JOB_ID"],
        "native_sha256": digest(args.solver),
        "command": command,
        "finished": False,
    }
    with (
        (args.out / "native.out").open("wb") as output,
        (args.out / "native.err").open("wb") as error,
    ):
        child = subprocess.Popen(
            command, pass_fds=(write_fd,), stdout=output, stderr=error
        )
        os.close(write_fd)
        try:
            with (
                os.fdopen(read_fd, "rb") as incoming,
                gzip.GzipFile(args.out / "native.sexp.gz", "wb", mtime=0) as archive,
                (args.out / "compact-v3.sexp").open("wb") as compact,
            ):
                for line in incoming:
                    archive.write(line)
                    raw_hash.update(line)
                    mapped_hash.update(
                        line.replace(b"(version 3)", b"(version 2)", 1)
                        if raw_bytes < 64
                        else line
                    )
                    raw_bytes += len(line)
                    if section == "prefix" and line.strip() == b"(cnf":
                        compact.write(b"  (cnf)\n")
                        section = "cnf"
                    elif section == "cnf":
                        if line.strip() == b"(conflicts":
                            compact.write(line)
                            section = "conflicts"
                        elif line.lstrip().startswith(b"(clause"):
                            clauses += 1
                        elif line.strip() != b")":
                            raise ValueError("unexpected native CNF line layout")
                    else:
                        compact.write(line)
        except BaseException:
            if child.poll() is None:
                child.kill()
            child.wait()
            raise
        else:
            # Closing the export pipe can precede the final answer/statistics.
            # Let the successful writer finish before checking its status.
            child.wait()
    if child.returncode or section != "conflicts":
        raise ValueError("native export failed or certificate sections missing")
    original = json.loads(args.original.read_text())
    if mapped_hash.hexdigest() != original["certificate_sha256"]:
        raise ValueError("regenerated certificate differs from failing run")
    text = (args.out / "compact-v3.sexp").read_text()
    root = parse(text)
    validation, _ = validate(root)
    (args.out / "um-certificate.sexp").write_text(
        text.replace("(version 3)", "(version 2)", 1)
    )
    report.update(
        finished=True,
        raw_certificate_sha256=raw_hash.hexdigest(),
        mapped_certificate_sha256=mapped_hash.hexdigest(),
        matches_original=True,
        raw_certificate_bytes=raw_bytes,
        omitted_duplicate_clauses=clauses,
        validation=validation,
        compact_sha256=digest(args.out / "um-certificate.sexp"),
        compact_bytes=(args.out / "um-certificate.sexp").stat().st_size,
    )
    (args.out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
