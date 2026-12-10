#!/usr/bin/env python3
"""Compare Primo formats and replay complete QF_LIA challenges under a 5 GiB limit."""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from check_lia_certificate import validate
from check_lra_certificate import parse, require, spelling
from micromath_stress import digest


def opposite(lit):
    return lit[1] if isinstance(lit, list) and lit[0] == "not" else ["not", lit]


def match(statement, proof, native):
    commands = parse("(" + statement.read_text() + "\n)")
    assertions = [c[1] for c in commands if c[0] == "assert"]
    expected = []
    for _, *lits in native[4][1:]:
        expected.append(
            "false" if not lits else lits[0] if len(lits) == 1 else ["or", *lits]
        )
    require(assertions == expected, "prepared input clause mismatch")
    require(
        [c for c in commands if c[0] == "declare-fun"] == native[3][1:],
        "signature mismatch",
    )
    expected = [[opposite(p[1]) for p in record[1][1:]] for record in native[5][1:]]
    lemmas = []
    for line in proof.open():
        if re.match(r"^\(step lemma\.\d+ ", line):
            cmd = parse(line)
            require(cmd[1] == f"lemma.{len(lemmas)}", "final step order")
            lemmas.append(cmd[2][1:])
    require(lemmas == expected, "retained signed theory clause mismatch")
    return assertions, lemmas


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("solver", "um", "cadical", "carcara", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--medium", type=Path, action="append", default=[])
    parser.add_argument("--timeout", type=int, default=240)
    args = parser.parse_args()
    require(os.environ.get("SLURM_JOB_ID"), "qualification requires SLURM")
    args.out.mkdir(parents=True, exist_ok=False)
    report = {
        "job": os.environ["SLURM_JOB_ID"],
        "address_bytes": 5 * 1024**3,
        "timeout_per_stage": args.timeout,
        "rows": [],
        "binaries": {
            str(p): digest(p)
            for p in (
                args.solver,
                args.um / "smt/prove-lia",
                args.um / "check-solution",
                args.um / "smt/build-lia-challenge",
                args.cadical,
                args.carcara,
            )
        },
    }

    def save():
        (args.out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")

    def run(folder, stage, command, *, code=0, marker=None):
        rss = folder / (stage + ".rss")
        meter = Path(__file__).parent / "qualification/shared_assignment/record_rss.py"
        started = time.monotonic()
        log = folder / (stage + ".log")
        with log.open("w") as stream:
            proc = subprocess.run(
                [
                    "prlimit",
                    "--as=5368709120",
                    "--",
                    "timeout",
                    "-k",
                    "2",
                    str(args.timeout),
                    sys.executable,
                    meter,
                    rss,
                    *command,
                ],
                stdout=stream,
                stderr=subprocess.STDOUT,
                check=False,
            )
        output = log.read_text()
        ok = proc.returncode != 0 if code is None else proc.returncode == code
        require(
            ok and (marker is None or marker in output),
            f"{stage}: exit {proc.returncode}, expected {code}, {marker!r}; {output[-1800:]}",
        )
        return {
            "seconds": time.monotonic() - started,
            "peak_rss_kib": int(rss.read_text().strip().split("=")[1]),
            "exit": proc.returncode,
        }

    axioms = args.out / "axioms.umd"
    run(
        args.out, "axioms", [args.um / "build-axioms", "--fragment", "finitary", axioms]
    )
    fixtures = Path(__file__).resolve().parents[1] / "docs/examples/alethe"
    for source in [
        fixtures / (name + ".smt2")
        for name in ("parity", "branching", "boolean-only", "late-split")
    ] + args.medium:
        folder = args.out / source.stem
        folder.mkdir()
        row = {"file": source.name, "input_sha256": digest(source), "stages": {}}
        report["rows"].append(row)
        save()
        native, smt = folder / "native.sexp", folder / "prepared.smt2"
        proof = folder / "prepared.smt2.alethe"
        extra = []
        if source.stem == "late-split":
            extra = [
                "--stats",
                "--lia-branching=hybrid",
                "--lia-private-branch-factor=0",
                "--lia-patch-limit=0",
                "--lia-gomory-cut-limit=0",
                "--lia-cube=off",
                "--no-lia-round-integer-bounds",
                "--no-lia-primitive-int-rows",
            ]
        for fmt, target in (("cnf", native), ("alethe", smt)):
            row["stages"]["export-" + fmt] = run(
                folder,
                "export-" + fmt,
                [
                    args.solver,
                    *extra,
                    "--quiet",
                    "--preprocessing-mode=off",
                    "--export-cnf-reduction=core",
                    "--export-cnf" if fmt == "cnf" else "--export-alethe-fragment",
                    target,
                    source,
                ],
                marker="unsat",
            )
        doc = parse(native.read_text())
        assertions, lemmas = match(smt, proof, native=doc)
        row.update(
            clauses=len(assertions),
            lemmas=len(lemmas),
            v3_bytes=native.stat().st_size,
            statement_bytes=smt.stat().st_size,
            alethe_bytes=proof.stat().st_size,
            statement_sha256=digest(smt),
            sidecar_sha256=digest(proof),
            native_sha256=digest(native),
        )
        challenge = folder / "challenge.umd"
        run(
            folder,
            "challenge",
            [args.um / "smt/build-lia-challenge", axioms, smt, challenge],
        )
        for route, cert in (("v3", native), ("alethe", proof)):
            solution = folder / (route + ".ump")
            row["stages"]["prove-" + route] = run(
                folder,
                "prove-" + route,
                [
                    args.um / "smt/prove-lia",
                    challenge,
                    cert,
                    solution,
                    "--raw",
                    "--cadical",
                    args.cadical,
                    *(["--alethe"] if route == "alethe" else []),
                ],
            )
            row["stages"]["kernel-" + route] = run(
                folder,
                "kernel-" + route,
                [args.um / "check-solution", challenge, solution],
                marker="challenge proven",
            )
            row[route + "_proof_bytes"] = solution.stat().st_size
            solution.unlink()
            save()
        if source.stem == "parity":
            fragment = proof.read_text()
            require(
                fragment.count(":args (1.0 2.0)") == 2 and len(lemmas) == 1,
                "parity rounding",
            )
            complete = folder / "complete.alethe"
            complete.write_text(
                "".join(
                    f"(assume i{i} {spelling(a)})\n" for i, a in enumerate(assertions)
                )
                + fragment
                + "(step end (cl) :rule resolution :premises (lemma.0 "
                + " ".join(f"i{assertions.index(opposite(lit))}" for lit in lemmas[0])
                + "))\n"
            )
            run(
                folder,
                "carcara",
                [args.carcara, "check", complete, smt],
                marker="valid\n",
            )
            controls = {
                "weight": (
                    fragment.replace(":args (1.0 2.0)", ":args (3.0 2.0)", 1),
                    "step lemma.0.s0.imp",
                ),
                "reference": (
                    fragment.replace(".s0.imp lemma.0.p", ".s0.imp lemma.99.p", 1),
                    "step lemma.0.s0",
                ),
                "polarity": (
                    fragment.replace(
                        "(step lemma.0 (cl " + spelling(lemmas[0][0]),
                        "(step lemma.0 (cl " + spelling(opposite(lemmas[0][0])),
                    ),
                    "step lemma.0:",
                ),
            }
            for label, (bad, expected) in controls.items():
                require(bad != fragment, "control did not mutate the proof")
                path = folder / (label + ".alethe")
                path.write_text(bad)
                run(
                    folder,
                    label,
                    [
                        args.um / "smt/prove-lia",
                        challenge,
                        path,
                        folder / "bad.ump",
                        "--alethe",
                    ],
                    code=1,
                    marker=expected,
                )
            row["controls_rejected"] = list(controls)
        elif source.stem == "branching":
            require(len(lemmas) >= 2, "branching fixture needs two retained clauses")
            require(
                re.search(
                    r"[1-9]\d*/\d+ theory conflicts",
                    (folder / "prove-alethe.log").read_text(),
                ),
                "LRAT did not use theory",
            )
            for label, records in (
                ("without-theory", []),
                ("without-first", doc[5][2:]),
            ):
                stripped = copy.copy(doc)
                stripped[5] = ["conflicts", *records]
                stats, clauses = validate(stripped)
                cnf = folder / (label + ".cnf")
                cnf.write_text(
                    f"p cnf {stats['variables']} {len(clauses)}\n"
                    + "".join(" ".join(map(str, c)) + " 0\n" for c in clauses)
                )
                run(folder, label, [args.cadical, cnf], code=10, marker="s SATISFIABLE")
            row["abstraction_sat"] = ["without-theory", "without-first"]
        elif source.stem == "late-split":
            stats = (folder / "export-alethe.log").read_text()
            for key in ("unique-atoms", "choice-conflicts"):
                value = re.search(
                    rf"^:lia\.branching\.{key} ([1-9]\d*)$", stats, re.MULTILINE
                )
                require(value, f"late-split regression missing {key}")
                row[key] = int(value[1])
            split = ["<=", "y", "0"]
            require(
                any(split in clause for clause in lemmas)
                and any(["not", split] in clause for clause in lemmas),
                "late comparison did not appear on both sides of the retained proof",
            )
            require(
                "(<= y 0)" not in smt.read_text(),
                "temporary choice escaped into statement",
            )
        elif source.stem == "boolean-only":
            require(
                not lemmas and proof.stat().st_size == 0, "nonempty Boolean sidecar"
            )
        row["status"] = "verified"
        save()


if __name__ == "__main__":
    main()
