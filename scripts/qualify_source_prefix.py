#!/usr/bin/env python3
"""Check signed Primo clauses against independent original QF_LRA challenges."""

import argparse
import os
import subprocess
from pathlib import Path

from check_lra_certificate import parse, spelling


def fixed_suffix(cadical, prefix, run):
    """Produce LRAT once, then require byte-identical DIMACS on every replay."""
    _, bindings, clauses = parse(prefix.read_text())
    cnf = prefix.with_suffix(".cnf")
    lines = [f"p cnf {len(bindings) - 1} {len(clauses) - 1}"]
    lines.extend(" ".join([*clause[1:], "0"]) for clause in clauses[1:])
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
    for name in ("order", "gate", "early"):
        source = fixtures / (name + ".smt2")
        prefix = out / (name + ".prefix")
        challenge = out / (name + ".umd")
        solution = out / (name + ".ump")
        build = um / "smt/build-lra-challenge"
        prove = um / "smt/prove-lra"

        run(
            name + "-export",
            [
                solver,
                "--quiet",
                "--preprocessing-mode=off",
                "--export-source-prefix",
                prefix,
                source,
            ],
            marker="unsat",
        )
        sat = (
            fixed_suffix(cadical, prefix, run)
            if name != "early"
            else out / "no-SAT-executable"
        )
        tail = ["--source-prefix", "--cadical", sat]
        negative_solution = out / (name + "-rejected.ump")
        run(name + "-build", [build, axioms, source, challenge])
        run(
            name + "-prove",
            [prove, challenge, prefix, solution, *tail],
            marker={
                "order": "source projection",
                "gate": "Boolean theorem",
                "early": "direct preprocessing contradiction",
            }[name],
        )
        run(
            name + "-kernel",
            [um / "check-solution", challenge, solution],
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
                "(assert (= x y))" if name == "order" else "(assert (not (or a true)))"
            )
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
                marker="cannot justify" if name == "order" else "tautology",
            )
    print(
        "All three source challenges and rejection checks passed",
        os.getenv("SLURM_JOB_ID", ""),
    )


if __name__ == "__main__":
    main()
