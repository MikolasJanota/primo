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


def nested(rng, number, variant, groups):
    declarations, rows, goals = [], [], []
    for i in range(groups):
        names = [
            f"a{number}x{i}",
            f"|value {number} {i}|",
            f"t{number}x{i}",
            f"u{number}x{i}",
        ]
        if not i:
            names[0] = "primo!0x0"
        rng.shuffle(names)
        a, b, t, u = names
        declarations.extend(names)
        p, q, r = f"(= {a} {t})", f"(= {b} {t})", f"(= {t} {u})"
        if rng.randrange(2):
            p, q = q, p
        arrows = [f"(=> {p} {r})", f"(=> {q} {r})"]
        if variant % 2 and not i:
            arrows[variant // 2] = arrows[1 - variant // 2]
        rng.shuffle(arrows)
        rows.append(
            f"(and (and (or {p} {q}) (and {' '.join(arrows)})) (not (= {a} {b})))"
        )
        goals.append(r)
    rng.shuffle(declarations)
    return "\n".join(
        [
            "(set-logic QF_UF)",
            "(declare-sort U 0)",
            *(f"(declare-const {n} U)" for n in declarations),
            f"(assert (and (and {' '.join(rows)}) (not (and {' '.join(goals)}))))",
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
        groups = rng.randint(2, 5) if "--nested" in sys.argv else 0
        text = (
            nested(rng, seed * count + i, i % 4, groups)
            if groups
            else generate(rng, seed * count + i, i % 4)
        )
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
                message=f"schemas={groups + 1} applications={2 * groups + 1}"
                if groups
                else "schemas=1 applications=2",
            )
            if run("./check-solution", challenge, cert) != "challenge proven":
                raise RuntimeError(("invalid certificate", i))
            if groups:
                data = proof.read_text()
                if (
                    data.count("(anchor "),
                    data.count(":rule forall_inst "),
                    data.count("(assume "),
                    data.count(":rule subproof "),
                    data.count(":rule and_pos "),
                ) != (2 * (groups + 1), 2 * groups + 1, groups + 2, groups + 1, 0):
                    raise RuntimeError(("unexpected sharing", i))
            results["checked"] += 1
        if source.read_text() != text:
            raise RuntimeError("source modified")
        for file in (proof, challenge, cert):
            file.unlink(missing_ok=True)
    (dest / "summary.json").write_text(json.dumps(results))
    print(json.dumps(results))


if __name__ == "__main__":
    main()
