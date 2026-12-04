#!/usr/bin/env python3
"""Check bounded original-source prefix cases with Z3 and the uM kernel."""

import argparse
import json
import os
import random
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory


def problem(rng, index):
    count = rng.randint(2, 5)
    names = [f"p{index}_{j}" for j in range(count)]
    rng.shuffle(names)
    a, b = names[:2]
    family = index % 10
    arithmetic = family in (0, 3)
    decls = [(n, "Bool") for n in names]
    if arithmetic:
        x, y = f"x{index}", f"y{index}"
        decls.extend([(x, "Real"), (y, "Real")])
        if rng.randrange(2):
            x, y = y, x
        assertions = [f"(= {x} {y})", f"(not (<= {y} {x}))"]
        if family == 3:
            z = f"z{index}"
            decls.append((z, "Real"))
            last = f"(< {z} {x})" if rng.randrange(2) else f"(not (<= {x} {z}))"
            assertions = [f"(= {x} {y})", f"(<= {y} {z})", last]
    elif family == 1:
        spare = f"q{index}"
        decls.append((spare, "Bool"))
        gate = "(and " + " ".join(names) + ")"
        assertions = [f"(or {gate} {spare})", f"(not {spare})", f"(not {a})"]
    elif family == 2:
        assertions = [f"(not (or {a} true))"]
    else:
        x, y, z, w = (f"{n}{index}" for n in "xyzw")
        decls.extend((n, "Real") for n in (x, y, z, w))
        if rng.randrange(2):
            x, y = y, x
        if family == 4:
            eq = f"(= {x} {y})"
            assertions = [eq, f"(<= {x} {z})", f"(<= {z} {w})", f"(< {w} {y})"]
        elif family == 5:
            k = rng.choice(("2", "3", "0.5", "1.5"))
            assertions = [
                f"(<= (+ (* {k} {x}) {w}) (+ (* {k} {y}) {w}))",
                f"(<= {y} {z})",
                f"(< {z} {x})",
            ]
        elif family == 6:
            assertions = [f"(< (+ {x} {y}) (+ {y} {x}))"]
        elif family == 7:
            assertions = [f"(<= (ite {a} {x} {y}) {z})", f"(< {z} {x})", f"(< {z} {y})"]
        elif family == 8:
            spare = f"spare{index}"
            decls.append((spare, "Bool"))
            assertions = [
                f"(or (ite {a} {b} (not {b})) {spare})",
                f"(or (not {a}) (not {b}))",
                f"(or {a} {b})",
                f"(or (not {spare}) {a})",
                f"(or (not {spare}) (not {a}))",
            ]
        else:
            paths = [f"(and (= {x} {mid}) (= {y} {mid}))" for mid in (z, w)]
            if rng.randrange(2):
                paths.reverse()
            end = f"end{index}"
            decls.append((end, "Real"))
            assertions = [
                f"(or {' '.join(paths)})",
                f"(<= {y} {end})",
                f"(< {end} {x})",
            ]
    if rng.randrange(2):
        assertions.pop(rng.randrange(len(assertions)))
    assertions += [f"(or {b} (not {b}))"] * rng.randrange(3)
    rng.shuffle(decls)
    rng.shuffle(assertions)
    return "\n".join(
        [
            "(set-logic QF_LRA)",
            *(f"(declare-const {n} {s})" for n, s in decls),
            *(f"(assert {a})" for a in assertions),
            "(check-sat)",
            "",
        ]
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("solver", "reference", "um", "cadical", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--count", type=int, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    totals = Counter(
        dict.fromkeys(
            (
                "pass",
                "sat",
                "unsat",
                "wrong_answer",
                "crash",
                "invalid_proof",
                "parser_error",
                "timeout",
                "unsupported",
                "reference_disagreement",
            ),
            0,
        )
    )

    def run(cmd):
        p = subprocess.run(cmd, check=False, capture_output=True, timeout=60, text=True)
        if p.returncode:
            raise RuntimeError(f"{cmd[0]} returned {p.returncode}: {p.stderr[-1000:]}")
        return p.stdout.strip() + "\n" + p.stderr.strip()

    rng = random.Random(args.seed)
    with TemporaryDirectory() as work:
        d = Path(work)
        source, prefix, axioms, challenge, solution = [
            d / n for n in ("source", "prefix", "axioms", "challenge", "proof")
        ]
        run([args.um / "build-axioms", "--fragment", "finitary", axioms])
        for i in range(args.count):
            source.write_text(problem(rng, i))
            prefix.unlink(missing_ok=True)
            category = "reference_disagreement"
            try:
                expected = run([args.reference, "-smt2", source]).splitlines()[0]
                if expected not in ("sat", "unsat"):
                    raise ValueError(f"reference: {expected}")
                category = "crash"
                actual = run(
                    [
                        args.solver,
                        "--quiet",
                        "--preprocessing-mode=basic"
                        if i % 10 >= 4
                        else "--preprocessing-mode=off",
                        *(
                            ["--arithmetic-atom-canonicalization"]
                            if i % 10 in (5, 6)
                            else []
                        ),
                        "--export-source-prefix",
                        prefix,
                        source,
                    ]
                ).splitlines()[0]
                category = "unsupported" if actual == "unsupported" else "wrong_answer"
                if actual != expected or prefix.exists() != (actual == "unsat"):
                    raise ValueError(
                        f"Primo {actual}, Z3 {expected}, prefix {prefix.exists()}"
                    )
                if actual == "unsat":
                    category = "parser_error"
                    run(
                        [args.um / "smt/build-lra-challenge", axioms, source, challenge]
                    )
                    category = "invalid_proof"
                    replay = run(
                        [
                            args.um / "smt/prove-lra",
                            challenge,
                            prefix,
                            solution,
                            "--source-prefix",
                            "--cadical",
                            args.cadical,
                        ]
                    )
                    if "challenge proven" not in run(
                        [args.um / "check-solution", challenge, solution]
                    ):
                        raise ValueError("missing kernel verdict")
                    if i % 10 == 3:
                        if "arithmetic theorem at LRAT input" not in replay:
                            raise ValueError(
                                "mixed instance did not consume its theory theorem"
                            )
                        totals["mixed_unsat"] += 1
                    if i % 10 >= 4:
                        family, marker = {
                            4: ("substitution", "Source substitution:"),
                            5: ("normalization", "checked Boolean/affine entailment"),
                            6: ("early_affine", "checked early source entailment"),
                            7: ("real_ite", "arithmetic theorem"),
                            8: ("boolean_ite", "checked Boolean/affine entailment"),
                            9: ("branch_order", "Source cases: clause"),
                        }[i % 10]
                        # Assertion order and SAT simplification can bypass a pass.
                        # Count actual proof mechanisms separately from family verdicts.
                        totals[
                            family + ("_used" if marker in replay else "_bypassed")
                        ] += 1
                totals["pass"] += 1
                totals[actual] += 1
            except (ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
                if isinstance(exc, subprocess.TimeoutExpired):
                    category = "timeout"
                totals[category] += 1
                (args.out / f"case-{i}.smt2").write_bytes(source.read_bytes())
                if prefix.exists():
                    (args.out / f"case-{i}.prefix").write_bytes(prefix.read_bytes())
                (args.out / f"case-{i}.error").write_text(str(exc))
                break
    report = {
        "seed": args.seed,
        "requested": args.count,
        "job": os.getenv("SLURM_JOB_ID"),
        "counts": totals,
    }
    (args.out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    if totals["pass"] != args.count:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
