"""Recheck one of the 113 frozen open abstractions with the prepared Alethe driver."""

import argparse
import csv
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

from compare_carcara import check
from easy_corpus import digest, run_stage, save
from source_order_clauses import parse, serialize

HERE = Path(__file__).resolve().parent
MANIFEST = HERE.parents[2] / "docs/evidence/data/qflra-automatic-alethe.csv"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("corpus", "primo", "cadical", "carcara", "out"):
        parser.add_argument(key, type=lambda s: Path(s).resolve())
    parser.add_argument("position", type=int)
    args = parser.parse_args()
    with MANIFEST.open() as stream:
        cohort = [
            r for r in csv.DictReader(stream) if r["outcome"] == "open abstraction"
        ]
    if len(cohort) != 113 or not 0 <= args.position < len(cohort):
        parser.error("expected a position in the frozen 113-input cohort")
    row = cohort[args.position]
    src = args.corpus / row["path"]
    out = args.out / row["index"].zfill(4)
    out.mkdir(parents=True)
    if digest(src) != row["source_sha256"]:
        raise ValueError(f"source digest mismatch: {src}")
    receipt = {k: row[k] for k in ("index", "path", "source_sha256")}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "replay"
        result = run_stage(
            out,
            "replay",
            [
                sys.executable,
                HERE / "complete_prepared_alethe.py",
                src,
                args.primo,
                args.cadical,
                args.carcara,
                work,
                *(
                    ["--split-comparisons"]
                    if os.environ.get("PRIMO_SPLIT_COMPARISONS") == "1"
                    else []
                ),
            ],
            480,
        )
        receipt["run"] = result
        prefix = work / "prefix"
        if prefix.exists():
            with prefix.open() as stream:
                receipt["prefix_version"] = stream.readline().split()[0].lstrip("(")
        if result["status"] == "ok":
            verified = json.loads((work / "result.json").read_text())
            proof = work / "complete.alethe"
            if (
                verified["source_sha256"] != row["source_sha256"]
                or verified["proof_sha256"] != digest(proof)
                or verified["verdict"] != "valid"
            ):
                raise ValueError("invalid proof receipt")
            receipt.update(verified)
            mutant = out / "no-assertions.smt2"
            mutant.write_text(
                "\n".join(
                    serialize(form)
                    for form in parse(src.read_text())
                    if form[0] != "assert" and form[:2] != ["set-info", ":status"]
                )
                + "\n"
            )
            receipt["control"] = check(
                [
                    args.carcara,
                    "check",
                    "--allow-int-real-subtyping",
                    "--expand-let-bindings",
                ],
                proof,
                mutant,
                out,
                "control",
            )["status"]
            receipt["outcome"] = (
                "valid"
                if receipt["control"] == "invalid"
                and "original problem premises" in (out / "control.err").read_text()
                else "control failed"
            )
        else:
            lines = (out / "replay.log").read_text(errors="replace").splitlines()
            detail = lines[-1] if lines else result["status"]
            receipt["diagnostic"] = detail
            if result["status"] == "timeout":
                outcome = "replay timeout"
            elif "expected v2 or v3 bindings, cnf and theory" in detail:
                outcome = "unsupported prefix"
            elif match := re.search(
                r"(prepared(?:\.\d+)?): expected UNSAT, got .*'rc': 10", detail
            ):
                name = match[1]
                outcome = "open prepared clause" if "." in name else "open prepared CNF"
                receipt["obligation"] = name
                for ext in (".cnf", ".out"):
                    shutil.copyfile(work / (name + ext), out / ("failed" + ext))
            elif "Carcara:" in detail:
                outcome = "checker " + (work / "check.out").read_text().strip()
            else:
                outcome = "driver error"
            receipt["outcome"] = outcome
        for name in (
            "prefix",
            "prepared.smt2",
            "prepared.smt2.alethe",
            "prepared.lrat",
            "result.json",
            "complete.alethe",
            "candidate.alethe",
            "check.out",
            "check.err",
            "prefix-export.err",
            "prefix-export.out",
            "prepared.smt2-export.err",
            "prepared.smt2-export.out",
        ):
            if (work / name).is_file():
                shutil.copyfile(work / name, out / name)
    save(out / "recheck.json", receipt)


if __name__ == "__main__":
    main()
