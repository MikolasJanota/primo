"""Replay a Primo arithmetic sidecar against uM's original Boolean CNF."""

import argparse
import json
import os
import sys
from pathlib import Path

from easy_corpus import answer, digest, run_stage, save


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode", choices=("raw", "source-only", "definitions"), default="raw"
    )
    parser.add_argument(
        "--indices", type=int, nargs="+", help="restrict to these frozen UNSAT indices"
    )
    options = parser.parse_args()
    job = os.environ["SLURM_ARRAY_JOB_ID"]
    task = int(os.environ["SLURM_ARRAY_TASK_ID"])
    manifest = json.loads(Path(os.environ["PRIMO_COHORT"]).read_text())
    previous = Path(os.environ["PRIMO_FROZEN_PROOFS"]) / "proof"
    um = Path(os.environ["PRIMO_PREFIX_UM"])
    root = Path(os.environ["PRIMO_CORPUS"])
    solver = Path("build-slurm-rel/primo").resolve()
    for i, row in enumerate(manifest):
        if i % 20 != task or (options.indices and i not in options.indices):
            continue
        baseline = json.loads((previous / f"{i:04}.json").read_text())
        if row["sha256"] != baseline["sha256"] or row["path"] != baseline["path"]:
            raise ValueError(f"mismatched frozen input {i}")
        if baseline["result"] == "verified":
            continue
        src = root / row["path"]
        if digest(src) != row["sha256"]:
            raise ValueError(src)
        d = (Path("results") / ("source-cnf-residuals-" + job) / f"{i:04}").resolve()
        d.mkdir(parents=True)
        sidecar = d / "prepared.alethe"
        select = []
        definition_args = []
        if options.mode == "source-only":
            sidecar = d / "source.alethe"
            select.append(
                (
                    "filter",
                    [
                        sys.executable,
                        Path(__file__).with_name("source_only_clauses.py").resolve(),
                        d / "prepared.alethe",
                        sidecar,
                    ],
                )
            )
        elif options.mode == "definitions":
            select.append(
                (
                    "export_prefix",
                    [
                        solver,
                        "--quiet",
                        "--preprocessing-mode=off",
                        "--export-source-prefix",
                        d / "prefix",
                        src,
                    ],
                )
            )
            definition_args = ["--real-definitions", d / "defs"]
        cmd = [
            (
                "export",
                [
                    solver,
                    "--quiet",
                    "--preprocessing-mode=off",
                    "--export-alethe-fragment",
                    d / "prepared",
                    src,
                ],
            ),
            (
                "challenge",
                [
                    um / "smt/build-lra-challenge",
                    os.environ["PRIMO_PREFIX_AXIOMS"],
                    src,
                    d / "challenge",
                ],
            ),
            *select,
            (
                "prove",
                [
                    um / "smt/prove-lra",
                    d / "challenge",
                    sidecar,
                    d / "proof",
                    "--alethe",
                    *definition_args,
                    "--cadical",
                    os.environ["PRIMO_SAT_SOLVER"],
                ],
            ),
            ("kernel", [um / "check-solution", d / "challenge", d / "proof"]),
        ]
        result = {
            "index": i,
            "path": row["path"],
            "sha256": row["sha256"],
            "default_result": baseline["result"],
            "mode": options.mode,
            "task_job": os.environ["SLURM_JOB_ID"],
        }
        for name, args in cmd:
            stage = run_stage(d, name, args, 30)
            result[name] = stage
            log = d / (name + ".log")
            if stage["status"] != "ok":
                result["result"] = name + "_" + stage["status"]
                result["message"] = log.read_text(errors="replace").splitlines()[-2:]
                break
            if name in ("export", "export_prefix") and answer(log) != "unsat":
                result["result"] = "export_" + answer(log)
                break
            if name == "export_prefix":
                # The Primo writer emits each complete definition on one line. The
                # reader independently checks syntax, freshness, typing and scope.
                lines = [
                    line.strip()
                    for line in (d / "prefix").read_text().splitlines()
                    if line.lstrip().startswith("(:define-real ")
                ]
                (d / "defs").write_text("".join(line + "\n" for line in lines))
                result["definitions"] = len(lines)
                result["definitions_sha256"] = digest(d / "defs")
            if (
                name == "kernel"
                and "challenge proven" not in log.read_text().splitlines()
            ):
                result["result"] = "missing_kernel_verdict"
                break
        else:
            result["result"] = "verified"
            result["proof_sha256"] = digest(d / "proof")
        if (d / "prepared.alethe").exists():
            result["sidecar_sha256"] = digest(d / "prepared.alethe")
        if sidecar.exists():
            result["selected_sidecar_sha256"] = digest(sidecar)
        save(d / "result.json", result)


if __name__ == "__main__":
    main()
