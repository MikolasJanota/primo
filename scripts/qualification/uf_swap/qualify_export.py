"""Generate two-value symmetry controls on SLURM. Python is only the test driver."""

import json
import os
import random
import subprocess
import sys
from pathlib import Path


def run(*args, expected=0, message=""):
    proc = subprocess.run(args, check=False, capture_output=True, text=True, timeout=45)
    if (
        proc.returncode != expected
        or message not in proc.stdout + proc.stderr
        or "Sanitizer" in proc.stderr
        or "runtime error:" in proc.stderr
    ):
        raise RuntimeError((args, proc.returncode, proc.stdout, proc.stderr))
    return proc.stdout.strip()


def generate(rng, number, variant):
    names = [f"a{number}", f"|value {number}|", f"t{number}"]
    if number % 3 == 0:
        names[0] = "primo!p"
    rng.shuffle(names)
    a, b, t = names
    rng.shuffle(names)
    p, q = f"(= {a} {t})", f"(= {b} {t})"
    if rng.randrange(2):
        p, q = q, p
    directions = [f"(=> {p} {q})", f"(=> {q} {p})"]
    rng.shuffle(directions)
    assertions = [
        f"(or {p} {q})",
        f"(and {' '.join(directions)})",
        f"(not (= {a} {b}))",
    ]
    if variant == 1:
        assertions.pop()
    elif variant == 3:
        assertions[1] = directions[0]
    rng.shuffle(assertions)
    return "\n".join(
        [
            "(set-logic QF_UF)",
            "(declare-sort U 0)",
            *(f"(declare-const {n} U)" for n in names),
            *(f"(assert {x})" for x in assertions),
            "(check-sat)",
            "",
        ]
    )


def main():
    if not os.getenv("SLURM_JOB_ID"):
        raise RuntimeError("SLURM required")
    seed, count = map(int, sys.argv[1:3])
    rng = random.Random(seed)
    dest = Path(sys.argv[3]).resolve()
    dest.mkdir(parents=True)
    source, proof, challenge, cert = (
        dest / f"case.{ext}" for ext in ("smt2", "alethe", "umd", "ump")
    )
    solver, z3, checker, ax = (os.environ[k] for k in ("PRIMO", "Z3", "CARCARA", "AX"))
    results = {"seed": seed, "checked": 0, "declined_sat": 0}
    for i in range(count):
        text = generate(rng, seed * count + i, i % 4)
        source.write_text(text)
        expected = "sat" if i % 2 else "unsat"
        for cmd in (
            [z3, source],
            [solver, "--quiet", "--uf-symmetry-breaking", source],
        ):
            if run(*cmd) != expected:
                raise RuntimeError((cmd, i, expected))
        export = [
            solver,
            "--quiet",
            "--uf-symmetry-breaking",
            "--export-alethe",
            proof,
            source,
        ]
        if expected == "sat":
            run(*export, expected=1, message="expected a single symmetric")
            if proof.exists():
                raise RuntimeError("publication on SAT")
            results["declined_sat"] += 1
        else:
            if (
                run(*export) != "unsat"
                or run(checker, "check", "--strict-parsing", proof, source) != "valid"
            ):
                raise RuntimeError(("invalid proof", i))
            run("smt/build-typed-challenge", ax, source, challenge, "--typed-source")
            run(
                "smt/translate-typed-uf",
                "--bool-lemmas",
                source,
                proof,
                challenge,
                cert,
                message="schemas=1 applications=2",
            )
            if run("./check-solution", challenge, cert) != "challenge proven":
                raise RuntimeError(("invalid certificate", i))
            results["checked"] += 1
        if source.read_text() != text:
            raise RuntimeError("source modified")
        for file in (proof, challenge, cert):
            file.unlink(missing_ok=True)
    (dest / "summary.json").write_text(json.dumps(results))
    print(json.dumps(results))


if __name__ == "__main__":
    main()
