"""Check one hash-pinned original, retaining outcomes for cases without a known answer."""

import argparse
import csv
import json
import os
import socket
import sys
import tempfile
from pathlib import Path

from compare_carcara import check
from easy_corpus import answer, digest, run_stage, save

SCRIPTS = Path(__file__).resolve().parents[2]


def references(directory, source, expected):
    if expected:
        return {"expected": expected, "basis": "inventory"}
    result = {}
    for tool in ("z3", "cvc5"):
        stage = run_stage(directory, tool, [tool, source], 60)
        result[tool] = (
            answer(directory / (tool + ".log")) if stage["rc"] == 0 else stage["status"]
        )
    if result["z3"] == result["cvc5"] and result["z3"] in {"sat", "unsat"}:
        return result | {"expected": result["z3"], "basis": "z3+cvc5"}
    return result | {"expected": "", "basis": "unresolved"}


def diagnostic(path):
    with path.open("rb") as stream:
        stream.seek(max(path.stat().st_size - 900, 0))
        return stream.read().decode(errors="replace")


def publish(directory, source):
    proof = directory / "proof.alethe"
    stage = run_stage(
        directory,
        "public",
        [os.environ["PRIMO"], "--export-alethe", proof, source],
        480,
    )
    log = directory / "public.log"
    result = {
        "bytes": source.stat().st_size,
        "stage": stage,
        "answer": answer(log) if stage["rc"] == 0 else "",
        "diagnostic": diagnostic(log),
        "host": socket.gethostname(),
    }
    if proof.exists():
        checker = [
            os.environ["CARCARA"],
            "check",
            "--allow-int-real-subtyping",
            "--expand-let-bindings",
            "--apply-function-defs",
        ]
        verdict = check(checker, proof, source, directory, "independent")
        result.update(
            proof_bytes=proof.stat().st_size,
            proof_sha256=digest(proof),
            carcara=verdict["status"],
        )
    return result


def model(directory, source):
    out = directory / "validation"
    command = [
        sys.executable,
        SCRIPTS / "validate_qfuf_models_with_dolmen.py",
        "--solver",
        os.environ["PRIMO"],
        "--solver-arg=--quiet",
        "--solver-arg=--preprocessing-mode=off",
        "--expect-sat",
        "--require-dolmen-pass",
        "--dolmen",
        os.environ["DOLMEN"],
        "--dolmen-arg=--strict=false",
        "--timeout",
        "480",
        "--dolmen-timeout",
        "60",
        "--out",
        out,
        source,
    ]
    stage = run_stage(directory, "model", command, 600)
    summary = out / "summary.csv"
    if summary.exists():
        with summary.open() as stream:
            (row,) = csv.DictReader(stream)
        return {"stage": stage, "status": row["outcome"]}
    return {"stage": stage, "status": stage["status"]}


def replay(directory, source, proof, publication, elaboration_timeout):
    if publication.get("carcara") != "valid" or publication["answer"] != "unsat":
        return {"status": "no-checked-proof"}
    if digest(proof) != publication["proof_sha256"]:
        raise ValueError("published proof hash mismatch")
    um = Path(os.environ["UM"])
    result = {}
    with tempfile.TemporaryDirectory() as scratch:
        challenge = Path(scratch) / "challenge"
        solution = Path(scratch) / "solution"
        for name, command, limit in (
            (
                "challenge",
                [
                    um / "smt/build-lra-challenge",
                    os.environ["AXIOMS"],
                    source,
                    challenge,
                ],
                60,
            ),
            (
                "elaborate",
                [
                    um / "smt/prove-lra",
                    challenge,
                    proof,
                    solution,
                    "--alethe",
                    "--cadical",
                    "/nonexistent",
                ],
                elaboration_timeout,
            ),
            ("kernel", [um / "check-solution", challenge, solution], 300),
        ):
            stage = run_stage(directory, name, command, limit)
            result[name] = stage
            if stage["rc"] != 0:
                return result | {
                    "status": name + "-" + stage["status"],
                    "diagnostic": diagnostic(directory / (name + ".log")),
                }
            if name == "challenge":
                result["challenge_sha256"] = digest(challenge)
    checked = (directory / "kernel.log").read_text().strip() == "challenge proven"
    return result | {"status": "kernel-proven" if checked else "kernel-error"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["ref", "public", "model", "kernel"])
    parser.add_argument("manifest", type=Path)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("index", type=int)
    args = parser.parse_args()
    with args.manifest.open() as stream:
        rows = list(csv.DictReader(stream))
    if not 0 <= args.index < len(rows):
        parser.error("index outside manifest")
    row = rows[args.index]
    source = (args.corpus / row["path"]).resolve()
    if digest(source) != row["sha256"]:
        raise ValueError(f"source hash mismatch at {args.index}")
    root = args.out.resolve()
    directory = root / args.stage / str(args.index)
    directory.mkdir(parents=True, exist_ok=False)
    if args.stage == "ref":
        result = references(directory, source, row["expected"])
    elif args.stage == "public":
        result = publish(directory, source)
    else:
        publication_dir = root / "public" / str(args.index)
        publication = json.loads((publication_dir / "result.json").read_text())
        if args.stage == "model":
            reference = json.loads(
                (root / "ref" / str(args.index) / "result.json").read_text()
            )
            if reference["expected"] == "sat" or publication["answer"] == "sat":
                result = model(directory, source)
            else:
                result = {"status": "not-selected"}
        else:
            timeout = 1800 if row["path"].startswith("tta_startup/") else 600
            result = replay(
                directory,
                source,
                publication_dir / "proof.alethe",
                publication,
                timeout,
            )
    save(directory / "result.json", result)


if __name__ == "__main__":
    main()
