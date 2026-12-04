#!/usr/bin/env python3
"""Replay the eight gasburner prefixes and reject a missing order path in either arm."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from qualify_source_prefix import fixed_suffix


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("solver", "reference", "cadical", "um", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    um = args.um.resolve()
    root = Path(__file__).resolve().parents[1]
    reference = args.reference.resolve()
    report = {}

    def run(label, cmd, *, marker=None, code=0):
        proc = subprocess.run(
            cmd, check=False, capture_output=True, text=True, timeout=120
        )
        output = proc.stdout + proc.stderr
        (out / (label + ".log")).write_text(output)
        if proc.returncode != code or (marker is not None and marker not in output):
            raise RuntimeError(f"{label}: exit {proc.returncode}, {output[-1000:]}")
        return output

    axioms = out / "base"
    run("axioms", [um / "build-axioms", "--fragment", "finitary", axioms])

    def build(label, src):
        path = out / (label + ".umd")
        run(label + "-challenge", [um / "smt/build-lra-challenge", axioms, src, path])
        return path

    def prove(label, challenge, prefix, replay, **expect):
        return run(
            label + "-prove",
            [
                um / "smt/prove-lra",
                challenge,
                prefix,
                out / (label + ".ump"),
                "--source-prefix",
                "--cadical",
                replay,
            ],
            **expect,
        )

    def verify(label, src, challenge, prefix, required):
        replay = fixed_suffix(args.cadical.resolve(), prefix, run)
        output = prove(label, challenge, prefix, replay, marker=required)
        proof = out / (label + ".ump")
        run(
            label + "-kernel",
            [um / "check-solution", challenge, proof],
            marker="challenge proven",
        )
        report[label] = {
            "source_sha256": sha(src),
            "prefix_sha256": sha(prefix),
            "dimacs_sha256": sha(prefix.with_suffix(".cnf")),
            "lrat_sha256": sha(prefix.with_suffix(".lrat")),
            "proof_bytes": proof.stat().st_size,
            "guarded_clauses_used": output.count(": guarded source cases"),
            "case_substitutions_used": output.count(": source substitution by cases"),
            "kernel": "challenge proven",
        }
        return replay

    for n in range(1, 5):
        seed = f"gasburner_gasburner-prop3-{n}"
        src = root / "benchmarks/seeds/qf_lra_real" / (seed + ".smt2")
        if run(seed + "-reference", [reference, "-smt2", src]).strip() != "unsat":
            raise RuntimeError(f"unexpected reference verdict for {seed}")
        challenge = build(seed, src)
        for mode, failed in (("auto", (3, 6, 9, 12)), ("off", (7, 12, 14, 16))):
            label = f"{seed}-{mode}"
            prefix = out / (label + ".prefix")
            run(
                label + "-export",
                [
                    args.solver.resolve(),
                    "--quiet",
                    f"--preprocessing-mode={mode}",
                    "--export-source-prefix",
                    prefix,
                    src,
                ],
                marker="unsat",
            )
            verify(
                label,
                src,
                challenge,
                prefix,
                f"input.{failed[n - 1]}: guarded source cases",
            )

    # Fix the prepared two-unit refutation. Only the original challenge
    # changes in the controls, so failure cannot come from different SAT IDs.
    arms = ["(and (= a u) (= b u))", "(and (= a v) (= b v))"]
    prefix = out / "branch-order.prefix"
    prefix.write_text(
        "(primo-source-prefix-v1 (bindings (<= a b)) (cnf (clause 1) (clause -1)))\n"
    )
    for mode in ("both", "left", "right"):
        label = "branch-order-" + mode
        disj = arms.copy()
        if mode == "left":
            disj[0] = "(= a u)"
        if mode == "right":
            disj[1] = "(= a v)"
        src = out / (label + ".smt2")
        src.write_text(
            "(set-logic QF_LRA)\n"
            + "".join(f"(declare-const {v} Real)\n" for v in "abuv")
            + f"(assert (or {disj[0]} {disj[1]}))\n(assert (not (<= a b)))\n(check-sat)\n"
        )
        verdict = run(label + "-reference", [reference, "-smt2", src]).strip()
        if verdict != ("unsat" if mode == "both" else "sat"):
            raise RuntimeError(f"{label}: unexpected Z3 result {verdict}")
        challenge = build(label, src)
        if mode == "both":
            replay = verify(
                label, src, challenge, prefix, "input.0: guarded source cases"
            )
        else:
            prove(
                label,
                challenge,
                prefix,
                replay,
                code=1,
                marker="cannot justify prepared clause",
            )
            run(
                label + "-kernel",
                [um / "check-solution", challenge, out / "branch-order-both.ump"],
                code=1,
            )
            report[label] = {
                "reference": verdict,
                "new_proof": "rejected",
                "saved_proof": "rejected",
            }
    # Rewriting a different clause needs equality in both directions. The
    # one-way source admits a < end <= b, which falsifies the prepared unit.
    prefix = out / "branch-substitution.prefix"
    prefix.write_text(
        "(primo-source-prefix-v1 (bindings (<= end a)) (cnf (clause 1) (clause -1)))\n"
    )
    for mode in ("equal", "one-way"):
        label = "branch-substitution-" + mode
        op = "=" if mode == "equal" else "<="
        src = out / (label + ".smt2")
        src.write_text(
            "(set-logic QF_LRA)\n"
            + "".join(
                f"(declare-const {v} Real)\n" for v in ("a", "b", "u", "v", "end")
            )
            + f"(assert (or (and ({op} a u) ({op} u b)) (and ({op} a v) ({op} v b))))\n"
            + "(assert (<= end b))\n(assert (not (<= end a)))\n(check-sat)\n"
        )
        verdict = run(label + "-reference", [reference, "-smt2", src]).strip()
        if verdict != ("unsat" if mode == "equal" else "sat"):
            raise RuntimeError(f"{label}: unexpected Z3 result {verdict}")
        challenge = build(label, src)
        if mode == "equal":
            replay = verify(
                label, src, challenge, prefix, "input.0: source substitution by cases"
            )
        else:
            prove(
                label,
                challenge,
                prefix,
                replay,
                code=1,
                marker="cannot justify prepared clause",
            )
            run(
                label + "-kernel",
                [
                    um / "check-solution",
                    challenge,
                    out / "branch-substitution-equal.ump",
                ],
                code=1,
            )
            report[label] = {
                "reference": verdict,
                "new_proof": "rejected",
                "saved_proof": "rejected",
            }
    (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
