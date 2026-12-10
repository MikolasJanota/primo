"""Replay the complete Alethe fixtures on the first 15 frozen QF_LRA originals."""

import argparse
import csv
from fractions import Fraction
from pathlib import Path

from compare_carcara import check, cvc5_proof, run
from easy_corpus import digest, save
from source_order_clauses import parse, serialize

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "docs/examples/alethe/frozen-e2e"


def sat_variant(source, index):
    forms = parse(source.read_text())
    (command,) = [form for form in forms if form[0] == "assert"]
    term = command[1]
    if index <= 2:
        body = term[2] if term[0] == "let" else term
        equality = body[1]
        equality[2] = ["+", equality[2], "1.0"]
    elif index <= 4:
        antecedent = term[1][1]
        antecedent[index - 2] = "true"
    elif index == 5:
        term[-1] = "true"  # Drop the terminal nonpositivity bound.
    else:
        term[1] = "true"  # Drop the first conjunct of the SMT-LIB assertion.
    for form in forms:
        if form[:2] == ["set-info", ":status"]:
            form[2] = "sat"
    return "".join(serialize(form) + "\n" for form in forms)


def exercise(row, args):
    index = int(row["index"])
    source = args.corpus / row["path"]
    proof = FIXTURES / f"{index:04}.alethe"
    if digest(source) != row["sha256"]:
        raise ValueError(f"source hash mismatch for {source}")
    d = args.out / f"{index:04}"
    d.mkdir()
    checker = [
        args.carcara,
        "check",
        "--allow-int-real-subtyping",
        "--expand-let-bindings",
    ]
    result = {
        "index": index,
        "path": row["path"],
        "source_sha256": row["sha256"],
        "proof_sha256": digest(proof),
    }
    result["original"] = check(checker, proof, source, d, "original")
    mutant = d / "mutant.smt2"
    mutant.write_text(sat_variant(source, index))
    result["mutant_sha256"] = digest(mutant)
    reference = run([args.cvc5, mutant], d, "sat-control", 30)
    result["mutant_answer"] = (
        (d / "sat-control.out").read_text().strip()
        if reference.get("rc") == 0
        else "error"
    )
    result["changed_source"] = check(checker, proof, mutant, d, "changed-source")
    ok = (
        result["original"]["status"] == "valid"
        and result["changed_source"]["status"] == "invalid"
        and "original problem premises" in (d / "changed-source.err").read_text()
        and result["mutant_answer"] == "sat"
    )
    if index >= 6:
        prepared = d / "prepared"
        export = run(
            [
                args.primo,
                "--quiet",
                "--preprocessing-mode=off",
                "--export-alethe-fragment",
                prepared,
                source,
            ],
            d,
            "export",
            30,
        )
        if export.get("rc") != 0 or (d / "export.out").read_text().strip() != "unsat":
            raise ValueError(f"Primo export failed for {source}")
        # These nine originals each export exactly one step. The fixture consumes it unchanged.
        emitted = prepared.with_suffix(".alethe").read_bytes()
        (step,) = parse(emitted.decode())
        original = proof.read_bytes()
        if (
            step[1] != "lemma.0"
            or step[4] != "la_generic"
            or original.count(emitted) != 1
        ):
            raise ValueError(
                f"fixture no longer contains Primo's emitted lemma for {source}"
            )
        result["sidecar_sha256"] = digest(prepared.with_suffix(".alethe"))
        step[6][0] = str(2 * Fraction(step[6][0]))
        damaged = d / "wrong-weight.alethe"
        damaged.write_bytes(
            original.replace(emitted, (serialize(step) + "\n").encode())
        )
        result["changed_weight"] = check(checker, damaged, source, d, "changed-weight")
        error = (d / "changed-weight.err").read_text()
        ok = (
            ok
            and result["changed_weight"]["status"] == "invalid"
            and "step lemma.0 with rule la_generic" in error
            and "final disequality is not contradictory" in error
        )
    result["cvc5"] = cvc5_proof(args.cvc5, checker, source, d, "cvc5-original")
    ok = ok and "proof_sha256" in result["cvc5"]
    result["passed"] = ok
    save(d / "result.json", result)
    return ok


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("corpus", "primo", "carcara", "cvc5", "out"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    with (ROOT / "docs/evidence/data/qflra-frozen-unsat-proofs.csv").open() as f:
        rows = list(csv.DictReader(f))[:15]
    if [int(row["index"]) for row in rows] != list(range(15)):
        raise ValueError("unexpected frozen selection")
    outcomes = [exercise(row, args) for row in rows]
    print(f"{sum(outcomes)}/{len(outcomes)} originals and controls passed")
    return 0 if all(outcomes) else 1


if __name__ == "__main__":
    raise SystemExit(main())
