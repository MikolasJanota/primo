"""Kernel fixtures for default QF_LRA gates, scoped ITE proofs and clause operations."""

import argparse
import csv
import hashlib
import random
import re
from dataclasses import dataclass
from pathlib import Path

from check_um_rational_spelling import run


@dataclass
class Case:
    name: str
    assertions: list[str]
    proof: str
    mutations: list[tuple[str, str]]


def neg(t):
    return f"(not {t})"


def opposite(t):
    return t[5:-1] if t.startswith("(not ") else neg(t)


def close_row(rule, row, attrs="", bad=None, label=None):
    assertions = [opposite(t) for t in row]
    names = [f"u{i}" for i in range(len(row))]
    before = [
        f"(assume {name} {value})"
        for name, value in zip(names, assertions, strict=True)
    ]
    step = f"(step tested (cl {' '.join(row)}) :rule {rule}{attrs})"
    finish = f"(step end (cl) :rule resolution :premises (tested {' '.join(names)}))"
    proof = "\n".join([*before, step, finish, ""])
    return Case(
        label or rule,
        assertions,
        proof,
        [
            (
                "tested",
                proof.replace(
                    step, bad or step.replace(row[-1] + ") :rule", "f) :rule")
                ),
            )
        ],
    )


def gate_cases():
    for op, name, rows in [
        ("=>", "implies", [("pos", -1, -1, 2), ("neg1", 1, 1), ("neg2", 1, -2)]),
        (
            "=",
            "equiv",
            [
                ("pos1", -1, 1, -2),
                ("pos2", -1, -1, 2),
                ("neg1", 1, -1, -2),
                ("neg2", 1, 1, 2),
            ],
        ),
        (
            "xor",
            "xor",
            [
                ("pos1", -1, 1, 2),
                ("pos2", -1, -1, -2),
                ("neg1", 1, 1, -2),
                ("neg2", 1, -1, 2),
            ],
        ),
        (
            "ite",
            "ite",
            [
                ("pos1", -1, 1, 3),
                ("pos2", -1, -1, 2),
                ("neg1", 1, 1, -3),
                ("neg2", 1, -1, -2),
            ],
        ),
    ]:
        gate = f"({op} a b" + (" c)" if op == "ite" else ")")
        for suffix, sign, *indices in rows:
            terms = [(gate, sign), *[("abc"[abs(i) - 1], i) for i in indices]]
            row = [t if s > 0 else neg(t) for t, s in terms]
            yield close_row(name + "_" + suffix, row)
    for op in ("and", "or"):
        operands = list("abcde")
        gate = f"({op} {' '.join(operands)})"
        indexed = "and_pos" if op == "and" else "or_neg"
        row = [neg(gate), "d"] if op == "and" else [gate, neg("d")]
        yield close_row(
            indexed,
            row,
            " :args (3)",
            f"(step tested (cl {' '.join(row)}) :rule {indexed} :args (5))",
        )
        full = "and_neg" if op == "and" else "or_pos"
        yield close_row(
            full, [gate, *map(neg, operands)] if op == "and" else [neg(gate), *operands]
        )
    yield close_row("not_not", [neg(neg(neg("a"))), "a"])
    yield close_row(
        "eq_transitive",
        [neg("(= x y)"), neg("(= y z)"), "(= x z)"],
        bad="(step tested (cl (not (= x y)) (not (= z y)) (= x z)) :rule eq_transitive)",
    )


def structural_cases():
    for rule, initial, target, bad in (
        ("weakening", "a b", "a b c", "c a b"),
        ("reordering", "a b a", "a a b", "a b b"),
        ("contraction", "a b a", "a b", "b"),
    ):
        row = target.split()
        assertions = [f"(or {initial})", *dict.fromkeys(neg(t) for t in row)]
        units = [f"(assume u{i} {t})" for i, t in enumerate(assertions)]
        refs = " ".join(f"u{i}" for i in range(1, len(assertions)))
        first = f"(step opened (cl {initial}) :rule or :premises (u0))"
        step = f"(step tested (cl {target}) :rule {rule} :premises (opened))"
        closing = f"(step end (cl) :rule resolution :premises (tested {refs}))"
        proof = "\n".join([*units, first, step, closing, ""])
        yield Case(
            rule,
            assertions,
            proof,
            [("tested", proof.replace(f"tested (cl {target})", f"tested (cl {bad})"))],
        )


def scope_case(yes):
    cond = "p" if yes else "(not p)"
    const = "true" if yes else "false"
    clit = "true" if yes else "(not false)"
    branch = "x" if yes else "y"
    gate = "(ite p x y)"
    eq = f"(= {gate} {branch})"
    equ = f"(= p {const})"
    value = f"(ite {const} x y)"
    lines = [
        f"(assume outer {cond})",
        f"(assume contrary {neg(eq)})",
        "(anchor :step discharge)",
        f"(assume local {cond})",
        f"(step unit (cl {clit}) :rule {const})",
        f"(step gate (cl {equ} {opposite(cond)} {opposite(clit)}) :rule equiv_neg{1 if yes else 2})",
        f"(step picked (cl {equ}) :rule resolution :premises (gate local unit))",
        f"(step lifted (cl (= {gate} {value})) :rule cong :premises (picked))",
        f"(step simplified (cl (= {value} {branch})) :rule ite_simplify)",
        f"(step chained (cl {eq}) :rule trans :premises (lifted simplified))",
        f"(step discharge (cl (not {cond}) {eq}) :rule subproof :discharge (local))",
        "(step end (cl) :rule resolution :premises (discharge outer contrary))",
        "",
    ]
    proof = "\n".join(lines)
    return Case(
        "real_ite_" + const,
        [cond, neg(eq)],
        proof,
        [
            (
                "simplified",
                proof.replace(
                    f"{value} {branch})) :rule ite_simplify",
                    f"{value} {'y' if yes else 'x'})) :rule ite_simplify",
                ),
            ),
            (
                "lifted",
                proof.replace("cong :premises (picked)", "cong :premises (chained)"),
            ),
            (
                "chained",
                proof.replace(
                    "trans :premises (lifted simplified)",
                    "trans :premises (simplified lifted)",
                ),
            ),
            ("discharge", proof.replace(":discharge (local)", ":discharge (outer)")),
            (
                "end",
                proof.replace(
                    "(discharge outer contrary)", "(discharge local contrary)"
                ),
            ),
            ("discharge", proof[: proof.index("(step end")]),
        ],
    )


def comparison_case(op, left_args, right_args, changed):
    left = f"({op} {' '.join(left_args)})"
    right = f"({op} {' '.join(right_args)})"
    premise = "(= x y)"
    claim = f"(= {left} {right})"
    negative = neg(claim)
    # The local proof borrows the equality proved outside the frame.
    refs = " ".join(["original"] * changed)
    proof = "\n".join(
        [
            f"(assume original {premise})",
            f"(assume contra {negative})",
            "(assume condition p)",
            "(anchor :step close)",
            "(assume local p)",
            f"(step lifted (cl {claim}) :rule cong :premises ({refs}))",
            f"(step close (cl (not p) {claim}) :rule subproof :discharge (local))",
            "(step end (cl) :rule resolution :premises (close condition contra))",
            "",
        ]
    )
    return Case(
        "cong_"
        + {
            "+": "add",
            "-": "sub",
            "*": "mul",
            "/": "div",
            "<": "lt",
            "<=": "le",
            ">": "gt",
            ">=": "ge",
            "=": "eq",
        }[op]
        + "_"
        + str(changed),
        [premise, negative, "p"],
        proof,
        [("lifted", proof.replace(f":premises ({refs})", ":premises (contra)"))],
    )


def prepared_discharge():
    proof = """(assume both (or a b))
(assume na (not a))
(assume nb (not b))
(step falsity (cl (not false)) :rule false)
(anchor :step close)
(assume u (not a))
(assume v (not b))
(step opened (cl a b) :rule or :premises (both))
(step contradiction (cl) :rule resolution :premises (opened u v))
(step close (cl (not (not a)) (not (not b)) false) :rule subproof :discharge (u v))
(step end (cl) :rule resolution :premises (close na nb falsity))
"""
    return Case(
        "prepared_discharge",
        ["(or a b)", "(not a)", "(not b)"],
        proof,
        [
            ("close", proof.replace(":discharge (u v)", ":discharge (v u)")),
            ("end", proof.replace("(close na nb falsity)", "(close u nb falsity)")),
        ],
    )


def boundary_cases():
    # Largest full gate clause observed by the frozen-command inventory.
    operands = [f"wide{i}" for i in range(159)]
    gate = f"(and {' '.join(operands)})"
    yield close_row("and_neg", [gate, *map(neg, operands)], label="and_neg_159")
    # Identical kernel symbols can denote a positive literal and a negated
    # constant in the same clause. Resolving with false must preserve true.
    proof = """(assume input (or true (not false)))
(assume f false)
(assume t (not true))
(step opened (cl true (not false)) :rule or :premises (input))
(step tested (cl true) :rule resolution :premises (opened f))
(step end (cl) :rule resolution :premises (tested t))
"""
    yield Case(
        "constant_residual",
        ["(or true (not false))", "false", "(not true)"],
        proof,
        [("tested", proof.replace("tested (cl true)", "tested (cl (not false))"))],
    )


def integration_cases():
    positive = scope_case(True)
    header = "(define-fun neg_false () Bool (not false))\n"
    yield Case(
        "folded_not_true",
        positive.assertions,
        header + positive.proof,
        [(step, header + bad) for step, bad in positive.mutations],
    )
    gate = "(ite p x y)"
    eq = f"(= {gate} z)"
    lo = f"(<= {gate} z)"
    hi = f"(<= z {gate})"
    assertions = [neg(eq), lo, hi]
    proof = """(define-fun selected_real () Real (ite p x y))
(assume denied (not (= selected_real z)))
(assume lower (<= selected_real z))
(assume upper (<= z selected_real))
(step tested (cl (or (= selected_real z) (not (<= selected_real z)) (not (<= z selected_real)))) :rule la_disequality)
(step opened (cl (= selected_real z) (not (<= selected_real z)) (not (<= z selected_real))) :rule or :premises (tested))
(step end (cl) :rule resolution :premises (opened denied lower upper))
"""
    bad = proof.replace(
        "(not (<= z selected_real)))) :rule la_disequality",
        "(not (<= selected_real z)))) :rule la_disequality",
    )
    yield Case("ite_disequality", assertions, proof, [("tested", bad)])
    yield close_row(
        "refl",
        ["(= x x)"],
        bad="(step tested (cl (= x y)) :rule refl)",
        label="refl_real",
    )
    yield close_row(
        "refl",
        ["(= a a)"],
        bad="(step tested (cl (= a b)) :rule refl)",
        label="refl_bool",
    )
    for rule, lit in [("true", "true"), ("false", "(not false)")]:
        yield close_row(
            rule, [lit], bad=f"(step tested (cl {opposite(lit)}) :rule {rule})"
        )
    pf = "(assume s (or a b (or c d) e f))\n(assume u (not a))\n(assume v (not b))\n(assume w (not (or c d)))\n(assume n (not e))\n(assume m (not f))\n(step tested (cl a b (or c d) e f) :rule or :premises (s))\n(step end (cl) :rule resolution :premises (tested u v w n m))\n"
    yield Case(
        "wide_or",
        [
            "(or a b (or c d) e f)",
            "(not a)",
            "(not b)",
            "(not (or c d))",
            "(not e)",
            "(not f)",
        ],
        pf,
        [("tested", pf.replace("(cl a b (or c d) e f)", "(cl a b c d e f)"))],
    )
    weighted = """(assume e (= x 0.0))
(assume b (> x 0.0))
(step tested (cl (not (= x 0.0)) (not (> x 0.0))) :rule la_generic :args ((- 1.0) 1.0))
(step end (cl) :rule resolution :premises (tested e b))
"""
    yield Case(
        "la_generic",
        ["(= x 0.0)", "(> x 0.0)"],
        weighted,
        [("tested", weighted.replace("(- 1.0)", "(- 2.0)"))],
    )


def equality_cases():
    for op in ("+", "-", "*", "/", "<", "<=", ">", ">=", "="):
        fixed = "2.0" if op in ("*", "/") else "z"
        yield comparison_case(op, ["x", fixed], ["y", fixed], 1)
    yield comparison_case("+", ["x", "z", "x"], ["y", "z", "y"], 2)
    yield prepared_discharge()


def mixed_case(seed):
    rng = random.Random(seed)
    yes = bool(rng.getrandbits(1))
    base = scope_case(yes)
    k, m, n = rng.sample(range(2, 10000), 3)
    guard = rng.choice(
        [
            "(and p a)",
            "(or b c)",
            "(=> a b)",
            "(xor c d)",
            "(ite p a b)",
            "(= a c)",
            f"(<= z {n}.0)",
        ]
    )
    values = {"p": guard, "x": f"(+ x {k}.0)", "y": f"(* {m}.0 y)"}

    def instantiate(text):
        return re.sub(r"\b[pxy]\b", lambda m: values[m[0]], text)

    step, mutation = rng.choice(base.mutations)
    return Case(
        str(seed),
        [instantiate(a) for a in base.assertions],
        instantiate(base.proof),
        [(step, instantiate(mutation))],
    )


def focused_cases():
    return [
        *gate_cases(),
        *structural_cases(),
        *equality_cases(),
        *boundary_cases(),
        *integration_cases(),
        scope_case(True),
        scope_case(False),
    ]


def original(case):
    decl = [f"(declare-const {v} Bool)" for v in "abcdefp"] + [
        f"(declare-const {v} Real)" for v in "xyz"
    ]
    decl += [
        f"(declare-const {v} Bool)"
        for v in sorted(set(re.findall(r"\bwide[0-9]+\b", case.proof)))
    ]
    return "\n".join(
        [
            "(set-logic QF_LRA)",
            *decl,
            *(f"(assert {a})" for a in case.assertions),
            "(check-sat)",
            "",
        ]
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("um", "axioms", "carcara", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--generated", type=int, default=0)
    parser.add_argument("--seed", type=int, default=32000)
    parser.add_argument("--shards", type=int, default=1)
    parser.add_argument("--shard", type=int, default=0)
    args = parser.parse_args()
    if args.generated < 0 or not 0 <= args.shard < args.shards:
        parser.error("invalid count or shard")
    args.output.mkdir(parents=True, exist_ok=True)
    failures = []
    report_name = f"shard-{args.shard}.csv" if args.generated else "results.csv"
    with (args.output / report_name).open("x") as report:
        writer = csv.writer(report)
        writer.writerow(
            (
                "case",
                "carcara",
                "kernel",
                "mutations",
                "error",
                "proof_sha256",
                "source_sha256",
            )
        )
        cases = (
            (
                mixed_case(args.seed + i)
                for i in range(args.shard, args.generated, args.shards)
            )
            if args.generated
            else focused_cases()
        )
        for case in cases:
            d = args.output / case.name
            d.mkdir()
            source, ch, pf, sol = (
                d / n
                for n in ("original.smt2", "challenge", "proof.alethe", "solution")
            )
            source.write_text(original(case))
            pf.write_text(case.proof)
            reference = kernel = ""
            mutations = 0
            try:
                reference = run([args.carcara, "check", pf, source]).strip()
                if reference != "valid":
                    raise ValueError(reference)
                run([args.um / "smt/build-lra-challenge", args.axioms, source, ch])
                command = [
                    args.um / "smt/prove-lra",
                    ch,
                    pf,
                    sol,
                    "--alethe",
                    "--cadical",
                    "/nonexistent",
                ]
                run(command)
                kernel = run([args.um / "check-solution", ch, sol]).strip()
                if kernel != "challenge proven":
                    raise ValueError(kernel)
                for i, (step, bad) in enumerate(case.mutations):
                    path = d / f"bad-{i}.alethe"
                    path.write_text(bad)
                    command[2:4] = [path, d / "bad.ump"]
                    diagnostic = run(command, 1)
                    if f"step {step}:" not in diagnostic:
                        raise ValueError(diagnostic)
                    mutations += 1
                error = ""
            except (RuntimeError, ValueError) as exc:
                error = str(exc)
                failures.append(case.name)
            writer.writerow(
                (
                    case.name,
                    reference,
                    kernel,
                    mutations,
                    error,
                    hashlib.sha256(pf.read_bytes()).hexdigest(),
                    hashlib.sha256(source.read_bytes()).hexdigest(),
                )
            )
            report.flush()
    if failures:
        raise SystemExit("Failed: " + ", ".join(failures))


if __name__ == "__main__":
    main()
