#!/usr/bin/env python3
"""Pin existing saved proof pairs for replay; never invoke an SMT/SAT solver."""

from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path

from certificate_cnf_statement import convert_certificate
from micromath_stress import digest
from replay_checker_update import saved_file


def prepare(selection: dict, artifacts: Path, derived_prefix: str | None = None) -> dict:
    artifacts = artifacts.resolve()
    result = copy.deepcopy(selection)
    if len(result["cases"]) != 1 and any(c.get("derive_statement") for c in result["cases"]):
        raise ValueError("derive one statement per preparation output prefix")
    identities = set()
    for case in result["cases"]:
        identity = case["logic"], case["file"], case["input_sha256"]
        if case["mode"] != "proof" or identity in identities:
            raise ValueError("expected distinct complete proof pairs")
        identities.add(identity)
        if not case["native"].get("sha256"):
            raise ValueError("native certificate lacks its recorded identity")
        native = saved_file(artifacts, case["native"])
        if case.pop("derive_statement", False):
            if derived_prefix is None or Path(derived_prefix).is_absolute():
                raise ValueError("derived statement needs a relative output prefix")
            target = (artifacts / derived_prefix / "exported-cnf.smt2").resolve()
            if not target.is_relative_to(artifacts):
                raise ValueError("derived statement escapes artifact root")
            target.parent.mkdir(parents=True, exist_ok=True)
            case["derived_statement"] = convert_certificate(native, target, case["logic"])
            case["statement"] = {"path": target.relative_to(artifacts).as_posix(),
                                 "bytes": target.stat().st_size}
            statement = target
        else:
            statement = saved_file(artifacts, case["statement"])
        case["statement"]["sha256"] = digest(statement)
    result["native_solver_rerun"] = False
    result["preparation"] = "Verified native identities; derived complete CNF where needed; pinned statement hashes"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--index", type=int, required=True)
    parser.add_argument("--derived-prefix", required=True)
    args = parser.parse_args()
    if not os.environ.get("SLURM_JOB_ID"):
        parser.error("large saved-input preparation requires SLURM")
    selection = json.loads(args.selection.read_text())
    if not 0 <= args.index < len(selection["cases"]):
        parser.error("invalid preparation case index")
    selection = {**selection, "cases": [selection["cases"][args.index]]}
    result = prepare(selection, args.artifacts, args.derived_prefix)
    result["source_case_index"] = args.index
    result["source_selection_sha256"] = digest(args.selection)
    result["preparation_job"] = os.environ["SLURM_JOB_ID"]
    with args.out.open("x") as stream:
        stream.write(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
