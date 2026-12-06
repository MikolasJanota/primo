#!/usr/bin/env python3
"""Build bounded, globally valid Alethe order clauses from original affine comparisons."""

import argparse
import itertools
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from check_lra_certificate import inequality, name
from quantifier_pool_check import parse, serialize


def source_comparisons(forms, *, split_real_ite=False, max_nodes=256):
    """Enumerate written affine atoms and optionally their Real ITE branch terms."""
    sorts = {}
    atoms = {}

    def visit(node, scope):
        if isinstance(node, str):
            if node in scope:
                return scope[node]
            # The witness reader accepts signed numeral tokens. In original
            # SMT-LIB a negative-looking unquoted name can denote a variable.
            if re.fullmatch(r"-[0-9]+(?:\.[0-9]+)?", node):
                return []
            if sorts.get(name(node)) == "Real" or re.fullmatch(
                r"[0-9]+(?:\.[0-9]+)?", node
            ):
                return [(node, 1)]
            return []
        if not node:
            return []
        op, *args = node
        if op == "let":
            bindings, body = args
            local = {key: visit(value, scope) for key, value in bindings}
            return visit(body, scope | local)
        children = [visit(child, scope) for child in args]
        if split_real_ite and op == "ite" and len(children) == 3:
            # The source-CNF prover splits ordered comparisons over Real ITEs.
            # Registering a branch atom never asserts that its guard holds.
            unique = {serialize(t): (t, size) for t, size in children[1] + children[2]}
            return list(unique.values())[:128]
        if not children or any(not choices for choices in children):
            return []
        result = []
        for combination in itertools.islice(itertools.product(*children), 128):
            size = 1 + sum(n for _, n in combination)
            if size > max_nodes:
                continue
            terms = [term for term, _ in combination]
            if op in ("+", "-", "*", "/"):
                result.append(([op, *terms], size))
            elif op in ("<", "<=", ">", ">=", "=", "distinct") and len(terms) == 2:
                left, right = terms
                pairs = [(op, left, right)]
                if op in ("=", "distinct"):
                    pairs = [("<=", left, right), ("<=", right, left)]
                for relation, lhs, rhs in pairs:
                    if relation in (">", ">="):
                        relation, lhs, rhs = (
                            ("<" if relation == ">" else "<="),
                            rhs,
                            lhs,
                        )
                    atom = [relation, lhs, rhs]
                    if len(atoms) < 4096:
                        atoms[serialize(atom)] = atom
        return result

    constants = {}
    for command in forms:
        if command[0] == "declare-const" or (
            command[0] == "declare-fun" and command[2] == []
        ):
            sorts[name(command[1])] = command[-1]
        elif command[0] == "define-fun" and command[2] == []:
            constants[command[1]] = visit(command[-1], constants)
        elif command[0] == "assert":
            visit(command[1], constants)
    return atoms, sorts


def order_clauses(source, start):
    atoms, sorts = source_comparisons(parse(source))
    clauses = []
    groups = defaultdict(list)

    def append(literals, weights):
        index = start + len(clauses)
        args = " ".join(
            f"{w.numerator}.0" if w.denominator == 1 else str(w) for w in weights
        )
        clauses.append(
            f"(step lemma.{index} (cl {' '.join(literals)}) :rule la_generic :args ({args}))\n"
        )

    for spelling, atom in atoms.items():
        for negative in (False, True):
            literal = ["not", atom] if negative else atom
            conclusion = spelling if negative else f"(not {spelling})"
            try:
                coefficients, bound, strict = inequality(literal, sorts)
            except ValueError:
                continue
            coefficients = {v: c for v, c in coefficients.items() if c}
            if not coefficients:
                if bound < 0 or (bound == 0 and strict):
                    append([conclusion], [1])
                continue
            factor = abs(coefficients[min(coefficients)])
            vector = tuple(sorted((v, c / factor) for v, c in coefficients.items()))
            groups[vector].append(
                (spelling, conclusion, bound / factor, strict, 1 / factor)
            )
    pairs = 0
    for vec, rows in groups.items():
        if vec[0][1] < 0:
            continue
        opposite = groups.get(tuple((v, -c) for v, c in vec), ())
        for term, clause, bound, strict, weight in rows:
            for other, consequent, upper, open_bound, scale in opposite:
                pairs += 1
                if pairs > 200000 or len(clauses) >= 12000:
                    return clauses
                if term != other and (
                    bound + upper < 0 or (bound == -upper and (strict or open_bound))
                ):
                    append([clause, consequent], [weight, scale])
    return clauses


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("sidecar", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists() and any(
        args.output.samefile(p) for p in (args.sidecar, args.source)
    ):
        parser.error("output must differ from the inputs")
    previous = args.sidecar.read_text()
    steps = parse(previous)
    start = sum(step[4] == "la_generic" for step in steps)
    clauses = order_clauses(args.source.read_text(), start)
    args.output.write_text(previous + "\n" + "".join(clauses))
    print(len(clauses))


if __name__ == "__main__":
    main()
