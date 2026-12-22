"""Exercise original-file proof checking for Core and linear Real applications."""

import argparse
import hashlib
import itertools
import json
import os
import random
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory


def cases(uf, n):
    bs = ["p", "q", "r", "s"][:n]
    xs = ["x", "y", "z", "w"][:n]
    for op, values, truth in [
        ("and", [True, True, False, True], False),
        ("or", [False, False, True, False], True),
        ("=>", [False, True, False, False], True),
        ("xor", [True, False, True, True], n == 4),
        ("=", [True, True, False, True], False),
        ("distinct", [True, False, True, False], False),
    ]:
        facts = [b if v else f"(not {b})" for b, v in zip(bs, values, strict=False)]
        term = f"({op} {' '.join(bs)})"
        yield f"bool-{op}", facts, term, truth
    yield "equal", ["(= x y)", "(not (= y z))"], f"(= {' '.join(xs)})", False
    yield "distinct", ["(= x z)"], f"(distinct {' '.join(xs)})", False
    yield (
        "nested",
        ["(= x z)", "p"],
        f"(let ((d (distinct {' '.join(xs)}))) (=> p d))",
        False,
    )
    if uf:
        yield (
            "choice",
            ["(= x z)", "(not (= x y))"],
            f"(= (f (ite (distinct {' '.join(xs)}) x y)) (f y))",
            True,
        )
        return
    for op in ("<", "<=", ">", ">="):
        yield op, [f"({op} x y)", f"(not ({op} y z))"], f"({op} {' '.join(xs)})", False
    for op, expected in [
        ("+", [13, 14]),
        ("-", [3, 2]),
        ("*", [48, 96]),
        ("/", [2, 1]),
    ]:
        rest = "2 2" if op == "/" else "2 3"
        if n == 4:
            rest += " 1" if op in ("+", "-") else " 2"
        yield f"real-{op}", ["(= x 8)"], f"(= ({op} x {rest}) {expected[n - 3]})", True


def parser_corners(uf):
    # Adapt the lexical categories and metadata in smtlib_parser_tests.cpp,
    # canonical_names_and_categories in smt_session_tests.cpp, and the
    # misleading command delimiters in parser_corpus_smoke.py.
    yield "shadow-quoted", ["p"], "(let ((|p| false)) (xor p true true))", False
    yield "shadow-bare", ["|p|"], "(let ((p false)) (xor |p| true true))", False
    yield "parallel", ["p"], "(let ((p false) (q |p|)) (=> q true |p|))", False
    yield "comment", ["p"], "(xor p ; ignored ) (check-sat)\r\n false true)", False
    yield "quoted-close", ["|a)|"], "(= |a)| true false)", False
    yield "quoted-head", ["|let|"], "(xor |let| true false)", False
    yield "macro", ["p"], "(xor saved false true)", False
    if uf:
        yield (
            "quoted-object",
            ["(= |+i| x)"],
            "(let ((?x |+i|)) (distinct ?x y x))",
            False,
        )
    else:
        yield "numeric-name", ["(= |17| 8)"], "(< 1 |17| 17)", True
        yield "decimal", ["(= x 0.001)"], "(<= 0.0 x 0.001 17.00)", True


def generated(uf, rng, i):
    # Change both arity and positions. Include repeated terms and make
    # truth depend on operands beyond the first two.
    n = rng.randint(3, 8)
    if not uf and i % 2 == 0:
        op = rng.choice(["*", "/", "+", "-"])
        factors = [rng.randint(1, 5) for _ in range(n - 1)]
        x = rng.randint(1, 100)
        expected = x
        for v in factors:
            if op == "/":
                x *= v
            elif op == "*":
                expected *= v
            elif op == "-":
                expected -= v
            else:
                expected += v
        rhs = str(expected) if expected >= 0 else f"(- {-expected})"
        term = f"(= ({op} x {' '.join(map(str, factors))}) {rhs})"
        return op, [f"(= x {x})"], term, True
    if not uf and i % 4 == 1:
        op = rng.choice(["<", ">", "<=", ">="])
        operands = rng.choices("xyzw", k=n)
        assignment = {x: rng.randrange(5) for x in "xyzw"}
        facts = [f"(= {x} {v})" for x, v in assignment.items()]
        values = [assignment[x] for x in operands]
        truth = all(
            {"<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[op]
            for a, b in itertools.pairwise(values)
        )
        return op, facts, f"({op} {' '.join(operands)})", truth
    op = rng.choice(["and", "or", "=>", "=", "xor"])
    assignment = {b: rng.choice([True, False]) for b in "pqrs"}
    operands = rng.choices(list(assignment), k=n)
    values = [assignment[b] for b in operands]
    truth = {
        "xor": sum(values) % 2 == 1,
        "and": all(values),
        "or": any(values),
        "=": len(set(values)) == 1,
        "=>": not all(values[:-1]) or values[-1],
    }[op]
    facts = [b if v else f"(not {b})" for b, v in assignment.items()]
    return op, facts, f"({op} {' '.join(operands)})", truth


def test(a, d, uf, facts, term, truth, unsat, row):
    source = d / "original.smt2"
    sort = "U" if uf else "Real"
    problem = [
        "(set-logic QF_UF)" if uf else "(set-logic QF_LRA)",
        "(set-info :source |source bytes|)",
    ]
    if uf:
        problem += ["(declare-sort U 0)", "(declare-fun f (U) U)"]
    problem += [f"(declare-const {x} {sort})" for x in "xyzw"]
    problem += [f"(declare-const {x} Bool)" for x in "pqrs"]
    if row.get("parser_corner"):
        problem += [
            '(set-info :notes "quoted ""; (check-sat)""")',
            "(set-info :category |two\nlines|)",
            "(declare-const |a)| Bool)",
            "(declare-const |let| Bool)",
            "(define-fun saved () Bool |p|)",
            "(declare-const |+i| U)" if uf else "(declare-const |17| Real)",
        ]
    problem += [
        f"(assert {x})" for x in [*facts, term if truth != unsat else f"(not {term})"]
    ]
    problem += ["(check-sat)", "(exit)"]
    data = ("\r\n".join(problem) + "\r\n").encode()
    source.write_bytes(data)
    row["sha256"] = hashlib.sha256(data).hexdigest()

    def run(stage, cmd, expected=None, reject=False):
        row["stage"] = stage
        p = subprocess.run(cmd, capture_output=True, timeout=45, check=False)
        if source.read_bytes() != data:
            raise ValueError("source changed")
        if reject:
            if p.returncode != 1 or b"Sanitizer" in p.stderr:
                raise ValueError("expected ordinary rejection")
        elif p.returncode or (expected and p.stdout.strip() != expected):
            raise ValueError((p.stdout + p.stderr).decode(errors="replace")[-550:])

    answer = b"unsat" if unsat else b"sat"
    run("reference", [a.reference, source], answer)
    run("ordinary", [a.solver, "--quiet", source], answer)
    proof, ch, sol = d / "full.alethe", d / "ch", d / "cert"
    cmd = [a.solver, "--quiet"]
    tool = a.um / "smt/translate-typed-uf"
    if uf:
        tool = a.translator or tool
        cmd += [
            "--no-uf-symmetry-breaking",
            "--export-preprocessing-lemmas",
            "--export-cnf-reduction=core",
            "--export-alethe-fragment",
            d / "pre",
        ]
    else:
        cmd += ["--export-alethe", proof]
    run("export", [*cmd, source], answer)
    if not unsat:
        if any(x.exists() for x in [proof, d / "pre", d / "pre.alethe"]):
            raise ValueError("SAT published output")
        return
    flags = ["--expand-let-bindings", "--apply-function-defs"]
    if uf:
        run(
            "complete",
            [
                tool,
                "--complete",
                source,
                d / "pre.alethe",
                a.cadical,
                proof,
                "--refine-with",
                a.solver,
            ],
        )
        run(
            "challenge",
            [a.um / "smt/build-typed-challenge", a.ax, source, ch, "--typed-source"],
        )
        replay = [tool, source, proof, ch, sol, "--raw"]
    else:
        flags.append("--allow-int-real-subtyping")
        run("challenge", [a.um / "smt/build-lra-challenge", a.finitary, source, ch])
        replay = [
            a.um / "smt/prove-typed-lra",
            ch,
            proof,
            sol,
            "--alethe",
            "--cadical",
            "/nonexistent",
        ]
    row["proof"] = hashlib.sha256(proof.read_bytes()).hexdigest()
    run("replay", replay)
    run("kernel", [a.um / "check-solution", ch, sol], b"challenge proven")
    row["kernel"] = True
    if uf and ":rule equiv1 " in proof.read_text():
        altered = d / "bad"
        altered.write_text(
            proof.read_text().replace(":rule equiv1 ", ":rule equiv2 ", 1)
        )
        run(
            "mutation", [tool, source, altered, ch, d / "bad.ump", "--raw"], reject=True
        )
        if (d / "bad.ump").exists():
            raise ValueError("published damaged proof")
        row["mutation_rejected"] = True
    if row["name"] == "real-/":
        # In the fixed cases x/4 and x/8 cannot equal 2*x identically.
        text, count = re.subn(
            r"(\(cl \(= [^ ()]+ )[^ ()]+(\)\) :rule poly_simp\))",
            r"\g<1>(* 2.0 x)\g<2>",
            proof.read_text(),
            count=1,
        )
        if count != 1:
            raise ValueError("missing quotient identity")
        altered = d / "bad-product.alethe"
        altered.write_text(text)
        run(
            "mutation",
            [*replay[:2], altered, d / "bad-product.ump", *replay[4:]],
            reject=True,
        )
        run("mutation", [a.carcara, "check", *flags, altered, source], reject=True)
        row["bad_factor_rejected_by_both"] = True
    if not uf and "n" in row:
        for rule, wrong in [
            ("nary_elim", "distinct_elim"),
            ("distinct_elim", "nary_elim"),
        ]:
            text = proof.read_text()
            if f":rule {rule})" in text:
                altered = d / "bad.alethe"
                altered.write_text(text.replace(f":rule {rule})", f":rule {wrong})", 1))
                run(
                    "mutation",
                    [*replay[:2], altered, d / "bad.ump", *replay[4:]],
                    reject=True,
                )
                row["mutation_rejected"] = True
                break
    run("carcara", [a.carcara, "check", *flags, proof, source], b"valid")


def plans(args):
    if args.parser_corners:
        for uf in (False, True):
            for name, facts, term, truth in parser_corners(uf):
                for unsat in (False, True):
                    yield (
                        {
                            "logic": "uf" if uf else "lra",
                            "name": name,
                            "unsat": unsat,
                            "parser_corner": True,
                        },
                        facts,
                        term,
                        truth,
                    )
        return
    if args.seed is not None:
        rng = random.Random(args.seed)
        for i in range(100):
            uf = i >= 50
            name, facts, term, truth = generated(uf, rng, i)
            yield (
                {
                    "logic": "uf" if uf else "lra",
                    "seed": args.seed,
                    "case": i,
                    "name": name,
                    "unsat": rng.choice([True, False]),
                },
                facts,
                term,
                truth,
            )
        return
    for uf in (False, True):
        for n in (3, 4):
            for name, facts, term, truth in cases(uf, n):
                for unsat in (False, True):
                    yield (
                        {
                            "logic": "uf" if uf else "lra",
                            "n": n,
                            "name": name,
                            "unsat": unsat,
                        },
                        facts,
                        term,
                        truth,
                    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in [
        "solver",
        "reference",
        "um",
        "ax",
        "finitary",
        "cadical",
        "carcara",
        "out",
        "translator",
    ]:
        parser.add_argument("--" + name, type=Path, required=name != "translator")
    suite = parser.add_mutually_exclusive_group()
    suite.add_argument("--seed", type=int)
    suite.add_argument("--parser-corners", action="store_true")
    args = parser.parse_args()
    if not os.getenv("SLURM_JOB_ID"):
        parser.error("requires SLURM")
    args.out.mkdir(parents=True)
    failed = 0
    with (args.out / "results.jsonl").open("x", buffering=1) as results:
        for row, facts, term, truth in plans(args):
            uf = row["logic"] == "uf"
            unsat = row["unsat"]
            with TemporaryDirectory() as tmp:
                try:
                    test(args, Path(tmp), uf, facts, term, truth, unsat, row)
                    row["stage"] = "pass"
                except (
                    OSError,
                    ValueError,
                    subprocess.TimeoutExpired,
                ) as e:
                    import shutil

                    shutil.copytree(tmp, args.out / str(failed))
                    row["error"] = str(e)
                    failed += 1
                print(json.dumps(row), file=results)
    if failed:
        raise SystemExit(f"{failed} checks failed")


if __name__ == "__main__":
    main()
