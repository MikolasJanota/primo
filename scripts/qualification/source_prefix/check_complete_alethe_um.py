"""Compare uM replay routes on originals from check_complete_alethe.py."""

import argparse
import csv
import json
from pathlib import Path

from check_complete_alethe import FIXTURES, ROOT
from easy_corpus import digest, run_stage, save
from source_order_clauses import parse, serialize


def add_order_bridges(native, fixture):
    """Add the fixture's order-to-order implications to the original weighted clause."""
    lines = native.read_text().splitlines()
    for step in parse(fixture.read_text()):
        if step[0] != "step" or not step[1].startswith("bridge"):
            continue
        _, first, second = step[2]
        atoms = [lit[1] if lit[0] == "not" else lit for lit in (first, second)]
        if all(atom[0] == "<=" for atom in atoms):
            # The uM arithmetic reader consumes numbered order clauses.
            step[1] = f"lemma.{len(lines)}"
            lines.append(serialize(step))
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("corpus", "primo", "um", "cadical", "carcara_results", "out"):
        parser.add_argument(key, type=lambda s: Path(s).resolve())
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    axioms = args.out / "axioms.umd"
    build = run_stage(
        args.out,
        "axioms",
        [args.um / "build-axioms", "--fragment", "finitary", axioms],
        30,
    )
    if build["rc"] != 0:
        raise RuntimeError("could not build uM axioms")
    with (ROOT / "docs/evidence/data/qflra-frozen-unsat-proofs.csv").open() as stream:
        rows = list(csv.DictReader(stream))[:15]
    for row in rows:
        key = row["index"].zfill(4)
        src = args.corpus / row["path"]
        inputs = args.carcara_results / key
        checked = json.loads((inputs / "result.json").read_text())
        if (
            not checked["passed"]
            or digest(src) != row["sha256"]
            or checked["source_sha256"] != row["sha256"]
            or checked["proof_sha256"] != digest(FIXTURES / (key + ".alethe"))
        ):
            raise ValueError(f"mismatched Carcara evidence for {src}")
        d = args.out / key
        d.mkdir()
        challenge, prefix = d / "challenge", d / "prefix"
        for label, command in (
            (
                "challenge",
                [args.um / "smt/build-lra-challenge", axioms, src, challenge],
            ),
            ("export", [args.primo, "--quiet", "--export-source-prefix", prefix, src]),
        ):
            if run_stage(d, label, command, 30)["rc"] != 0:
                raise RuntimeError(f"{label} failed for {src}")
        if digest(challenge) != row["challenge_sha256"]:
            raise ValueError(f"mismatched original challenge for {src}")
        routes = [("prefix", "--source-prefix", prefix)]
        if "sidecar_sha256" in checked:
            native = inputs / "prepared.alethe"
            if digest(native) != checked["sidecar_sha256"]:
                raise ValueError(f"mismatched native sidecar for {src}")
            bridged = d / "bridged.alethe"
            bridged.write_text(add_order_bridges(native, FIXTURES / (key + ".alethe")))
            routes.extend(
                [("native", "--alethe", native), ("bridged", "--alethe", bridged)]
            )
        result = {}
        for label, mode, evidence in routes:
            proof = d / (label + ".proof")
            command = [
                args.um / "smt/prove-lra",
                challenge,
                evidence,
                proof,
                mode,
                "--cadical",
                args.cadical,
            ]
            label_prove = label + "-prove"
            rc = run_stage(d, label_prove, command, 60)["rc"]
            if (
                rc == 1
                and label == "native"
                and "s SATISFIABLE"
                in (d / (label_prove + ".log")).read_text().splitlines()
            ):
                result[label] = "SAT abstraction"
                continue
            if rc != 0:
                raise RuntimeError(f"{label} prover failed for {src}")
            kernel = run_stage(
                d, label, [args.um / "check-solution", challenge, proof], 30
            )
            if (
                kernel["rc"] != 0
                or "challenge proven"
                not in (d / (label + ".log")).read_text().splitlines()
            ):
                raise RuntimeError(f"{label} kernel failed for {src}")
            result[label] = "challenge proven"
        save(d / "result.json", result)


if __name__ == "__main__":
    main()
