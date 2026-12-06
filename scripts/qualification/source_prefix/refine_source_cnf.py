#!/usr/bin/env python3
"""Learn exact arithmetic conflicts from assignments to the original QF_LRA Boolean CNF."""

import argparse
import json
import shlex
import subprocess
import time
from fractions import Fraction
from pathlib import Path

from easy_corpus import answer, digest, run_stage, save
from source_order_clauses import inequality, order_clauses, parse, source_comparisons


def comparison_rows(text):
    atoms, sorts = source_comparisons(parse(text), split_real_ite=True)
    rows = []
    for spelling, atom in atoms.items():
        try:
            coefficients, bound, strict = inequality(atom, sorts)
        except ValueError:
            continue
        rows.append(
            (spelling, {k: v for k, v in coefficients.items() if v}, bound, strict)
        )
    return rows


def marker_map(clauses, rows):
    """The native prover writes one conflict clause for each final marker in file order."""
    if len(clauses) < len(rows):
        raise ValueError("missing diagnostic conflict clauses")
    selected = {}
    for row, line in zip(rows, clauses[len(clauses) - len(rows) :], strict=True):
        literals = [int(token) for token in line.split()]
        if len(literals) != 3 or literals[0] <= 0 or literals[1:] != [-literals[0], 0]:
            raise ValueError("unexpected marker literals")
        previous = selected.setdefault(literals[0], row)
        if previous[1:] != row[1:]:
            raise ValueError("one Boolean variable mapped to different arithmetic rows")
    return selected


def weight_problem(selected, model, columns):
    labels = []
    rows = []
    for variable, (spelling, coefficients, bound, strict) in selected.items():
        if (variable in model) == (-variable in model):
            raise ValueError("expected exactly one Boolean assignment per comparison")
        positive = variable in model
        sign = 1 if positive else -1
        rhs = sign * bound
        parts = [
            int(strict if positive else not strict),
            len(coefficients),
            rhs.numerator,
            rhs.denominator,
        ]
        for symbol, coefficient in coefficients.items():
            value = sign * coefficient
            parts.extend([columns[symbol], value.numerator, value.denominator])
        rows.append(" ".join(map(str, parts)))
        labels.append((sign * variable, f"(not {spelling})" if positive else spelling))
    return labels, str(len(rows)) + "\n" + "\n".join(rows) + "\n"


def learned_conflict(labels, output, index):
    signed = []
    terms = []
    weights = []
    seen = set()
    for line in output.splitlines():
        position, value = line.split()
        i, weight = int(position), Fraction(value)
        if i in seen or not 0 <= i < len(labels) or weight <= 0:
            raise ValueError("invalid arithmetic support")
        seen.add(i)
        literal, term = labels[i]
        signed.append(str(-literal))
        terms.append(term)
        weights.append(
            f"{weight.numerator}.0" if weight.denominator == 1 else str(weight)
        )
    if not signed:
        raise ValueError("empty arithmetic support")
    lemma = f"(step lemma.{index} (cl {' '.join(terms)}) :rule la_generic :args ({' '.join(weights)}))\n"
    return " ".join(signed) + " 0", lemma, len(signed)


def refine(directory, source, primal, witness, um, axioms, cadical, limit, seconds):
    result = {"sha256": digest(source), "learned_widths": []}
    start = time.monotonic()

    def stage(name, cmd, timeout=30):
        result[name] = run_stage(directory, name, cmd, timeout)
        return result[name]["status"] == "ok"

    prepared = directory / "prepared"
    prefix = directory / "prefix"
    defs = directory / "defs"
    challenge = directory / "challenge"
    proof = directory / "proof"
    cli = [primal, "--quiet", "--preprocessing-mode=off"]
    for name, flag, output in (
        ("export", "--export-alethe", prepared),
        ("prefix", "--export-source-prefix", prefix),
    ):
        if (
            not stage(name, [*cli, flag, output, source])
            or answer(directory / (name + ".log")) != "unsat"
        ):
            return result | {"result": name + "_failed"}
    if not stage(
        "challenge", [um / "smt/build-lra-challenge", axioms, source, challenge]
    ):
        return result | {"result": "challenge_failed"}
    definitions = [
        s.strip()
        for s in prefix.read_text().splitlines()
        if s.lstrip().startswith("(:define-real ")
    ]
    defs.write_text("".join(line + "\n" for line in definitions))

    text = source.read_text()
    original = (directory / "prepared.alethe").read_text()
    count = sum(step[4] == "la_generic" for step in parse(original))
    initial = order_clauses(text, count)
    seed = original + "\n" + "".join(initial)
    count += len(initial)
    rows = comparison_rows(text)
    markers = directory / "markers"
    with markers.open("w") as stream:
        stream.write(seed)
        for i, (spelling, *_) in enumerate(rows, count):
            stream.write(
                f"(step lemma.{i} (cl {spelling} (not {spelling})) :rule la_generic :args (1.0 1.0))\n"
            )
    # Keep a copy of the exact native DIMACS input while forwarding every
    # argument to the real SAT solver. No assumed clause enters final replay.
    capture = directory / "capture.sh"
    capture.write_text(
        '#!/bin/sh\nset -eu\n[ "$#" -eq 7 ]\ncp -- "$6" capture.cnf\nexec '
        + shlex.quote(str(cadical))
        + ' "$@"\n'
    )
    capture.chmod(0o700)

    def prove(sidecar, destination, sat):
        return [
            um / "smt/prove-lra",
            challenge,
            sidecar,
            destination,
            "--alethe",
            "--real-definitions",
            defs,
            "--cadical",
            sat,
        ]

    ok = stage("capture", prove(markers, directory / "diagnostic", capture), 120)
    if not ok and (
        result["capture"]["rc"] != 1
        or "s SATISFIABLE" not in (directory / "capture.log").read_text().splitlines()
    ):
        return result | {"result": "capture_failed"}
    raw = (directory / "capture.cnf").read_text().splitlines()
    header = raw.pop(0).split()
    if len(header) != 4 or header[:2] != ["p", "cnf"] or len(raw) != int(header[3]):
        raise ValueError("unexpected DIMACS layout")
    selected = marker_map(raw, rows)
    columns = {
        s: i
        for i, s in enumerate(
            sorted({symbol for _, cs, _, _ in selected.values() for symbol in cs})
        )
    }
    result.update(atoms=len(rows), mapped=len(selected), seed_lemmas=count)
    learned = []
    while True:
        if time.monotonic() - start > seconds:
            return result | {"result": "search_timeout"}
        trial = directory / "trial.cnf"
        trial.write_text(f"p cnf {header[2]} {len(raw)}\n" + "\n".join(raw) + "\n")
        meta = run_stage(directory, "assignment", [cadical, "-q", trial], 30)
        sat_output = (directory / "assignment.log").read_text().splitlines()
        if meta["rc"] == 20 and "s UNSATISFIABLE" in sat_output:
            break
        if meta["rc"] != 10 or "s SATISFIABLE" not in sat_output:
            return result | {"result": "assignment_failed", "assignment": meta}
        if len(learned) >= limit:
            return result | {"result": "conflict_limit"}
        model = {
            int(t)
            for line in sat_output
            if line.startswith("v ")
            for t in line.split()[1:]
        }
        labels, query = weight_problem(selected, model, columns)
        try:
            weights = subprocess.run(
                [witness],
                input=query,
                capture_output=True,
                text=True,
                timeout=45,
                check=True,
            ).stdout
        except subprocess.TimeoutExpired:
            return result | {"result": "witness_timeout"}
        except subprocess.CalledProcessError as error:
            return result | {
                "result": "witness_failed",
                "rc": error.returncode,
                "message": error.stderr[-2000:],
            }
        except OSError as error:
            return result | {"result": "witness_failed", "message": str(error)}
        if weights.strip() == "no-witness":
            return result | {"result": "no_witness_on_mapped_comparisons"}
        clause, lemma, width = learned_conflict(labels, weights, count + len(learned))
        if clause in raw:
            raise ValueError("the SAT assignment violates a previously learned clause")
        raw.append(clause)
        learned.append(lemma)
        result["learned_widths"].append(width)
    final = directory / "learned.alethe"
    final.write_text(seed + "".join(learned))
    if not stage("prove", prove(final, proof, cadical), 120):
        return result | {"result": "prove_" + result["prove"]["status"]}
    if (
        not stage("kernel", [um / "check-solution", challenge, proof])
        or "challenge proven" not in (directory / "kernel.log").read_text().splitlines()
    ):
        return result | {"result": "kernel_failed"}
    return result | {
        "result": "verified",
        "proof_sha256": digest(proof),
        "challenge_sha256": digest(challenge),
        "sidecar_sha256": digest(final),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "out", "primo", "witness", "um", "axioms", "cadical"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--limit", type=int, default=512)
    parser.add_argument("--seconds", type=int, default=180)
    args = parser.parse_args()
    if args.limit < 0 or args.seconds <= 0:
        parser.error("limits must be nonnegative and time must be positive")
    directory = args.out.resolve()
    directory.mkdir(parents=True)
    result = refine(
        directory,
        args.source.resolve(),
        args.primo.resolve(),
        args.witness.resolve(),
        args.um.resolve(),
        args.axioms.resolve(),
        args.cadical.resolve(),
        args.limit,
        args.seconds,
    )
    save(directory / "result.json", result)
    print(
        json.dumps(
            {"result": result["result"], "learned": len(result["learned_widths"])}
        )
    )
    return int(result["result"] != "verified")


if __name__ == "__main__":
    raise SystemExit(main())
