"""Compare seeded uM source challenges with independently expanded control inputs."""

import argparse
import hashlib
import json
import random
import subprocess
from pathlib import Path


def problems(seed):
    rng = random.Random(seed)
    a, b, c = [rng.randrange(1, 10000) for _ in range(3)]
    x = rng.choice([a, b])
    term = f"(ite (< {b} {c}) {a} {b})"
    op = rng.choice(["=", "<", "<=", ">", ">=", "distinct"])
    body = f"({op} (/ |286| (divisor)) (/ 286 (divisor)))"
    source = (
        f"(set-info :seed); seed {seed}\r(define-fun divisor () Real {term})"
        f"(define-fun test ((|286| Real)) Bool (! {body} :named cmp))"
        f"(assert (let ((v {x})) (|and| (test v) true)))"
    )
    control = f"(assert (and ({op} (/ {x} {term}) (/ 286 {term})) true))"
    # Z3 checks the LRA fragment syntactically. Reduce the closed divisor
    # for its input while preserving the original expression for uM.
    reference = control.replace(term, str(a if b < c else b))
    return tuple(
        f"(set-logic QF_LRA){s}(check-sat)\n".encode()
        for s in (source, control, reference)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("builder", "axioms", "primo", "z3", "results"):
        parser.add_argument(name, type=Path)
    parser.add_argument("start", type=int)
    parser.add_argument("count", type=int)
    args = parser.parse_args()
    args.results.mkdir(parents=True, exist_ok=True)
    failed = 0
    for seed in range(args.start, args.start + args.count):
        source, control, reference = problems(seed)
        evidence = {"seed": seed}
        try:
            hashes = []
            for script in (source, control):
                challenge = subprocess.run(
                    [args.builder, args.axioms, "-", "-"],
                    input=script,
                    capture_output=True,
                    check=True,
                    timeout=20,
                ).stdout
                hashes.append(hashlib.sha256(challenge).hexdigest())
            evidence["challenge_hashes"] = hashes
            answers = []
            for cmd, script in (([args.primo], source), ([args.z3, "-in"], reference)):
                answers.append(
                    subprocess.run(
                        cmd, input=script, capture_output=True, check=True, timeout=20
                    )
                    .stdout.decode()
                    .strip()
                )
            evidence["answers"] = answers
            evidence["status"] = (
                "pass"
                if hashes[0] == hashes[1]
                and answers[0] in ("sat", "unsat")
                and answers[0] == answers[1]
                else "disagreement"
            )
        except subprocess.TimeoutExpired:
            evidence["status"] = "timeout"
        except subprocess.CalledProcessError as exc:
            evidence.update(
                status="crash" if exc.returncode < 0 else "rejected",
                error=(exc.stderr + exc.stdout).decode(errors="replace")[:2000],
            )
        if evidence["status"] != "pass":
            failed += 1
            (args.results / f"{seed}.smt2").write_bytes(source)
            (args.results / f"{seed}.control.smt2").write_bytes(control)
        print(json.dumps(evidence), flush=True)
    return int(failed != 0)


if __name__ == "__main__":
    raise SystemExit(main())
