"""Reproduce the 315 previously verified original inputs on one qualified build."""

import csv
import json
import os
from collections import Counter
from pathlib import Path

from easy_corpus import answer, digest, run_stage, save


def confirm(row, directory, source, solver, um):
    """Reuse the successful proof route given in the committed per-input ledger."""
    routes = ("v24_default", "native", "native_definitions", "extended", "earlier_off")
    route = next(key for key in routes if row[key + "_result"] == "verified")
    result = {key: row[key] for key in ("index", "path", "sha256")}
    result["route"] = route
    cli = [solver, "--quiet"]
    native = route in ("native", "native_definitions")
    if native or route == "earlier_off":
        cli.append("--preprocessing-mode=off")
    challenge = directory / "challenge"
    proof = directory / "proof"
    prefix = directory / "prefix"
    prepared = directory / "prepared"
    steps = []
    if not native or route == "native_definitions":
        steps.append(("prefix", [*cli, "--export-source-prefix", prefix, source]))
    if native:
        steps.append(("sidecar", [*cli, "--export-alethe-fragment", prepared, source]))
    steps.append(
        (
            "challenge",
            [
                um / "smt/build-lra-challenge",
                os.environ["PRIMO_PREFIX_AXIOMS"],
                source,
                challenge,
            ],
        )
    )
    prover = [
        um / "smt/prove-lra",
        challenge,
        directory / "prepared.alethe" if native else prefix,
        proof,
        "--alethe" if native else "--source-prefix",
        "--cadical",
        os.environ["PRIMO_SAT_SOLVER"],
    ]
    if route == "native_definitions":
        prover.extend(["--real-definitions", directory / "defs"])
    steps.extend(
        [("prove", prover), ("kernel", [um / "check-solution", challenge, proof])]
    )
    for name, args in steps:
        result[name] = run_stage(directory, name, args, 120 if name == "prove" else 30)
        log = directory / (name + ".log")
        if result[name]["status"] != "ok":
            result["result"] = name + "_" + result[name]["status"]
            return result
        if name in ("prefix", "sidecar") and answer(log) != "unsat":
            result["result"] = name + "_" + answer(log)
            return result
        if name == "prefix" and route == "native_definitions":
            lines = [
                line.strip()
                for line in prefix.read_text().splitlines()
                if line.lstrip().startswith("(:define-real ")
            ]
            (directory / "defs").write_text("".join(line + "\n" for line in lines))
        if name == "kernel" and "challenge proven" not in log.read_text().splitlines():
            result["result"] = "missing_kernel_verdict"
            return result
    result.update(
        result="verified",
        proof_sha256=digest(proof),
        challenge_sha256=digest(challenge),
    )
    return result


def main():
    job = os.environ["SLURM_ARRAY_JOB_ID"]
    task = int(os.environ["SLURM_ARRAY_TASK_ID"])
    manifest = json.loads(Path(os.environ["PRIMO_COHORT"]).read_text())
    root = Path(os.environ["PRIMO_CORPUS"])
    solver = Path("build-slurm-rel/primo").resolve()
    um = Path(os.environ["PRIMO_PREFIX_UM"])
    ledger = Path("docs/evidence/data/qflra-original-proof-coverage.csv")
    with ledger.open() as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != len(manifest):
        raise ValueError(
            "the coverage ledger and the frozen manifest must contain the same cohort"
        )
    totals = Counter()
    for i, (row, ref) in enumerate(zip(rows, manifest, strict=True)):
        if int(row["index"]) != i or any(row[k] != ref[k] for k in ("path", "sha256")):
            raise ValueError(f"mismatched frozen input {i}")
        if i % 20 != task or row["verified"] != "1":
            continue
        source = root / row["path"]
        if digest(source) != row["sha256"]:
            raise ValueError(source)
        directory = (
            Path("results") / ("confirmed-originals-" + job) / f"{i:04}"
        ).resolve()
        directory.mkdir(parents=True)
        result = confirm(row, directory, source, solver, um)
        save(directory / "result.json", result)
        totals[result["result"]] += 1
    print(dict(totals))


if __name__ == "__main__":
    main()
