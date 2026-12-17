#!/usr/bin/env python3
"""Check native Auto-export dependencies against original QF_LRA challenges."""

import argparse
import json
import os
import re
import subprocess
from pathlib import Path

from gaussian import SOURCE, digest, invoke


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("solver", "reference", "carcara", "um", "base", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    composed = (
        SOURCE.replace("(= (+ x y) 3)", "(= x 2)")
        .replace("(= (- x y) 1)", "(= y 3)")
        .replace("(<= (+ x z) 5)", "(<= (+ x y z) 6)")
        .replace("(> z 3)", "(> z 1)")
    )
    side = """(set-logic QF_LRA)
(declare-const x Real)(declare-const z Real)(declare-const p Bool)(declare-const g Bool)
(assert (= x 2))
(assert (or p (<= (+ x z) 5)))
(assert (or (not p) (<= (+ x z) 5)))
(assert (> z 3))
(check-sat)
"""
    scaled = composed.replace("(<= (+ x y z) 6)", "(<= (+ x y (* 2 z)) 7)")
    positives = {
        "composed": composed,
        "gaussian": SOURCE,
        "side": side,
        "scaled": scaled,
    }
    cases = {
        **positives,
        "side-guarded": side.replace("(assert (= x 2))", "(assert (=> g (= x 2)))"),
    }
    for variable, value in (("x", 2), ("y", 3)):
        equality = f"(= {variable} {value})"
        cases[f"without-{variable}"] = composed.replace(equality, "true")
        cases[f"guarded-{variable}"] = composed.replace(
            equality, f"(=> guard {equality})"
        )
    cases["gaussian-removed"] = SOURCE.replace("(= (- x y) 1)", "true")
    marker = args.out.resolve() / "proof-tool-called"
    trap = args.out.resolve() / "proof-tool"
    trap.write_text('#!/bin/sh\ntouch "$PROOF_TOOL_MARKER"\nexit 99\n')
    trap.chmod(0o755)
    results = {}
    for name, query in cases.items():
        directory = args.out / name
        directory.mkdir()
        src, proof, challenge, solution = (
            directory / path
            for path in ("input.smt2", "proof", "challenge", "solution")
        )
        src.write_text(query)
        sat = name not in positives
        verdict = "sat" if sat else "unsat"
        assert (
            invoke([args.reference, "-smt2", src], directory / "reference").strip()
            == verdict
        )
        assert (
            invoke([args.solver, "--quiet", src], directory / "ordinary").strip()
            == verdict
        )
        env = os.environ.copy()
        if sat:
            env.update(
                CARCARA=str(trap), CADICAL=str(trap), PROOF_TOOL_MARKER=str(marker)
            )
        result = subprocess.run(
            [args.solver, "--export-alethe", proof, src],
            env=env,
            text=True,
            capture_output=True,
            timeout=150,
            check=False,
        )
        (directory / "export.log").write_text(result.stdout + result.stderr)
        assert result.returncode == 0 and result.stdout.strip() == verdict, directory
        invoke(
            [args.um / "smt/build-lra-challenge", args.base, src, challenge],
            directory / "build.log",
        )
        family = (
            name.split("-")[0] if name.startswith(("gaussian", "side")) else "composed"
        )
        original = args.out / family
        check = [
            args.carcara,
            "check",
            "--allow-int-real-subtyping",
            "--expand-let-bindings",
            "--apply-function-defs",
        ]
        if sat:
            assert not proof.exists() and not marker.exists()
            invoke([*check, original / "proof", src], directory / "rejected.log", False)
            invoke(
                [args.um / "check-solution", challenge, original / "solution"],
                directory / "kernel.log",
                False,
            )
        else:
            verdicts = invoke(
                [*check, proof, src], directory / "carcara.log"
            ).splitlines()
            assert [
                line.strip()
                for line in verdicts
                if line.strip() in {"valid", "holey", "invalid"}
            ] == ["valid"]
            prove = [
                args.um / "smt/prove-lra",
                challenge,
                proof,
                solution,
                "--alethe",
                "--cadical",
                "/nonexistent",
            ]
            invoke(prove, directory / "elaboration.log")
            assert (
                "challenge proven"
                in invoke(
                    [args.um / "check-solution", challenge, solution],
                    directory / "kernel.log",
                ).splitlines()
            )
            # The two congruence transports have distinct equality premises.
            # A missing transport or altered pivot coefficient must break replay.
            text = proof.read_text()
            transports = re.findall(r"\(step (\S*fact\d+\.r) ", text)
            if name != "side":
                assert len(transports) == (1 if name == "gaussian" else 2), transports
            if name == "composed":
                bad, count = re.subn(
                    r"(?m)^\(step " + re.escape(transports[0]) + r" .*\n", "", text
                )
            elif name == "scaled":
                bad, count = re.subn(
                    r"(:rule la_generic :args \(1\.0 )2\.0(\)\))",
                    r"\g<1>1.0\2",
                    text,
                    count=1,
                )
            elif name == "side":
                bad, count = re.subn(
                    r"(?m)^\(step \S*subst\d+_\d+ \(cl .*\n", "", text, count=1
                )
            else:
                bad, count = re.subn(
                    r"(?<=:args \()(-?)1/2", r"\g<1>1/3", text, count=1
                )
            assert count == 1
            corrupted = directory / "corrupted.alethe"
            corrupted.write_text(bad)
            invoke([*check, corrupted, src], directory / "corrupt-carcara.log", False)
            invoke(
                [*prove[:2], corrupted, directory / "bad-solution", *prove[4:]],
                directory / "corrupt-um.log",
                False,
            )
        results[name] = {"source_sha256": digest(src), "verdict": verdict}
        if not sat:
            results[name].update(
                proof_sha256=digest(proof), proof_bytes=proof.stat().st_size
            )
        (args.out / "summary.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
