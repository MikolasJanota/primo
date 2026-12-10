"""Replay the three measured additions on frozen gasburner input 180."""

import argparse
import csv
from pathlib import Path

from compare_carcara import check, run
from complete_source_clauses import SourceClauses
from easy_corpus import digest, save
from source_order_clauses import parse, serialize

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "docs/examples/alethe/gasburner-gap"


def add_existing_clauses(problem):
    ids = {}
    count = len(problem.nodes)
    for line in (FIXTURES / "additions.alethe").read_text().splitlines(keepends=True):
        (step,) = parse(line)
        literals = []
        for term in step[2][1:]:
            negated = term[0] == "not"
            atom = problem.term(term[1] if negated else term, {})
            literals.append(-atom if negated else atom)
        ids[step[1]] = problem.add(literals, "la_generic", label=step[1], line=line)
    if len(problem.nodes) != count:
        raise ValueError("the additions introduced new terms")
    return ids


def verify_sat_model(problem, omitted, output):
    model = {
        int(t)
        for line in output.splitlines()
        if line.startswith("v ")
        for t in line.split()[1:]
        if t != "0"
    }
    if any(-lit in model for lit in model):
        raise ValueError("inconsistent Boolean assignment")
    for i, clause in enumerate(problem.clauses[1:], 1):
        if i not in omitted and model.isdisjoint(clause):
            raise ValueError(f"unsatisfied retained clause {i}")
    return model


def grade(checker, proof, source, out, label, expected):
    result = check(checker, proof, source, out, label)
    if result["status"] != expected:
        raise ValueError(f"{label}: {result}")
    return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "primo", "cadical", "carcara", "cvc5", "out"):
        parser.add_argument(key, type=lambda s: Path(s).resolve())
    args = parser.parse_args()
    args.out.mkdir(parents=True)
    with (ROOT / "docs/evidence/data/qflra-automatic-alethe.csv").open() as stream:
        row = next(r for r in csv.DictReader(stream) if r["index"] == "180")
    if digest(args.source) != row["source_sha256"]:
        raise ValueError("unexpected original")
    exported = run(
        [
            args.primo,
            "--quiet",
            "--preprocessing-mode=off",
            "--export-alethe-fragment",
            args.out / "prepared",
            args.source,
        ],
        args.out,
        "export",
        20,
    )
    sidecar = args.out / "prepared.alethe"
    if exported.get("rc") != 0 or digest(sidecar) != row["sidecar_sha256"]:
        raise ValueError("failed to reproduce the frozen sidecar")
    problem = SourceClauses(args.source.read_text(), "")
    problem.build(sidecar.read_text())
    base = problem.dimacs()
    ids = add_existing_clauses(problem)
    (args.out / "baseline.cnf").write_text(base)
    if problem.dimacs(set(ids.values())) != base:
        raise ValueError("additions changed the existing abstraction")
    checker = [
        args.carcara,
        "check",
        "--allow-int-real-subtyping",
        "--expand-let-bindings",
    ]
    receipt = {
        "source_sha256": digest(args.source),
        "sidecar_sha256": digest(sidecar),
        "base_cnf_sha256": digest(args.out / "baseline.cnf"),
    }
    # Exact baseline from job 497108, before any focused additions.
    if (
        receipt["base_cnf_sha256"]
        != "58070f0385375798aa8c3a993bf824cc58e2e104a73c8f136df146bbc0edfdee"
    ):
        raise ValueError("the baseline differs from the frozen sweep")
    cases = {
        "baseline": set(ids.values()),
        **{"omit-" + k: {i} for k, i in ids.items()},
        "all": set(),
    }
    for label, omitted in cases.items():
        cnf, trace = args.out / (label + ".cnf"), args.out / (label + ".lrat")
        cnf.write_text(problem.dimacs(omitted))
        cmd = [args.cadical, "-q", "--lrat", "--no-binary", "--no-factor", cnf, trace]
        result = run(cmd, args.out, label, 20)
        if omitted:
            if result.get("rc") != 10:
                raise ValueError(f"{label}: expected a satisfying assignment")
            model = verify_sat_model(
                problem, omitted, (args.out / (label + ".out")).read_text()
            )
            receipt[label] = "sat"
            if len(omitted) == 1:
                clause = problem.clauses[next(iter(omitted))]
                if any(-literal not in model for literal in clause):
                    raise ValueError(
                        "expected every literal of the omitted clause to be false"
                    )
        else:
            if result.get("rc") != 20:
                raise ValueError("expected an unsatisfiable abstraction")
            receipt[label] = "unsat"
            text, _, _ = problem.complete(trace.read_text(), explicit_contraction=True)
            proof = args.out / "0180.alethe"
            proof.write_text(text)
            receipt["original_proof"] = grade(
                checker, proof, args.source, args.out, "original", "valid"
            )
            receipt["proof_sha256"] = digest(proof)

    sign, example = FIXTURES / "sign.smt2", FIXTURES / "sign.alethe"
    receipt["reduced_proof"] = grade(
        checker, example, sign, args.out, "reduced", "valid"
    )
    # Change just the multiplier for x_3 <= 0. Keep the clause and premises fixed.
    raw = problem.lines[ids["gap.5"]]
    (step,) = parse(raw)
    step[6][1] = "19.0"
    for label, proof, source in (
        ("original", args.out / "0180.alethe", args.source),
        ("reduced", example, sign),
    ):
        text = proof.read_text()
        if text.count(raw) != 1:
            raise ValueError("expected one occurrence of the measured sign clause")
        damaged = args.out / (label + "-damaged.alethe")
        damaged.write_text(text.replace(raw, serialize(step) + "\n"))
        name = label + "-weight-control"
        receipt[name] = grade(checker, damaged, source, args.out, name, "invalid")
        if (
            "step gap.5 with rule la_generic"
            not in (args.out / (name + ".err")).read_text()
        ):
            raise ValueError("corruption rejected outside the targeted arithmetic step")

    forms = parse(sign.read_text())
    for i, form in enumerate(f for f in forms if f[0] == "assert"):
        label = f"reduced-without-{i}"
        variant = args.out / (label + ".smt2")
        variant.write_text("\n".join(serialize(f) for f in forms if f != form) + "\n")
        result = run([args.cvc5, variant], args.out, label, 20)
        if (
            result.get("rc") != 0
            or (args.out / (label + ".out")).read_text().strip() != "sat"
        ):
            raise ValueError("expected satisfiable reduced control")
        receipt[label] = "sat"
    save(args.out / "result.json", receipt)


if __name__ == "__main__":
    main()
