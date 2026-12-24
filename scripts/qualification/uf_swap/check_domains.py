"""SLURM controls for clause-level discharge. Keep every failure for replay."""

import hashlib
import json
import os
import random
import subprocess
import sys
from pathlib import Path


def instance(seed):
    rng = random.Random(seed)
    width = 2 + (seed // 4) % 3
    size = 1 + (seed // 12) % 3
    functions = bool((seed // 36) % 2)
    values = [f"v{seed}_{i}" for i in range(width)]
    terms = [f"x{seed}_{i}" for i in range(size)]
    lines = ["(set-logic QF_UF)", "(declare-sort U 0)"]
    lines.extend(f"(declare-const {name} U)" for name in values + terms)
    if functions:
        lines.extend(["(declare-sort V 0)", "(declare-fun f (U) V)"])
    lines.append(f"(declare-fun p ({'V' if functions else 'U'}) Bool)")

    def predicate(t):
        return f"(p (f {t}))" if functions else f"(p {t})"

    clauses = []
    for i, a in enumerate(values):
        for b in values[i + 1 :]:
            lhs, rhs = rng.sample([a, b], 2)
            clauses.append(f"(not (= {lhs} {rhs}))")
    for t in terms:
        rng.shuffle(values)
        clause = " ".join(f"(= {t} {v})" for v in values)
        clauses.append(f"(or {clause})")
    clauses.extend(map(predicate, values))
    if seed % 2 == 0:
        clauses.append(f"(not {predicate(rng.choice(terms))})")
    rng.shuffle(clauses)
    lines.extend(f"(assert {clause})" for clause in clauses)
    lines.append("(check-sat)")
    return "\n".join(lines) + "\n", width, size, functions


def run(*cmd):
    result = subprocess.run(
        cmd, capture_output=True, text=True, timeout=45, check=False
    )
    if (
        result.returncode
        or "Sanitizer" in result.stderr
        or "runtime error:" in result.stderr
    ):
        raise RuntimeError((cmd, result.returncode, result.stderr[:1000]))
    return result.stdout


def replay(src, proof):
    um = Path(os.environ["UM"]).resolve()
    challenge = src.with_suffix(".umd")
    cert = proof.with_suffix(".ump")
    run(
        um / "smt/build-typed-challenge",
        os.environ["AX"],
        src,
        challenge,
        "--typed-source",
    )
    run(um / "smt/translate-typed-uf", "--bool-lemmas", src, proof, challenge, cert)
    verdict = run(um / "check-solution", challenge, cert)
    if "challenge proven" not in verdict:
        raise RuntimeError(verdict)
    result = {
        "kernel": "challenge proven",
        "certificate_bytes": cert.stat().st_size,
        "certificate_sha256": hashlib.sha256(cert.read_bytes()).hexdigest(),
    }
    challenge.unlink()
    cert.unlink()
    return result


def main():
    job = os.environ["SLURM_JOB_ID"]
    start, count = map(int, sys.argv[1:3])
    dest = Path(sys.argv[3])
    dest.mkdir(parents=True)
    src, proof = dest / "case.smt2", dest / "candidate.alethe"
    with (dest / "rows.jsonl").open("x") as log:
        for seed in range(start, start + count):
            mode = "--weak" if seed % 4 < 2 else "--exchange"
            text, d, m, functions = instance(seed)
            src.write_text(text)
            verdict = run(os.environ["Z3"], src).strip()
            expected = "sat" if seed % 2 else "unsat"
            if verdict != expected:
                raise RuntimeError((seed, verdict, expected))
            result = run("build-slurm-rel/primo_alethe_lrat_tests", mode, src)
            record = {
                "job": job,
                "seed": seed,
                "width": d,
                "terms": m,
                "functions": functions,
                "mode": mode,
                "verdict": verdict,
            }
            if verdict == "sat":
                if result.strip() != "sat":
                    raise RuntimeError((seed, "expected SAT without proof"))
            else:
                proof.write_text(result)
                check = run(
                    os.environ["CARCARA"], "check", "--strict-parsing", proof, src
                )
                if check.strip() != "valid":
                    raise RuntimeError((seed, check))
                restrictions = (
                    m * (d - 1)
                    if mode == "--exchange"
                    else sum(max(0, d - 1 - i) for i in range(m))
                )
                if result.count(":rule forall_inst ") != 2 * restrictions + 1:
                    raise RuntimeError((seed, "unexpected application count"))
                record.update(
                    sha256=hashlib.sha256(proof.read_bytes()).hexdigest(),
                    size=proof.stat().st_size,
                    applications=2 * restrictions + 1,
                )
                if os.environ.get("REPLAY_OBJECTS") == "1":
                    record.update(replay(src, proof))
                proof.unlink()
            print(json.dumps(record), file=log, flush=True)
            src.unlink()


if __name__ == "__main__":
    main()
