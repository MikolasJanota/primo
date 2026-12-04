#!/usr/bin/env python3
"""Check signed Primo clauses against independent original QF_LRA challenges."""

import argparse
import copy
import os
import subprocess
from pathlib import Path

from check_lra_certificate import parse, spelling


def fixed_suffix(cadical, prefix, run):
    """Produce LRAT once, then require byte-identical DIMACS on every replay."""
    _, bindings, clauses, *theory = parse(prefix.read_text())
    rows = clauses[1:] + ([lemma[1] for lemma in theory[0][1:]] if theory else [])
    cnf = prefix.with_suffix(".cnf")
    variables = [
        b for b in bindings[1:] if not (isinstance(b, list) and b[0] == ":define-real")
    ]
    lines = [f"p cnf {len(variables)} {len(rows)}"]
    lines.extend(" ".join([*clause[1:], "0"]) for clause in rows)
    cnf.write_text("\n".join(lines) + "\n")
    trace = prefix.with_suffix(".lrat")
    run(
        prefix.stem + "-cadical",
        [cadical, "-q", "-n", "--lrat", "--no-binary", "--no-factor", cnf, trace],
        code=20,
    )
    replay = prefix.with_suffix(".replay")
    replay.write_text("""#!/usr/bin/env python3
from pathlib import Path
import shutil
import sys
fixture = Path(__file__)
if Path(sys.argv[-2]).read_bytes() != fixture.with_suffix(".cnf").read_bytes():
    sys.exit("source replay changed the prepared DIMACS")
shutil.copyfile(fixture.with_suffix(".lrat"), sys.argv[-1])
sys.exit(20)
""")
    replay.chmod(0o755)
    return replay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("solver", "um", "cadical", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    fixtures = Path(__file__).resolve().parents[1] / "benchmarks/smoke/source-prefix"
    um = args.um.resolve()
    out = args.out.resolve()
    solver = args.solver.resolve()
    cadical = args.cadical.resolve()

    def run(label, cmd, *, marker=None, reject=False, code=0):
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=120, check=False
        )
        output = result.stdout + result.stderr
        (out / (label + ".log")).write_text(output)
        if (result.returncode != code) != reject or result.returncode < 0:
            raise RuntimeError(f"{label} exited {result.returncode}: {output[-1000:]}")
        if marker is not None and marker not in output:
            raise RuntimeError(f"{label} missing {marker!r}: {output[-1000:]}")

    axioms = out / "axioms.umd"
    run("axioms", [um / "build-axioms", "--fragment", "finitary", axioms])
    broader = {
        "nested-ite": ("arithmetic theorem", "(assert (< z $primo_ite_0))"),
        "forced-equality": ("Boolean-forced equality", "(assert (not b))"),
        "monotone": ("Source substitution:", "(assert (= x y))"),
        "early-positive": (
            "checked early source entailment",
            "(assert (<= (+ x 1) x))",
        ),
        "early-negative": ("checked early source entailment", "(assert (< (+ x 1) x))"),
        "substitution": ("Source substitution:", "(assert (= x y))"),
        "boolean-ite": (
            "checked Boolean/affine entailment",
            "(assert (or (ite p q (not q)) spare))",
        ),
        "term-ite": ("arithmetic theorem", "(assert (< z x))"),
        "affine": (
            "checked Boolean/affine entailment",
            "(assert (<= (+ (* 2 x) z) (+ (* 2 y) z)))",
        ),
        "early-affine": (
            "checked early source entailment",
            "(assert (< (+ x y) (+ y x)))",
        ),
    }
    for name in ("order", "gate", "early", "mixed", "mixed-branches", *broader):
        source = fixtures / (name + ".smt2")
        prefix = out / (name + ".prefix")
        challenge = out / (name + ".umd")
        solution = out / (name + ".ump")
        build = um / "smt/build-lra-challenge"
        prove = um / "smt/prove-lra"

        early = name == "early" or name.startswith("early-")
        run(
            name + "-export",
            [
                solver,
                "--quiet",
                "--preprocessing-mode=auto"
                if name == "monotone"
                else "--preprocessing-mode=basic"
                if name in broader
                else "--preprocessing-mode=off",
                *(
                    ["--arithmetic-atom-canonicalization"]
                    if name == "affine" or name.startswith("early-")
                    else []
                ),
                *(["--stats", "--monotone-elimination"] if name == "monotone" else []),
                "--export-cnf-reduction=core",
                "--export-source-prefix",
                prefix,
                source,
            ],
            marker="unsat",
        )
        sat = (
            fixed_suffix(cadical, prefix, run)
            if not early
            else out / "no-SAT-executable"
        )
        tail = ["--source-prefix", "--cadical", sat]
        negative_solution = out / (name + "-rejected.ump")
        run(name + "-build", [build, axioms, source, challenge])
        run(
            name + "-prove",
            [prove, challenge, prefix, solution, *tail],
            marker=broader[name][0]
            if name in broader
            else {
                "order": "source projection",
                "gate": "Boolean theorem",
                "early": "direct preprocessing contradiction",
                "mixed": "arithmetic theorem",
                "mixed-branches": "arithmetic theorem",
            }[name],
        )
        run(
            name + "-kernel",
            [um / "check-solution", challenge, solution],
            marker="challenge proven",
        )

        if name == "monotone":
            log = (out / (name + "-export.log")).read_text()
            if (
                ":preprocessing.monotone-elimination.variables 1" not in log
                or "unused" in prefix.read_text()
            ):
                raise RuntimeError(
                    "expected elimination of the one-sided Real variable"
                )
        if name == "nested-ite":
            doc = parse(prefix.read_text())
            inner, outer = doc[1][1:3]
            if (
                inner[2] != ["ite", "q", "x", "$primo_ite_0"]
                or outer[2] != ["ite", "p", inner[1], "y"]
                or len({inner[1], outer[1], "$primo_ite_0"}) != 3
            ):
                raise RuntimeError("expected ordered, fresh, shared Real definitions")
            doc[1][1:3] = [outer, inner]
            invalid = out / "forward-definition.prefix"
            invalid.write_text(spelling(doc))
            run(
                "forward-definition",
                [prove, challenge, invalid, negative_solution, *tail],
                reject=True,
                marker="undeclared symbol",
            )
        if name == "term-ite":
            doc = parse(prefix.read_text())
            definition = doc[1][1]
            if doc[0] != "primo-source-prefix-v3" or definition[2] != [
                "ite",
                "p",
                "x",
                "y",
            ]:
                raise RuntimeError("fresh Real name missing its source definition")
            for label, replacement, diagnostic in (
                ("shadow", "x", "expected fresh name"),
                ("unbound", "unknown-source-value", "undeclared symbol"),
                ("wrong-sort", "p", "sort"),
            ):
                corrupt = copy.deepcopy(doc)
                if label == "shadow":
                    corrupt[1][1][1] = replacement
                elif label == "wrong-sort":
                    corrupt[1][1][2] = ["ite", "p", "p", "p"]
                else:
                    corrupt[1][1][2][2] = replacement
                invalid = out / (name + "-" + label + ".prefix")
                invalid.write_text(spelling(corrupt))
                run(
                    name + "-" + label,
                    [prove, challenge, invalid, negative_solution, *tail],
                    reject=True,
                    marker="expected Real expression"
                    if label == "wrong-sort"
                    else diagnostic,
                )
            corrupt = copy.deepcopy(doc)
            corrupt[1][1][2][2:] = ["y", "x"]
            invalid = out / "swapped-ite.prefix"
            invalid.write_text(spelling(corrupt))
            run(
                "swapped-ite",
                [prove, challenge, invalid, negative_solution, *tail],
                reject=True,
                marker="cannot justify",
            )
        if name.startswith("mixed"):
            _, bindings, inputs, theory = doc = parse(prefix.read_text())
            bound = str(bindings.index(["<=", "x", "y"]))
            proof_log = (out / (name + "-prove.log")).read_text()
            source_id = inputs.index(["clause", bound]) - 1
            if f"input.{source_id}: source projection" not in proof_log:
                raise RuntimeError(
                    "trace did not consume the bound derived from source equality"
                )
            if len(theory) != (2 if name == "mixed" else 3):
                raise RuntimeError("unexpected retained conflict count")
            for i, _ in enumerate(theory[1:]):
                if (
                    f"lemma.{i}: arithmetic theorem at LRAT input {len(inputs) + i}"
                    not in proof_log
                ):
                    raise RuntimeError("trace omitted a required arithmetic theorem")
            # Leave every DIMACS byte intact while corrupting the weighted sum.
            corrupt = copy.deepcopy(doc)
            corrupt[3][1][2][-1][0] = "2.0"
            invalid = out / (name + "-weight.prefix")
            invalid.write_text(spelling(corrupt))
            run(
                name + "-bad-weight",
                [prove, challenge, invalid, negative_solution, *tail],
                reject=True,
                marker="weighted variables do not cancel",
            )
            corrupt = copy.deepcopy(doc)
            row = corrupt[3][1][1]
            row[1] = str(-int(row[1]))
            invalid = out / (name + "-sign.prefix")
            invalid.write_text(spelling(corrupt))
            run(
                name + "-bad-sign",
                [prove, challenge, invalid, negative_solution, *tail],
                reject=True,
                marker="signed literal differs from Alethe conclusion",
            )

        if name == "mixed":
            # Give an unused reverse bound zero weight and put it first in the
            # final clause. The checker must retain that literal in the theorem.
            extended = copy.deepcopy(doc)
            lemma = extended[3][1]
            reverse = bindings.index(["<=", "y", "x"])
            extra = ["not", bindings[reverse]]
            original = lemma[2][2][1:]
            lemma[1].insert(1, str(-reverse))
            lemma[2][1] = "lemma.0.sum"
            lemma.extend(
                [
                    [
                        "step",
                        "lemma.0.weak",
                        ["cl", *original, extra],
                        ":rule",
                        "weakening",
                        ":premises",
                        ["lemma.0.sum"],
                    ],
                    [
                        "step",
                        "lemma.0",
                        ["cl", extra, *original],
                        ":rule",
                        "reordering",
                        ":premises",
                        ["lemma.0.weak"],
                    ],
                ]
            )
            variant = out / "mixed-extra-bound.prefix"
            variant.write_text(spelling(extended))
            fixed = fixed_suffix(cadical, variant, run)
            proof = out / "mixed-extra-bound.ump"
            run(
                "mixed-extra-bound-prove",
                [
                    prove,
                    challenge,
                    variant,
                    proof,
                    "--source-prefix",
                    "--cadical",
                    fixed,
                ],
                marker="arithmetic theorem",
            )
            run(
                "mixed-extra-bound-kernel",
                [um / "check-solution", challenge, proof],
                marker="challenge proven",
            )

        if name == "gate":
            doc = parse(prefix.read_text())
            gate = doc[1].index(["and", "a", "b"])
            clause = doc[2].index(["clause", str(-gate), str(doc[1].index("a"))])
            if (
                f"input.{clause - 1}: Boolean theorem"
                not in (out / "gate-prove.log").read_text()
            ):
                raise RuntimeError("LRAT did not consume the conjunction projection")
            # Invert the meaning of the proxy. The DIMACS and LRAT suffix are identical.
            doc[1][gate] = ["not", doc[1][gate]]
            invalid = out / "opposite-proxy.prefix"
            invalid.write_text(spelling(doc))
            run(
                "opposite-proxy",
                [prove, challenge, invalid, negative_solution, *tail],
                reject=True,
                marker="cannot justify prepared clause",
            )
            invalid = out / "unbound-literal.prefix"
            doc[2][clause][1] = str(len(doc[1]))
            invalid.write_text(spelling(doc))
            run(
                "unbound-literal",
                [prove, challenge, invalid, negative_solution, *tail],
                reject=True,
                marker="unbound source-prefix literal",
            )
        else:
            weakened = out / (name + "-weakened.smt2")
            old = (
                broader[name][1]
                if name in broader
                else (
                    "(assert (not (or a true)))"
                    if name == "early"
                    else "(assert (= x y))"
                )
            )
            if old not in source.read_text():
                raise RuntimeError(f"{name}: weakening premise absent")
            weakened.write_text(source.read_text().replace(old, "(assert true)"))
            weaker = out / (name + "-weakened.umd")
            run(name + "-weaken", [build, axioms, weakened, weaker])
            run(
                name + "-weakened-kernel",
                [um / "check-solution", weaker, solution],
                reject=True,
            )
            run(
                name + "-weakened-prover",
                [prove, weaker, prefix, negative_solution, *tail],
                reject=True,
                marker="cannot justify" if not early else "tautology",
            )
    print(
        "All source challenges and rejection checks passed",
        os.getenv("SLURM_JOB_ID", ""),
    )


if __name__ == "__main__":
    main()
