#!/usr/bin/env python3
"""Learn exact arithmetic conflicts from assignments to the original QF_LRA Boolean CNF."""

import argparse
import json
import shlex
import subprocess
import time
from collections import Counter
from fractions import Fraction
from pathlib import Path

from alethe_definitions import write_fragment
from easy_corpus import answer, digest, run_stage, save
from source_cnf_guidance import core_request, core_source, guided_lemmas, write_query
from source_order_clauses import inequality, order_clauses, parse, source_comparisons


def comparison_rows(text, max_nodes=256):
    atoms, sorts = source_comparisons(
        parse(text), split_real_ite=True, max_nodes=max_nodes
    )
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


def model_support(clauses, selected, model):
    """Cover source clauses with true comparison literals and free Boolean assignments."""
    required = set()
    choices = []
    for clause in clauses:
        if any(-literal in clause for literal in clause):
            continue
        true = clause & model
        if not true:
            raise ValueError("assignment does not satisfy the captured source clauses")
        if any(abs(literal) not in selected for literal in true):
            continue
        if len(true) == 1:
            required.update(true)
        else:
            choices.append(true)
    choices = [c for c in choices if c.isdisjoint(required)]
    while choices:
        counts = Counter(literal for c in choices for literal in c)
        best = min(counts, key=lambda x: (-counts[x], x))
        required.add(best)
        choices = [c for c in choices if best not in c]
    return {abs(literal) for literal in required}


def refine(
    directory,
    source,
    primal,
    witness,
    um,
    axioms,
    cadical,
    limit,
    seconds,
    guide=False,
    core_reference=None,
    max_nodes=256,
):
    result = {
        "sha256": digest(source),
        "learned_widths": [],
        "max_term_nodes": max_nodes,
    }
    start = time.monotonic()

    def stage(name, cmd, timeout=30):
        result[name] = run_stage(directory, name, cmd, timeout)
        return result[name]["status"] == "ok"

    search_source = source
    if core_reference is not None:
        named = directory / "named.smt2"
        try:
            request = core_request(source, named)
        except ValueError as error:
            return result | {
                "result": "unsupported_core_request",
                "message": str(error),
            }
        if not stage("core", [core_reference, named], 60):
            return result | {"result": "core_failed"}
        search_source = directory / "reduced.smt2"
        try:
            result["core_indices"] = core_source(
                (directory / "core.log").read_text(), request, search_source
            )
        except ValueError as error:
            return result | {"result": "invalid_core_reply", "message": str(error)}
        result["source_assertions"] = len(request[2])
        result["search_source_sha256"] = digest(search_source)

    prepared = directory / "prepared"
    prefix = directory / "prefix"
    defs = directory / "defs"
    challenge = directory / "challenge"
    proof = directory / "proof"
    cli = [primal, "--quiet", "--preprocessing-mode=off"]
    for name, flag, output in (
        ("export", "--export-alethe-fragment", prepared),
        ("prefix", "--export-source-prefix", prefix),
    ):
        if (
            not stage(name, [*cli, flag, output, search_source])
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

    text = search_source.read_text()
    original = (directory / "prepared.alethe").read_text()
    count = sum(step[4] == "la_generic" for step in parse(original))
    initial = order_clauses(text, count)
    seed = original + "\n" + "".join(initial)
    count += len(initial)
    rows = comparison_rows(text, max_nodes)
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

    def capture_rows(label):
        markers = directory / "markers"
        with markers.open("w") as stream:
            stream.write(seed)
            for i, (spelling, *_) in enumerate(rows, count):
                stream.write(
                    f"(step lemma.{i} (cl {spelling} (not {spelling})) :rule la_generic :args (1.0 1.0))\n"
                )
        ok = stage(label, prove(markers, directory / "diagnostic", capture), 120)
        if not ok and (
            result[label]["rc"] != 1
            or "s SATISFIABLE"
            not in (directory / (label + ".log")).read_text().splitlines()
        ):
            return None
        raw = (directory / "capture.cnf").read_text().splitlines()
        header = raw.pop(0).split()
        if len(header) != 4 or header[:2] != ["p", "cnf"] or len(raw) != int(header[3]):
            raise ValueError("unexpected DIMACS layout")
        selected = marker_map(raw, rows)
        return int(header[2]), raw, selected

    def check_original(final, label):
        if not stage(label, prove(final, proof, cadical), 120):
            return result | {"result": label + "_" + result[label]["status"]}
        if (
            not stage("kernel", [um / "check-solution", challenge, proof])
            or "challenge proven"
            not in (directory / "kernel.log").read_text().splitlines()
        ):
            return result | {"result": "kernel_failed"}
        fragment = directory / "original-fragment.alethe"
        with fragment.open("wb") as stream:
            write_fragment(source, defs, final, stream)
        return result | {
            "result": "verified",
            "original_fragment_sha256": digest(fragment),
            "proof_sha256": digest(proof),
            "challenge_sha256": digest(challenge),
            "sidecar_sha256": digest(final),
        }

    captured = capture_rows("capture")
    if captured is None:
        return result | {"result": "capture_failed"}
    variables, raw, selected = captured
    result.update(atoms=len(rows), mapped=len(selected), seed_lemmas=count)
    if guide:
        q = directory / "guide.smt2"
        sorts = write_query(
            q, search_source, variables, raw[: len(raw) - len(rows)], selected
        )
        if (
            stage(
                "guide_export", [*cli, "--export-alethe-fragment", directory / "guide", q], 100
            )
            and answer(directory / "guide_export.log") == "unsat"
        ):
            extra, conflicts, bridges = guided_lemmas(
                directory / "guide.alethe", count, rows, sorts
            )
            result.update(guide_conflicts=conflicts, guide_bridges=bridges)
            if extra:
                seed += extra
                count += conflicts + bridges
                side = directory / "guided.alethe"
                side.write_text(seed)
                verdict = check_original(side, "guide_prove")
                if verdict["result"] in ("verified", "kernel_failed"):
                    return verdict
                if (
                    "s SATISFIABLE"
                    not in (directory / "guide_prove.log").read_text().splitlines()
                ):
                    return verdict
                captured = capture_rows("guided_capture")
                if captured is None:
                    return result | {"result": "guided_capture_failed"}
                variables, raw, selected = captured
    source_clauses = (
        [
            set(map(int, line.split()[:-1]))
            for line in raw[: len(raw) - len(rows) - count]
        ]
        if guide
        else []
    )
    columns = {
        s: i
        for i, s in enumerate(
            sorted({symbol for _, cs, _, _ in selected.values() for symbol in cs})
        )
    }
    learned = []
    while True:
        if time.monotonic() - start > seconds:
            return result | {"result": "search_timeout"}
        trial = directory / "trial.cnf"
        trial.write_text(f"p cnf {variables} {len(raw)}\n" + "\n".join(raw) + "\n")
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
        try:
            candidates = [selected]
            if guide:
                support = model_support(source_clauses, selected, model)
                if support and len(support) < len(selected):
                    candidates.insert(
                        0, {v: row for v, row in selected.items() if v in support}
                    )
            for candidate in candidates:
                labels, query = weight_problem(candidate, model, columns)
                weights = subprocess.run(
                    [witness],
                    input=query,
                    capture_output=True,
                    text=True,
                    timeout=45,
                    check=True,
                ).stdout
                if weights.strip() != "no-witness":
                    break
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
    return check_original(final, "prove")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "out", "primo", "witness", "um", "axioms", "cadical"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--limit", type=int, default=512)
    parser.add_argument("--seconds", type=int, default=180)
    parser.add_argument(
        "--guide",
        action="store_true",
        help="seek conflicts on the native Boolean clauses before refining models",
    )
    parser.add_argument(
        "--core-reference",
        type=Path,
        help="ask Z3 to select original assertions for search",
    )
    parser.add_argument(
        "--max-term-nodes",
        type=int,
        default=256,
        help="maximum nodes per expanded comparison candidate during registration",
    )
    args = parser.parse_args()
    if args.limit < 0 or args.seconds <= 0 or args.max_term_nodes <= 0:
        parser.error(
            "conflict limit must be nonnegative; time and maximum comparison nodes must be positive"
        )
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
        args.guide,
        args.core_reference.resolve() if args.core_reference else None,
        args.max_term_nodes,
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
