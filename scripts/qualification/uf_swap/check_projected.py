"""Check Primo's projected conjunction proofs against the original typed challenge."""

import hashlib
import os
import random
import re
import sys
from pathlib import Path

from qualify_export import run


def generated(rng, index, sat):
    names = [f"x{index}", f"y{index}", f"t{index}"]
    rng.shuffle(names)
    a, b, t = names
    declarations = [f"(declare-fun {name} () U)" for name in names]
    rng.shuffle(declarations)
    domain = f"(or (= {t} {a}) (= {t} {b}))"
    clauses = [domain, f"(not (= p (f {a} {a})))"]
    if not sat:
        clauses.append(f"(not (= p (f {b} {b})))")
    rng.shuffle(clauses)
    return "\n".join(
        [
            "(set-logic QF_UF)",
            "(declare-sort U 0)",
            *declarations,
            "(declare-fun f (U U) U)",
            f"(assert (let ((p (f {t} {t}))) (and (distinct {a} {b}) {' '.join(clauses)})))",
            "(check-sat)",
            "",
        ]
    )


def mutants(data):
    for pattern, replacement in [
        (r"(step cmp .*?\(not \(= )c_0", r"\1c_1"),
        (r":premises \(cmp\)", ":premises (source)"),
        (r":args \(0\)", ":args (1)"),
        (
            r"\(= primo!value0 primo!value0\)\) :rule refl",
            "(= primo!value0 primo!value1)) :rule refl",
        ),
        (r"(:rule cong :premises \()([^ )]+) ([^ )]+)\)", r"\1\3 \2)"),
        (r"(:rule trans :premises \()([^ )]+) ([^ )]+)\)", r"\1\3 \2)"),
    ]:
        changed = re.sub(pattern, replacement, data, count=1)
        if changed == data:
            raise RuntimeError(pattern)
        yield changed
    yield data.rstrip().rsplit("\n", 1)[0] + "\n"


def main():
    if not os.getenv("SLURM_JOB_ID"):
        raise RuntimeError("SLURM required")
    out = Path(sys.argv[1]).resolve()
    out.mkdir()
    solver, z3, checker, ax, um = (
        os.environ[k] for k in ("PRIMO", "Z3", "CARCARA", "AX", "UM")
    )
    tools = Path(um) / "smt"
    src, proof, challenge, cert = [
        out / f"case.{ext}" for ext in ("smt2", "alethe", "umd", "ump")
    ]
    original = len(sys.argv) == 3
    if original:
        src = Path(sys.argv[2]).resolve()
        projections = {
            "d2e164d64d90be17cc5f38f9bacabd95d87d0b9eafed3b4caeda97dd1b3b33aa": 23,
            "976c7f5b23c86cbf432306074f98e7642dd67d36eccb7d24a324450bc188adf2": 27,
        }[hashlib.sha256(src.read_bytes()).hexdigest()]
        count = 1
    else:
        seed, count = map(int, sys.argv[2:])
        rng = random.Random(seed)
    for i in range(count):
        sat = i % 2
        if not original:
            src.write_text(generated(rng, seed * count + i, sat))
        before = src.read_bytes()
        expected = "sat" if sat else "unsat"
        for cmd in ([z3, src], [solver, "--quiet", "--uf-symmetry-breaking", src]):
            if run(*cmd) != expected:
                raise RuntimeError((cmd, i, expected))
        export = [
            solver,
            "--quiet",
            "--uf-symmetry-breaking",
            "--export-alethe",
            proof,
            src,
        ]
        if sat:
            run(*export, expected=1, message="expected a restricted UF refutation")
            if proof.exists():
                raise RuntimeError("publication on SAT")
        else:
            if run(*export) != "unsat":
                raise RuntimeError("missing refutation")
            if (
                run(
                    checker,
                    "check",
                    "--strict-parsing",
                    "--expand-let-bindings",
                    "--apply-function-defs",
                    proof,
                    src,
                )
                != "valid"
            ):
                raise RuntimeError("Carcara rejection")
            run(tools / "build-typed-challenge", ax, src, challenge, "--typed-source")
            translate = [tools / "translate-typed-uf", "--bool-lemmas", src]
            run(*translate, proof, challenge, cert, message="schemas=2 applications=3")
            if run(Path(um) / "check-solution", challenge, cert) != "challenge proven":
                raise RuntimeError("kernel rejection")
            if original:
                data = proof.read_text()
                if (
                    data.count("(anchor :step restricted.close)") != 1
                    or data.count(":rule and :premises (normalized)") != projections
                ):
                    raise RuntimeError(
                        "expected one restricted proof and all projections"
                    )
                for j, changed in enumerate(mutants(data)):
                    bad, rejected = out / "bad.alethe", out / "bad.ump"
                    bad.write_text(changed)
                    run(
                        *translate,
                        bad,
                        challenge,
                        rejected,
                        expected=1,
                        message="Boolean lemma byte",
                    )
                    if rejected.exists():
                        raise RuntimeError("published corrupted proof")
                    bad.unlink()
                    print("rejected", j)
            else:
                for path in (proof, challenge, cert):
                    path.unlink()
        if src.read_bytes() != before:
            raise RuntimeError("source modified")
    print(f"passed={count} checked={(count + 1) // 2} declined={count // 2}")


if __name__ == "__main__":
    main()
