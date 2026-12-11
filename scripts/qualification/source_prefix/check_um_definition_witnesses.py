"""Build seeded shared-term headers with Primo and replay their weighted clauses in uM."""

import argparse
import json
import random
import subprocess
from pathlib import Path

from complete_source_clauses import SourceClauses


def run(*cmd):
    return subprocess.run(cmd, text=True, capture_output=True, timeout=60, check=False)


def check(i, out, um, axioms, cadical, z3):
    out.mkdir(parents=True)
    rng = random.Random(20261211 + i)
    scale, offset, bound, gap = (rng.randint(1, 100) for _ in range(4))
    expr = f"(let ((v (* {scale}.0 x))) (+ v {offset}.0))"
    op = "<" if i % 2 else "<="
    source = (
        f"(set-logic QF_LRA)(declare-const x Real)\n"
        f"(assert ({op} {expr} {bound}.0))(assert (<= {bound + gap}.0 {expr}))(check-sat)\n"
    )
    original, proof = out / "original.smt2", out / "proof.alethe"
    challenge, solution = out / "challenge", out / "solution.ump"
    original.write_text(source)
    terms = SourceClauses(source, "")
    upper, lower = (
        terms.refs[terms.term(f[1], {})] for f in terms.forms if f[0] == "assert"
    )
    step = f"(step lemma.0 (cl (not {upper}) (not {lower})) :rule la_generic :args (1.0 1.0))\n"
    header = "".join(terms.header + terms.macros)
    proof.write_text(header + step)
    command = [
        um / "smt/prove-lra",
        challenge,
        proof,
        solution,
        "--alethe",
        "--cadical",
        cadical,
    ]
    reference = run(z3, original)
    built = run(um / "smt/build-lra-challenge", axioms, original, challenge)
    produced = run(*command)
    replay = run(um / "check-solution", challenge, solution)
    changed = out / "bad.alethe"
    changed.write_text(header + step.replace(":args (1.0 1.0)", ":args (2.0 1.0)"))
    command[2] = changed
    rejected = run(*command)
    checks = {
        "z3_unsat": reference.returncode == 0 and reference.stdout.strip() == "unsat",
        "built": built.returncode == 0,
        "consumed": produced.returncode == 0
        and "1/1 theory conflicts" in produced.stderr,
        "kernel_proven": replay.returncode == 0
        and "challenge proven" in replay.stdout + replay.stderr,
        "bad_weight_rejected": rejected.returncode == 1
        and "do not cancel" in rejected.stderr,
    }
    if all(checks.values()):
        solution.unlink(missing_ok=True)
    else:
        (out / "failure.log").write_text(
            "\n".join(
                p.stdout + p.stderr
                for p in (reference, built, produced, replay, rejected)
            )
        )
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("out", "um", "axioms", "cadical", "z3"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--shards", type=int, default=1)
    parser.add_argument("--shard", type=int, default=0)
    args = parser.parse_args()
    if args.count < 1 or not 0 <= args.shard < args.shards:
        parser.error("expected a positive case count and a valid shard")
    failures = 0
    for i in range(args.shard, args.count, args.shards):
        case = args.out / str(i)
        try:
            checks = check(i, case, args.um, args.axioms, args.cadical, args.z3)
        except subprocess.TimeoutExpired:
            checks = {"within_limit": False}
        (case / "result.json").write_text(json.dumps(checks) + "\n")
        failures += not all(checks.values())
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
