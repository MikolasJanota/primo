"""Compare one newly supplied arithmetic step per archived QF_LRA sidecar with Carcara."""

import argparse
import csv
import json
import math
import subprocess
import time
from fractions import Fraction
from pathlib import Path

from alethe_definitions import write_fragment
from easy_corpus import digest
from source_order_clauses import inequality, name, parse, serialize


def run(cmd, directory, label, timeout):
    stdout = directory / (label + ".out")
    stderr = directory / (label + ".err")
    start = time.monotonic()
    with stdout.open("wb") as out, stderr.open("wb") as err:
        try:
            rc = subprocess.run(
                cmd, stdout=out, stderr=err, timeout=timeout, check=False
            ).returncode
        except subprocess.TimeoutExpired:
            return {"status": "timeout", "seconds": round(time.monotonic() - start, 3)}
    return {"rc": rc, "seconds": round(time.monotonic() - start, 3)}


def check(checker, proof, problem, directory, label):
    result = run([*checker, proof, problem], directory, label, 30)
    if "rc" in result:
        with (directory / (label + ".out")).open(errors="replace") as stream:
            verdicts = [
                text.strip()
                for text in stream
                if text.strip() in {"valid", "invalid", "holey"}
            ]
        result["status"] = verdicts[0] if len(verdicts) == 1 else "error"
        if result["rc"] != 0 and result["status"] in {"valid", "holey"}:
            result["status"] = "error"
    return result


def cvc5_proof(cvc5, checker, problem, directory, label):
    command = [
        cvc5,
        "--produce-proofs",
        "--dump-proofs",
        "--proof-format-mode=alethe",
        "--no-print-arith-lit-token",
        problem,
    ]
    generation = run(command, directory, label, 30)
    if generation.get("rc") != 0:
        return {
            "generation": generation,
            "status": generation.get("status", "producer_error"),
        }
    # Strip only the SMT-LIB answer and enclosing get-proof list.
    raw = (directory / (label + ".out")).read_bytes().strip()
    if not raw.startswith(b"unsat\n(\n") or not raw.endswith(b"\n)"):
        return {"generation": generation, "status": "unexpected_producer_output"}
    proof = directory / (label + ".alethe")
    proof.write_bytes(raw[len(b"unsat\n(\n") : -2] + b"\n")
    return check(checker, proof, problem, directory, label + "-check") | {
        "generation": generation,
        "proof_sha256": digest(proof),
    }


def signature(source, definitions):
    declarations = []
    sorts = {}
    for cmd in parse(source.read_text()):
        if cmd[0] in {"declare-fun", "declare-const", "define-fun"}:
            declarations.append(serialize(cmd))
            sorts[name(cmd[1])] = cmd[3] if cmd[0] == "define-fun" else cmd[-1]
    for cmd in parse(definitions.read_text()):
        if len(cmd) != 3 or cmd[0] != ":define-real" or name(cmd[1]) in sorts:
            raise ValueError("unexpected Real definition")
        # A globally valid arithmetic lemma holds for arbitrary values of these names.
        declarations.append(f"(declare-const {cmd[1]} Real)")
        sorts[name(cmd[1])] = "Real"
    return declarations, sorts


def select_step(sidecar, first, sorts):
    with sidecar.open() as stream:
        for line in stream:
            if ":rule la_generic " not in line:
                continue
            (step,) = parse(line)
            if int(step[1].split(".")[1]) < first:
                continue
            literals = step[2][1:]
            if len(literals) < 2:
                continue
            for i, lit in enumerate(literals):
                if any(inequality(lit, sorts)[0].values()):
                    return line, step, i
    raise ValueError("no eligible new arithmetic step")


def compare(row, args):
    source = args.corpus / row["path"]
    archived = args.results / row["producer_artifact"]
    sidecar = archived / row["sidecar_file"]
    receipt = json.loads((archived / "result.json").read_text())
    if (
        digest(source) != row["sha256"]
        or digest(sidecar) != row["sidecar_sha256"]
        or receipt["sidecar_sha256"] != row["sidecar_sha256"]
        or receipt["proof_sha256"] != row["proof_sha256"]
        or receipt["result"] != "verified"
    ):
        raise ValueError("archived source or proof identity mismatch")
    d = args.out / row["index"].zfill(4)
    d.mkdir(parents=True)
    declarations, sorts = signature(source, archived / "defs")
    raw, step, changed = select_step(sidecar, receipt["seed_lemmas"], sorts)
    lits = step[2][1:]
    facts = [serialize(lit[1] if lit[0] == "not" else ["not", lit]) for lit in lits]
    problem = d / "premises.smt2"
    problem.write_text(
        "(set-logic QF_LRA)\n"
        + "\n".join(declarations)
        + "\n"
        + "".join(f"(assert {term})\n" for term in facts)
        + "(check-sat)\n"
    )
    header = "".join(f"(assume a{i} {term})\n" for i, term in enumerate(facts))
    suffix = (
        f"(step end (cl) :rule resolution :premises ({step[1]} "
        + " ".join(f"a{i}" for i in range(len(facts)))
        + "))\n"
    )
    weights = [Fraction(w) for w in step[6]]
    if len(weights) != len(lits) or min(weights) <= 0:
        raise ValueError("invalid emitted weight vector")
    scale = math.lcm(*(w.denominator for w in weights))
    scaled = [int(w * scale) for w in weights]
    results = {
        "index": row["index"],
        "path": row["path"],
        "source_sha256": row["sha256"],
        "sidecar_sha256": row["sidecar_sha256"],
        "step": step[1],
        "width": len(lits),
        "original_weights": step[6],
        "scale": scale,
        "changed_weight_index": changed,
        "premises_sha256": digest(problem),
    }
    checker = [args.carcara, "check", *args.checker_option]
    results["checker_options"] = args.checker_option
    results["whole_sidecar"] = check(checker, sidecar, source, d, "whole-sidecar")
    fragment = d / "original-fragment.alethe"
    with fragment.open("wb") as stream:
        write_fragment(source, archived / "defs", sidecar, stream)
    results["original_fragment_sha256"] = digest(fragment)
    results["whole_with_definitions"] = check(
        checker, fragment, source, d, "whole-with-definitions"
    )
    for mode in ("raw", "scaled", "corrupt"):
        line = raw
        if mode != "raw":
            vector = scaled.copy()
            if mode == "corrupt":
                vector[changed] *= 2
            line = serialize([*step[:6], [f"{w}.0" for w in vector]]) + "\n"
        proof = d / (mode + ".alethe")
        proof.write_text(header + line + suffix)
        results[mode] = check(checker, proof, problem, d, mode)
    results["cvc5_lemma"] = cvc5_proof(args.cvc5, checker, problem, d, "cvc5-lemma")
    results["cvc5_original"] = cvc5_proof(
        args.cvc5, checker, source, d, "cvc5-original"
    )
    (d / "result.json").write_text(json.dumps(results, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("ledger", "corpus", "results", "carcara", "cvc5", "out"):
        parser.add_argument(key, type=Path)
    parser.add_argument(
        "--checker-option",
        action="append",
        choices=["--allow-int-real-subtyping", "--expand-let-bindings"],
        default=[],
        help="Carcara parser option (repeatable, pass with '=')",
    )
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=1)
    args = parser.parse_args()
    if not 0 <= args.shard < args.shards:
        parser.error("invalid shard selection")
    with args.ledger.open() as stream:
        rows = [r for r in csv.DictReader(stream) if r["sidecar_file"]]
    for i, row in enumerate(rows):
        if i % args.shards == args.shard:
            compare(row, args)


if __name__ == "__main__":
    main()
