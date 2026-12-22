#!/usr/bin/env python3
"""SLURM-only differential test for typed EUF export and native proof replay."""

import argparse
import json
import os
import random
import re
import shutil
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from check_lra_certificate import parse, spelling
from qualify_alethe_fragments import digest, require, run, uf_case


def generate(rng, index, predicates=False):
    # Lift the final disequality through fresh functions. Each argument must
    # keep its original sort, including the shared parameter on binary steps.
    lines = uf_case(rng, index).splitlines()
    pos = next(i for i, line in enumerate(lines) if line.startswith("(assert (not"))

    _, left, right = parse(lines[pos])[1][1]
    declarations = ["(declare-sort Spare 0)"]
    previous = "U"
    for i in range(rng.randint(1, 5)):
        sort = f"S{i}"
        symbol = f"lift{i}"
        declarations.append(f"(declare-sort {sort} 0)")
        binary = rng.choice([False, True])
        if binary or i == 0:
            declarations.append(f"(declare-const k{i} {sort})")
        domain = previous + (f" {sort}" if binary else "")
        declarations.append(f"(declare-fun {symbol} ({domain}) {sort})")
        extra = [f"k{i}"] if binary else []
        left, right = [symbol, left, *extra], [symbol, right, *extra]
        previous = sort
    if predicates:
        # Preserve the generated equalities. Vary the predicate position,
        # polarity and arity. Distinct heads also give satisfiable controls.
        binary = rng.choice([False, True])
        domain = previous + (" S0" if binary else "")
        declarations.extend(f"(declare-fun {p} ({domain}) Bool)" for p in ("p", "q"))
        if rng.randrange(2):
            left, right = right, left
        args = ["k0"] if binary else []
        positive = ["p", left, *args]
        negative = ["q" if index % 7 == 1 else "p", right, *args]
        facts = [positive, ["not", negative]]
        rng.shuffle(facts)
        lines[pos : pos + 1] = [spelling(["assert", fact]) for fact in facts]
    else:
        lines[pos] = spelling(["assert", ["not", ["=", left, right]]])
    lines[2:2] = declarations
    return "\n".join(lines)


def check(args, work, answer, mode):
    source = work / "source.smt2"
    pre = work / "pre"
    fragment = work / "pre.alethe"
    result = run(
        [
            args.solver,
            "--quiet",
            "--preprocessing-mode=" + mode,
            "--no-uf-symmetry-breaking",
            "--export-preprocessing-lemmas",
            "--export-cnf-reduction=core",
            "--export-alethe-fragment",
            pre,
            source,
        ]
    )
    require(result == answer, f"Primo {result}, reference {answer}")
    if answer == "sat":
        require(not pre.exists() and not fragment.exists(), "SAT published proof")
        return
    tool = args.um / "smt/translate-typed-uf"
    proof, challenge, cert = (
        work / name for name in ("full.alethe", "challenge", "proof.ump")
    )
    run(
        [
            tool,
            "--complete",
            source,
            fragment,
            args.cadical,
            proof,
            "--refine-with",
            args.solver,
        ]
    )
    require(
        run([args.carcara, "check", "--expand-let-bindings", proof, source]) == "valid",
        "invalid proof",
    )
    run(
        [
            args.um / "smt/build-typed-challenge",
            args.out / "axioms",
            source,
            challenge,
            "--typed-source",
        ]
    )
    run([tool, source, proof, challenge, cert, "--raw"], "challenge proven")
    run([args.um / "check-solution", challenge, cert], "challenge proven")

    if args.predicates:
        require(":rule equiv_pos2" in proof.read_text(), "missing predicate transfer")
    # k0 has sort S0. The first argument to f must have sort U, even though
    # both sorts will share a carrier once the typed check succeeds.
    bad, output = work / "bad.alethe", work / "bad.ump"
    text, changes = re.subn(r"\(f a[0-9]+ ", "(f k0 ", proof.read_text(), count=1)
    require(changes == 1, "missing application to mutate")
    bad.write_text(text)
    run(
        [tool, source, bad, challenge, output, "--raw"],
        "argument sort mismatch",
        code=1,
    )
    require(not output.exists(), "published certificate for ill-typed proof")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("solver", "reference", "carcara", "cadical", "um", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("count", "seed"):
        parser.add_argument("--" + name, type=int, required=True)
    parser.add_argument("--predicates", action="store_true")
    args = parser.parse_args()
    job = os.environ["SLURM_JOB_ID"]
    args.out.mkdir(parents=True)
    run([args.um / "build-axioms", "--fragment", "equality", args.out / "axioms"])
    rng = random.Random(args.seed)
    counts = Counter()
    tools = [
        args.solver,
        args.reference,
        args.carcara,
        args.cadical,
        args.um / "check-solution",
        args.um / "smt/build-typed-challenge",
        args.um / "smt/translate-typed-uf",
        args.um / "smt/prove-lrat",
    ]
    report = {
        "job": job,
        "seed": args.seed,
        "counts": counts,
        "sha256": {p.name: digest(p) for p in tools},
    }
    for index in range(args.count):
        with TemporaryDirectory(dir=args.out) as tmp:
            work = Path(tmp)
            source = work / "source.smt2"
            source.write_text(generate(rng, index, args.predicates))
            try:
                answer = run([args.reference, source])
                require(answer in ("sat", "unsat"), "inconclusive reference")
                for mode in ("off", "auto"):
                    case = work / mode
                    case.mkdir()
                    shutil.copyfile(source, case / source.name)
                    check(args, case, answer, mode)
                    counts[mode + "_" + answer] += 1
            except Exception:
                shutil.copytree(work, args.out / "failure")
                raise
            finally:
                (args.out / "summary.json").write_text(json.dumps(report) + "\n")


if __name__ == "__main__":
    main()
