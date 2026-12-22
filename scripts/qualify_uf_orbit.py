"""SLURM-only proof experiment for finite value permutations.

See docs/leads/alethe-certificate-coverage.md. Candidate anchors are
untrusted. The original assertions and challenge never use the case query.
"""

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

from qualify_alethe_fragments import require, run

HEADER = """(set-logic QF_UF)
(declare-sort U 0)
(declare-fun f (U) U)
(declare-const x U)
"""


def declare(n):
    return HEADER + "".join(f"(declare-const v{i} U)\n" for i in range(n))


def exclude(i):
    return f"(assert (not (= (f x) (f v{i}))))\n"


def source(n, missing):
    domain = " ".join(f"(= x v{i})" for i in range(n))
    return (
        declare(n)
        + f"(assert (or {domain}))\n"
        + "".join(exclude(i) for i in range(n - int(missing)))
        + "(check-sat)\n"
    )


def pigeonhole(n, missing=False, representative=False):
    # Independent finite-domain fixture. The control relaxes one disequality.
    terms = ["x", *(f"y{i}" for i in range(n))]
    lines = [declare(n), *(f"(declare-const {x} U)" for x in terms[1:])]
    for x in terms:
        options = " ".join(f"(= {x} v{j})" for j in range(n))
        lines.append(f"(assert (or {options}))")
    for i, x in enumerate(terms):
        for y in terms[:i]:
            if missing and i == 1:
                continue
            lines.append(f"(assert (not (= {x} {y})))")
    if representative:
        lines.append("(assert (= x v0))")
    return "\n".join([*lines, "(check-sat)", ""])


def proposal(work, solver, n):
    # Only theory anchors survive. The branch restriction is never an input premise.
    path = work / "case.smt2"
    path.write_text(
        pigeonhole(n, representative=True)
        if n
        else declare(1) + "(assert (= x v0))\n" + exclude(0) + "(check-sat)\n"
    )
    result = run(
        [
            solver,
            "--quiet",
            "--preprocessing-mode=off",
            "--no-uf-symmetry-breaking",
            "--export-cnf-reduction=core",
            "--export-alethe-fragment",
            work / "one",
            path,
        ]
    )
    require(result == "unsat", "missing case refutation")
    text = (work / "one.alethe").read_text()
    require("(anchor " in text and (n or ":rule cong" in text), "unexpected fragment")
    return text


def instance(text, i):
    # Only the closed generated vocabulary is accepted here. The renaming
    # acts on whole tokens, including the scope prefix of local labels.
    stride = text.count("(anchor ")

    def rename(match):
        word = match.group()
        if word == "v0":
            return f"v{i}"
        if word == f"v{i}":
            return "v0"
        if word.startswith("lemma."):
            _, number, *tail = word.split(".")
            return ".".join(["lemma", str(int(number) + stride * i), *tail])
        return word

    require(not set('|";').intersection(text), "unexpected syntax in fixture")
    return re.sub(r"[^()\s]+", rename, text)


def main():
    require(os.getenv("SLURM_JOB_ID"), "requires SLURM")
    um = Path(os.environ["UM"])
    solver = os.environ["PRIMO"]
    driver = um / "smt/translate-typed-uf"
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        simple = proposal(root, solver, 0)
        for family, n in [
            *(("function", i) for i in (2, 3, 4, 6, 8)),
            *(("pigeonhole", i) for i in (2, 3, 4, 5)),
        ]:
            d = root / f"{family}-{n}"
            d.mkdir()
            src, seed, proof, ch, cert = [
                d / key for key in ("p.smt2", "seed", "pr", "ch", "cert")
            ]
            controls = d / "sat.smt2"
            generate = source if family == "function" else pigeonhole
            fragment = simple if family == "function" else proposal(d, solver, n)
            original = generate(n, False).encode()
            src.write_bytes(original)
            controls.write_text(generate(n, True))
            require(run([os.environ["Z3"], src]) == "unsat", "wrong source answer")
            require(run([os.environ["Z3"], controls]) == "sat", "wrong control answer")
            run(
                [
                    um / "smt/build-typed-challenge",
                    os.environ["AX"],
                    src,
                    ch,
                    "--typed-source",
                ]
            )

            def complete(path, reject, seed=seed, proof=proof):
                run(
                    [driver, "--complete", path, seed, os.environ["CADICAL"], proof],
                    code=1 if reject else 0,
                )
                require(proof.exists() != reject, "unexpected publication")

            copies = [instance(fragment, i) for i in range(n)]
            seed.write_text("".join(copies[:-1]))
            complete(src, True)
            seed.write_text("".join(copies))
            complete(controls, True)
            complete(src, False)
            require(
                run(
                    [
                        os.environ["CARCARA"],
                        "check",
                        "--expand-let-bindings",
                        "--apply-function-defs",
                        proof,
                        src,
                    ]
                )
                == "valid",
                "Carcara failed",
            )
            run([driver, src, proof, ch, cert, "--raw"], "challenge proven")
            run([um / "check-solution", ch, cert], "challenge proven")
            require(src.read_bytes() == original, "changed source")
            print(
                json.dumps(
                    {
                        "values": n,
                        "family": family,
                        "anchors": n * fragment.count("(anchor "),
                        "bytes": proof.stat().st_size,
                        "source": hashlib.sha256(original).hexdigest(),
                        "proof": hashlib.sha256(proof.read_bytes()).hexdigest(),
                        "verified": True,
                        "rejected_controls": 2,
                    }
                )
            )


if __name__ == "__main__":
    main()
