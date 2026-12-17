"""Replay QF_LRA native proofs and check their satisfiable side-condition controls."""

import argparse
import json
import os
import re
from pathlib import Path

from compare_carcara import check
from conditional import CASES
from gaussian import digest, invoke


def cases():
    booleans = "".join(f"(declare-const {name} Bool)\n" for name in "cpabd")
    for name, before, after, altered in CASES:
        yield (
            name,
            booleans,
            [f"(not (= {before} {after}))"],
            [f"(not (= {altered} {after}))"],
        )

    mixed = booleans + "".join(f"(declare-const {name} Real)\n" for name in "xyzw")
    branch = "(= x (ite c (ite p 1 2) 3))"
    first = "(and (= x z) (= y z))"
    second = "(and (= x w) (= y w))"
    for name, original, changed in [
        (
            "nested-real",
            ["c", "(not p)", branch, "(< x 2)"],
            ["c", "p", branch, "(< x 2)"],
        ),
        (
            "case-chain",
            [f"(or {first} {second})", "(< x y)"],
            [f"(or {first} (= x w))", "(< x y)"],
        ),
        (
            "case-equality",
            ["(or (and (= x y) c) (and (= x y) p))", "(< x y)"],
            ["(or (and (= x y) c) p)", "(< x y)"],
        ),
        (
            "one-sided-positive",
            ["(or (and (> x 2) c) p)", "(not c)", "(not p)"],
            ["(or (and (> x 2) c) p)", "(not c)"],
        ),
        (
            "one-sided-negative",
            ["(not (and (or (< x 2) c) p))", "c", "p"],
            ["(not (and (or (< x 2) c) p))", "p"],
        ),
        (
            "signed-strict",
            ["(not (<= (- x y) 1))", "(>= y (- x 1))"],
            ["(not (< (- x y) 1))", "(>= y (- x 1))"],
        ),
    ]:
        yield name, mixed, original, changed


def domain_cases():
    declarations = "".join(f"(declare-const {x} Real)\n" for x in "xab") + "".join(
        f"(declare-const {x} Bool)\n" for x in "pq"
    )
    rows = [
        "(not (= a b))",
        "(or (= x a) (= x b))",
        "(or p (= x a))",
        "(or (not p) (= x a))",
        "(or q (= x b))",
        "(or (not q) (= x b))",
    ]
    yield (
        "domain-one",
        declarations,
        ["(and " + " ".join(rows) + ")"],
        ["(and " + " ".join(rows[1:]) + ")"],
    )
    yield "domain-separate", declarations, rows, rows[1:]


def definition_cases():
    declarations = "".join(f"(declare-const {x} Real)\n" for x in "xyab") + "".join(
        f"(declare-const {x} Bool)\n" for x in "pqr"
    )

    def asserted_by_cases(atom, guard):
        return [f"(or {guard} {atom})", f"(or (not {guard}) {atom})"]

    domains = ["(not (= a b))", "(or (= x a) (= x b))", "(or (= y a) (= y b))"]
    for name, equal, choice in [
        ("domain-different", "(= x y)", "(= y b)"),
        ("domain-same", "(not (= x y))", "(= y a)"),
    ]:
        rows = (
            domains + asserted_by_cases(equal, "p") + asserted_by_cases("(= x a)", "q")
        )
        rows += asserted_by_cases(choice, "r")
        changed = rows[1:] if name == "domain-different" else rows[:-2]
        yield (
            name,
            declarations,
            ["(and " + " ".join(rows) + ")"],
            ["(and " + " ".join(changed) + ")"],
        )


def interval_cases():
    declarations = "(declare-const g Bool)" + "".join(
        f"(declare-const {x} Real)" for x in "xyz"
    )
    for name, rows in [
        ("strict", ["(< (+ x y) 5)", "(>= y 2)", "(>= x 3)"]),
        ("chained", ["(<= (+ x y) 5)", "(<= (- z y) 2)", "(>= z 4)", "(> x 3)"]),
        ("survivor", ["(<= (+ x y) 5)", "(>= y 2)", "(or (> x 3) g)", "(not g)"]),
    ]:
        yield (
            name,
            declarations,
            rows + ["(<= x 100)"],
            rows[:1] + rows[2:] + ["(<= x 100)"],
        )


def check_case(path, declarations, original, changed):
    um = Path(os.environ["UM"])
    carcara = [
        os.environ["CARCARA"],
        "check",
        "--allow-int-real-subtyping",
        "--expand-let-bindings",
        "--apply-function-defs",
    ]
    proof = path / "proof"
    solution = path / "solution"
    receipt = {}
    for verdict, rows in [("unsat", original), ("sat", changed)]:
        source = path / (verdict + ".smt2")
        source.write_text(
            "(set-logic QF_LRA)\n"
            + declarations
            + "".join(f"(assert {row})\n" for row in rows)
            + "(check-sat)\n"
        )
        receipt[verdict + "_sha256"] = digest(source)
        destination = proof if verdict == "unsat" else path / "other"
        reference = invoke([os.environ["Z3"], source], path / (verdict + ".ref"))
        result = invoke(
            [os.environ["PRIMO"], "--export-alethe", destination, source],
            path / (verdict + ".out"),
        )
        if reference.strip() != verdict or result.strip() != verdict:
            raise ValueError(f"{source}: {reference!r} / {result!r}")
        challenge = path / (verdict + ".challenge")
        invoke(
            [um / "smt/build-lra-challenge", os.environ["AXIOMS"], source, challenge],
            path / (verdict + ".build"),
        )
        kernel = [um / "check-solution", challenge, solution]
        if verdict == "sat":
            if destination.exists():
                raise ValueError("export published a proof on SAT")
            invoke([*carcara, proof, source], path / "negative.carcara", False)
            invoke(kernel, path / "negative.kernel", False)
            continue
        if check(carcara, proof, source, path, "independent")["status"] != "valid":
            raise ValueError("Carcara did not validate the proof")
        invoke(
            [
                um / "smt/prove-lra",
                challenge,
                proof,
                solution,
                "--alethe",
                "--cadical",
                "/nonexistent",
            ],
            path / "elaboration",
        )
        if invoke(kernel, path / "positive.kernel").strip() != "challenge proven":
            raise ValueError("kernel did not prove the original challenge")
        if path.name == "nested-real":
            lines = proof.read_text().splitlines(keepends=True)
            inner = next(
                i
                for i, line in enumerate(lines)
                if line.startswith("(define-fun ") and "(ite p " in line
            )
            name = lines[inner].split()[1]
            outer = next(
                i
                for i, line in enumerate(lines)
                if line.startswith("(define-fun ") and f"(ite c {name} " in line
            )
            if inner >= outer:
                raise ValueError("invalid dependency order in original proof")
            lines[inner], lines[outer] = lines[outer], lines[inner]
            corrupted = path / "forward-definition.alethe"
            corrupted.write_text("".join(lines))
            invoke([*carcara, corrupted, source], path / "forward.carcara", False)
            invoke(
                [
                    um / "smt/prove-lra",
                    challenge,
                    corrupted,
                    path / "bad-solution",
                    "--alethe",
                    "--cadical",
                    "/nonexistent",
                ],
                path / "forward.elaborator",
                False,
            )
        if path.name == "survivor":
            text = proof.read_text()
            pattern = r":rule la_generic :args \(1\.0 1\.0 1\.0\)"
            damaged, matches = re.subn(
                pattern, ":rule la_generic :args (1.0 2.0 1.0)", text
            )
            if matches != 1:
                raise ValueError("expected one three-row interval implication")
            corrupted = path / "wrong-bound-weight.alethe"
            corrupted.write_text(damaged)
            invoke([*carcara, corrupted, source], path / "weight.carcara", False)
            invoke(
                [
                    um / "smt/prove-lra",
                    challenge,
                    corrupted,
                    path / "bad-solution",
                    "--alethe",
                    "--cadical",
                    "/nonexistent",
                ],
                path / "weight.elaborator",
                False,
            )
        if path.name in {"case-chain", "domain-one", "domain-different", "domain-same"}:
            lines = proof.read_text().splitlines(keepends=True)
            # The different-values proof also has an AMO step. Its final
            # transitivity step transports a choice along x = y.
            edge = [
                i for i, line in enumerate(lines) if ":rule eq_transitive)" in line
            ][-1]
            del lines[edge]
            corrupted = path / "missing-transitivity.alethe"
            corrupted.write_text("".join(lines))
            invoke([*carcara, corrupted, source], path / "missing.carcara", False)
            invoke(
                [
                    um / "smt/prove-lra",
                    challenge,
                    corrupted,
                    path / "bad-solution",
                    "--alethe",
                    "--cadical",
                    "/nonexistent",
                ],
                path / "missing.elaborator",
                False,
            )
    return receipt | {
        "passed": True,
        "proof_bytes": proof.stat().st_size,
        "proof_sha256": digest(proof),
        "rules": sorted(set(re.findall(r":rule (\w+)", proof.read_text()))),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--domain", action="store_true", help="exercise native finite-domain AMO"
    )
    modes.add_argument(
        "--interval",
        action="store_true",
        help="exercise an interval-enabled native exporter",
    )
    modes.add_argument(
        "--definitions",
        action="store_true",
        help="exercise opt-in equality definitions",
    )
    args = parser.parse_args()
    args.out.mkdir(parents=True)
    failures = 0
    selected = cases()
    if args.definitions:
        selected = definition_cases()
    elif args.domain:
        selected = domain_cases()
    elif args.interval:
        selected = interval_cases()
    for name, declarations, original, changed in selected:
        directory = args.out / name
        directory.mkdir()
        try:
            result = check_case(directory, declarations, original, changed)
        except (ValueError, RuntimeError) as error:
            result = {"passed": False, "error": str(error)}
            failures += 1
        (directory / "receipt.json").write_text(json.dumps(result) + "\n")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
