#!/usr/bin/env python3
"""Replay real and ground-object Alethe certificates and compare both exports in SLURM."""

import argparse
import itertools
import json
import os
import random
import re
import runpy
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from check_lra_certificate import parse, require, spelling
from micromath_stress import digest
from qualify_alethe_lia import opposite

ROOT = Path(__file__).resolve().parents[1]


def uf_case(rng, index):
    count = rng.randrange(3, 10)
    names = [f"a{n}" for n in range(count)]
    rng.shuffle(names)
    left, right = names[0], names[-1]
    declarations = ["(declare-sort U 0)", "(declare-fun f (U U) U)"]
    declarations.extend(f"(declare-const {name} U)" for name in names)
    edges = list(itertools.pairwise(names))
    if index % 4 == 0:
        del edges[rng.randrange(len(edges))]
    obligations = []
    for a, b in edges:
        if rng.randrange(2):
            a, b = b, a
        obligations.append(f"(assert (= {a} {b}))")
    for _ in range(rng.randrange(1, 5)):
        arg = rng.choice(names)
        left, right = f"(f {arg} {left})", f"(f {arg} {right})"
    obligations.append(f"(assert (not (= {left} {right})))")
    rng.shuffle(obligations)
    return "\n".join(["(set-logic QF_UF)", *declarations, *obligations, "(check-sat)"])


def run(cmd, marker=None, code=0):
    proc = subprocess.run(cmd, text=True, capture_output=True, timeout=30, check=False)
    output = proc.stdout + proc.stderr
    require(
        proc.returncode == code and (marker is None or marker in output),
        f"{cmd[0]} exited {proc.returncode}, expected {code} and {marker!r}: {output[-1800:]}",
    )
    return proc.stdout.strip()


def compare(native, prepared, sidecar, logic):
    doc = parse(native.read_text())
    cmds = parse("(" + prepared.read_text() + "\n)")
    require(
        [c for c in cmds if c[0].startswith("declare-")] == doc[3][1:],
        "signature changed",
    )
    assertions = [c[1] for c in cmds if c[0] == "assert"]
    require(
        assertions
        == [
            "false" if not lits else lits[0] if len(lits) == 1 else ["or", *lits]
            for _, *lits in doc[4][1:]
        ],
        "prepared clauses changed",
    )
    expected = [
        [opposite(p[0] if logic == "lra" else p) for p in record[1:]]
        for record in doc[5][1:]
    ]
    lemmas = [
        parse(line)[2][1:]
        for line in sidecar.read_text().splitlines()
        if re.match(r"^\(step lemma\.\d+ ", line)
    ]
    require(lemmas == expected, "retained theory clauses differ")
    return assertions, lemmas


def check_complete(args, d, challenge, prepared, sidecar, controls):
    from complete_uf_alethe import complete

    proof = d / "full.alethe"
    complete(prepared, sidecar, proof, args.cadical, args.carcara)
    solution = d / "full.ump"
    replay = [
        args.um / "smt/translate-alethe-uf",
        prepared,
        proof,
        solution,
        "--complete",
        "--replay",
        challenge,
        "--cadical",
        "/nonexistent",
    ]
    run(replay, "challenge proven")
    run([args.um / "check-solution", challenge, solution], "challenge proven")
    if not controls:
        return
    original = proof.read_text()
    expected = digest(solution)
    end = original.rindex("(step r")
    for broken, diagnostic in (
        (original.replace("(assume i0 ", "(assume bad ", 1), "assumption"),
        (original[:end], "missing final empty"),
        (original + original[end:], "after empty"),
        (original[:end] + original[end:].replace("(cl)", "(cl bad)", 1), "residual"),
        (
            original[:end]
            + original[end:].replace(":premises (", ":premises (unknown ", 1),
            "premises",
        ),
        (
            original.replace(
                ":rule trans :premises (", ":rule trans :premises (unbound ", 1
            ),
            "reference",
        ),
    ):
        require(original != broken, "ineffective mutation")
        proof.write_text(broken)
        run(replay, diagnostic, 1)
        require(digest(solution) == expected, "rejected proof replaced output")
    proof.write_text(original)


def grouped_source(text, index):
    """Wrap the existing ground equality generator's assertions without reordering."""
    commands = parse("(" + text + "\n)")
    prefix = [cmd for cmd in commands if cmd[0] not in ("assert", "check-sat")]
    bodies = [cmd[1] for cmd in commands if cmd[0] == "assert"]
    if index % 3 == 1 and len(bodies) > 2:
        prefix.append(["assert", bodies.pop(0)])
    if index % 3 != 0 and len(bodies) > 2:
        bodies = [bodies[0], ["and", *bodies[1:]]]
    return "\n".join(
        map(spelling, [*prefix, ["assert", ["and", *bodies]], ["check-sat"]])
    )


def gate_source(text, index, extended=False):
    """Force one original EUF obligation through Boolean gates, preserving SAT status."""
    commands = parse("(" + text + "\n)")
    prefix = [cmd for cmd in commands if cmd[0] not in ("assert", "check-sat")]
    bodies = [cmd[1] for cmd in commands if cmd[0] == "assert"]
    atom = bodies.pop(index % len(bodies))
    prefix.extend([["declare-const", name, "Bool"] for name in ("p", "q")])
    # p is true and q is false. Exercise each branch and both signs of gates.
    pos = ["and", "p", atom]
    alt = ["or", pos, "q"]
    choices = [
        ["=>", ["not", "q"], ["ite", "p", alt, "q"]],
        ["not", ["=>", alt, "q"]],
        ["not", ["xor", atom, "p"]],
        ["ite", "q", "q", alt],
        ["not", ["or", "q", ["xor", "p", atom]]],
        ["or", ["and", "q", atom], pos],
        ["xor", "q", alt],
        ["not", ["ite", "p", ["xor", atom, "p"], "p"]],
        ["not", ["and", "p", ["=>", atom, "q"]]],
        ["=>", ["or", "q", "p"], ["and", alt, alt]],
    ]
    if extended:
        # The first case exercises every new proof rule. Alternate which
        # side is pinned, which sign is needed and whether operands repeat.
        yes = ["and", "p", "true", ["not", "q"]]
        no = ["or", "q", "false", ["not", "p"]]
        same = ["=", "p", ["not", "q"]]
        choices = [
            ["=", yes, ["or", "q", "false", atom]],
            ["=", atom, "true"],
            ["not", ["=", "false", atom]],
            ["not", ["=", atom, no]],
            ["=", same, atom],
            ["=", ["not", atom], no],
            ["not", ["=", ["not", atom], "true"]],
            ["not", ["not", ["not", ["not", atom]]]],
            ["=", ["or", "q", atom, "q", "false"], "p"],
            ["ite", same, ["and", "true", atom, "p", atom], "q"],
            # Two distinct SAT names denote the same kernel formula.
            ["or", ["and", "p", atom], ["and", ["not", ["not", "p"]], atom]],
        ]
    formula = [
        "and",
        ["not", ["not", "p"]] if extended else "p",
        ["xor", "p", "q"],
        choices[(index // 4) % len(choices)],
        *bodies,
    ]
    return "\n".join(map(spelling, [*prefix, ["assert", formula], ["check-sat"]]))


def object_ite_source(text, index):
    """Keep the original EUF chain, selecting its original endpoint under f."""
    commands = parse("(" + text + "\n)")
    body = next(c[1][1] for c in commands if c[0] == "assert" and c[1][0] == "not")
    left = body[1][2]
    mode = (index // 4) % 9
    p, q = "p", "q"
    fresh = "$primo_ite_0" if mode == 7 else "spare"
    conditions = [
        p,
        q,
        ["not", q],
        ["and", p, ["not", q]],
        p,
        p,
        ["=", p, q],
        p,
        ["=", fresh, "extra"],
    ]
    guard = conditions[mode]
    yes, no = (fresh, left) if mode in (1, 6) else (left, fresh)
    if mode == 4:
        yes = ["ite", q, fresh, left]
    term = ["ite", guard, yes, no]
    body[1][2] = term
    if mode == 5:
        # The original obligation remains equivalent under the forced guard.
        body[2][1] = body[1][1] = term
    start = next(i for i, c in enumerate(commands) if c[0] == "assert")
    if mode == 8:
        commands.insert(start, ["declare-const", "extra", "U"])
        start += 1
        commands.insert(start, ["assert", guard])
    commands[start:start] = [
        ["declare-const", fresh, "U"],
        ["declare-const", p, "Bool"],
        ["declare-const", q, "Bool"],
        ["assert", p],
        ["assert", ["not", q]],
    ]
    return "\n".join(map(spelling, commands))


def let_source(text, index, reflexive=False):
    """Preserve each formula while shadowing Boolean and object bindings."""
    commands = parse("(" + text + "\n)")
    for cmd in commands:
        if cmd[0] != "assert":
            continue
        body = cmd[1]
        if isinstance(body, list) and body[0] == "not" and isinstance(body[1], list):
            app = body[1][1]
            if isinstance(app, list) and app[0] == "f":
                # Resolve an object before shadowing its local name.
                arg = app[2]
                app[2] = ["let", [["x", arg]], ["let", [["x", "q"], ["y", "x"]], "y"]]
                if reflexive:
                    # The source abstraction can ignore the disequality until
                    # it receives a checked unit for this reflexive atom.
                    body = ["or", ["not", ["=", "a0", "a0"]], body]
        # In the inner frame p sees the previous value of saved.
        saved = "|saved|" if index % 2 else "saved"
        cmd[1] = [
            "let",
            [[saved, "p"], ["p", "q"]],
            ["let", [["p", saved], [saved, "p"]], body],
        ]
    return "\n".join(map(spelling, commands))


def check_source(
    args,
    d,
    source,
    sidecar,
    controls,
    gate_controls,
    *,
    expect_refl=False,
    refine=False,
):
    from complete_uf_alethe import complete

    proof, challenge, solution = (
        d / name for name in ("source.alethe", "source.ch", "source.ump")
    )
    complete(
        source,
        sidecar,
        proof,
        args.cadical,
        args.carcara,
        source=True,
        uf_reader=args.um / "smt/build-challenge",
        refine_with=args.solver if refine else None,
    )
    build = [
        args.um / "smt/build-challenge",
        d.parent / "axioms.umd",
        source,
        challenge,
        "--source",
    ]
    run(build)
    cmd = [
        args.um / "smt/translate-alethe-uf",
        source,
        proof,
        solution,
        "--complete",
        "--source",
        "--replay",
        challenge,
        "--cadical",
        "/nonexistent",
    ]
    run(cmd, "challenge proven")
    run([args.um / "check-solution", challenge, solution], "challenge proven")
    if args.native_uf:
        typed_challenge = d / "typed.ch"
        typed_solution = d / "typed.ump"
        typed_solution.unlink(missing_ok=True)
        run(
            [
                args.um / "smt/build-typed-challenge",
                d.parent / "axioms.umd",
                source,
                typed_challenge,
                "--typed-source",
            ]
        )
        run(
            [
                args.um / "smt/translate-typed-uf",
                source,
                proof,
                typed_challenge,
                typed_solution,
            ],
            "challenge proven",
        )
        run(
            [args.um / "check-solution", typed_challenge, typed_solution],
            "challenge proven",
        )
        require(digest(challenge) == digest(typed_challenge), "changed challenge")
        require(digest(solution) == digest(typed_solution), "changed certificate")
    if expect_refl:
        original = proof.read_text()
        target = "(cl (= a0 a0)) :rule refl"
        require(target in original, "missing reflexivity lemma")
        if gate_controls:
            initial = digest(solution)
            proof.write_text(original.replace(target, "(cl (= a0 a1)) :rule refl", 1))
            run(cmd, "invalid reflexivity", 1)
            require(digest(solution) == initial, "published invalid reflexivity")
            proof.write_text(original)
    if gate_controls:
        initial = digest(solution)
        text = proof.read_text()
        mutations = (
            (
                "(cl (not (xor p q)) p q)",
                "(cl (not (xor p q)) p (not q))",
                "incorrect source gate",
            ),
            (":rule implies_pos", ":rule implies_neg1", "incorrect source gate"),
            (
                ":rule and_pos :args (0)",
                ":rule and_pos :args (1)",
                "incorrect source gate",
            ),
            (":rule not_not", ":rule false", "incorrect double negation"),
        )
        if args.boolean_uf:
            mutations = (
                (":rule equiv_pos1", ":rule equiv_pos2", "incorrect source gate"),
                (
                    "(cl true) :rule true",
                    "(cl false) :rule true",
                    "incorrect source gate",
                ),
                (
                    ":rule or_neg :args (2)",
                    ":rule or_neg :args (0)",
                    "incorrect source gate",
                ),
                (":rule not_not", ":rule false", "incorrect double negation"),
            )
        if args.object_ite_uf:
            mutations = [
                (old, new, "incorrect object ite step")
                for old, new in (
                    ("(assume choice0.true.a p)", "(assume choice0.true.a q)"),
                    ("(ite true ", "(ite false "),
                    (":rule ite_simplify", ":rule refl"),
                    (":discharge (choice0.true.a)", ":discharge (i0)"),
                )
            ]
        for old, new, error in mutations:
            prefix, marker, suffix = text.partition("(anchor :step lemma.")
            require(old in prefix, "missing gate mutation target")
            proof.write_text(prefix.replace(old, new, 1) + marker + suffix)
            run(cmd, error, 1)
            require(digest(solution) == initial, "failed gate replay replaced output")
        proof.write_text(text)
    if controls:
        initial = digest(solution)
        text = proof.read_text()
        mutated = text.replace(":args (0)", ":args (1)", 1)
        require(mutated != text, "missing source projection")
        proof.write_text(mutated)
        run(cmd, "incorrect source projection", 1)
        proof.write_text(text)
        original = source.read_text()
        changed = original.replace("(= b a)", "(= b b)", 1)
        require(changed != original, "ineffective source change")
        source.write_text(changed)
        run(cmd, "incorrect source assumption", 1)
        run(build)
        source.write_text(original)
        run([args.um / "check-solution", challenge, solution], "invalid solution", 1)
        run(cmd, code=1)
        require(digest(solution) == initial, "published a mismatched proof")


def check_boolean_fixtures(args):
    """Exercise empty source clauses separately from constant SAT atoms."""
    formulas = {
        "empty": "false",
        "nested": "(and p (and q false))",
        "both": "(and false (= p false))",
        "embedded": "(and (or false false p) (= p false))",
        "signs": "(and (or (not (not (not (not p)))) q) (not p) (not q))",
        "aliases": "(and (not (and p q)) (= (and (not (not p)) q) true))",
        "symmetry": "(and (= p q) (not (= q p)))",
    }
    for name, formula in formulas.items():
        work = args.out / name
        work.mkdir()
        source, sidecar = work / "input.smt2", work / "empty.alethe"
        source.write_text(
            "(set-logic QF_UF)(declare-const p Bool)(declare-const q Bool)"
            f"(assert {formula})(check-sat)\n"
        )
        sidecar.write_text("")
        require(run([args.reference, source]) == "unsat", "invalid Boolean fixture")
        check_source(args, work, source, sidecar, False, False)
    return list(formulas)


def check_preprocessing_controls(args):
    """Exercise two independent conflicts, ID reuse, and failed publication."""
    from complete_uf_alethe import complete

    d = args.out / "preprocessing"
    d.mkdir()
    source, fragment, proof = (
        d / name for name in ("input.smt2", "empty", "source.alethe")
    )
    text = """(set-logic QF_UF)
(declare-sort U 0)
(declare-const lemma.0 U)
(declare-const b U)
(declare-const c U)
(declare-fun f (U) U)
(assert (or (= lemma.0 b) (= lemma.0 c)))
(assert (not (= (f lemma.0) (f b))))
(assert (not (= (f lemma.0) (f c))))
(check-sat)
"""
    source.write_text(text)
    fragment.write_text("")
    require(run([args.reference, source]) == "unsat", "invalid refinement fixture")
    check_source(args, d, source, fragment, False, False, refine=True)
    require(
        proof.read_text().count("(anchor :step lemma.") == 2,
        "expected two EUF conflicts",
    )
    expected = digest(proof)
    source.write_text(text.replace("(assert (not (= (f lemma.0) (f c))))", ""))
    require(run([args.reference, source]) == "sat", "invalid refinement control")
    try:
        complete(
            source,
            fragment,
            proof,
            args.cadical,
            args.carcara,
            source=True,
            refine_with=args.solver,
        )
    except ValueError as exc:
        require("no EUF conflict" in str(exc), "unexpected control failure")
    else:
        raise ValueError("accepted satisfiable source")
    require(digest(proof) == expected, "failed refinement replaced output")
    return "two conflicts verified, SAT control rejected"


def check_direct_controls(args):
    """Both polarities need the defining equality, including when written backwards."""
    from complete_uf_alethe import complete

    d = args.out / "substitution"
    d.mkdir()
    source, fragment, proof = (
        d / n for n in ("input.smt2", "pre.alethe", "source.alethe")
    )
    definition = "(assert (= (f a) b))"
    text = f"""(set-logic QF_UF)
(declare-sort U 0)
(declare-const a U)
(declare-const b U)
(declare-const c U)
(declare-fun f (U) U)
(declare-const p Bool)
{definition}
(assert (or p (= (f b) c)))
(assert (or (not p) (= (f b) c)))
(assert (or p (not (= (f (f a)) c))))
(assert (or (not p) (not (= (f (f a)) c))))
(check-sat)
"""
    source.write_text(text)
    require(run([args.reference, source]) == "unsat", "invalid substitution fixture")
    check_preprocessed(args, d, source, "unsat", {}, False)
    require(
        fragment.read_text().count(":rule cong") >= 2, "missing guarded congruences"
    )
    expected = digest(proof)
    source.write_text(text.replace(definition, ""))
    require(run([args.reference, source]) == "sat", "invalid substitution control")
    try:
        complete(
            source,
            fragment,
            proof,
            args.cadical,
            args.carcara,
            source=True,
            uf_reader=args.um / "smt/build-challenge",
        )
    except ValueError as exc:
        require("abstraction was not refuted" in str(exc), str(exc))
    else:
        raise ValueError("unguarded substitution")
    require(digest(proof) == expected, "failed completion replaced output")
    return "guarded congruences verified, SAT control rejected"


def check_preprocessed(args, d, source, answer, report, fixture):
    pre = d / "pre"
    fragment = pre.with_suffix(".alethe")
    result = run(
        [
            args.solver,
            "--quiet",
            "--preprocessing-mode=" + args.preprocess_uf,
            *(["--export-preprocessing-lemmas"] if args.direct_preprocessing else []),
            "--no-uf-symmetry-breaking",
            "--export-cnf-reduction=core",
            "--export-alethe-fragment",
            pre,
            source,
        ]
    )
    require(result == answer, "preprocessing disagrees with reference")
    report["preprocessing"] = args.preprocess_uf
    if answer == "sat":
        require(
            not pre.exists() and not fragment.exists(),
            "preprocessed SAT published proof",
        )
    else:
        check_source(
            args,
            d,
            source,
            fragment,
            False,
            False,
            refine=not args.direct_preprocessing,
        )
        if args.native_completion:
            tool = args.um / "smt/translate-typed-uf"
            native = d / "native.alethe"
            certificate = d / "native.ump"
            challenge = d / "typed.ch"
            run(
                [
                    tool,
                    "--complete",
                    source,
                    fragment,
                    args.cadical,
                    native,
                    "--refine-with",
                    args.solver,
                ]
            )
            require(
                run([args.carcara, "check", "--expand-let-bindings", native, source])
                == "valid",
                "native proof rejected",
            )
            run([tool, source, native, challenge, certificate], "challenge proven")
            run(
                [args.um / "check-solution", challenge, certificate], "challenge proven"
            )
            if not fixture:
                report["native_completed"] = report.get("native_completed", 0) + 1
        proof = (d / "source.alethe").read_text()
        extra = proof.count("(anchor :step lemma.") - fragment.read_text().count(
            "(anchor :step lemma."
        )
        if args.direct_preprocessing:
            require(extra == 0, "unexpected residual lemma")
        if fixture:
            require(
                (
                    fragment.stat().st_size > 0
                    if args.direct_preprocessing
                    else not fragment.stat().st_size and extra == 1
                ),
                "expected early EUF closure",
            )
            report["early_fixture"] = "verified"
        else:
            for key, value in (
                ("preprocessed_verified", 1),
                ("empty_fragments", int(not fragment.stat().st_size)),
                ("added_lemmas", extra),
            ):
                report[key] = report.get(key, 0) + value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("solver", "um", "cadical", "reference", "carcara", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--logic", choices=("lra", "uf"), required=True)
    parser.add_argument(
        "--direct-uf", action="store_true", help="compare v40 prepared replay with v1"
    )
    parser.add_argument(
        "--complete-uf",
        action="store_true",
        help="check full prepared EUF proofs without a replay solver",
    )
    parser.add_argument(
        "--source-uf",
        action="store_true",
        help="also replay projected original EUF assertions",
    )
    parser.add_argument(
        "--gates-uf", action="store_true", help="wrap EUF obligations in Boolean gates"
    )
    parser.add_argument(
        "--boolean-uf",
        action="store_true",
        help="exercise Boolean equivalence, constants, signs and variadic gates",
    )
    parser.add_argument(
        "--object-ite-uf",
        action="store_true",
        help="exercise object-valued conditional terms",
    )
    parser.add_argument(
        "--let-uf", action="store_true", help="exercise simultaneous EUF let bindings"
    )
    parser.add_argument(
        "--unused-sort-uf",
        action="store_true",
        help="preserve spare object sort declarations in EUF let cases",
    )
    parser.add_argument(
        "--reflexive-uf",
        action="store_true",
        help="require missing object reflexivity units in the source proof",
    )
    parser.add_argument(
        "--preprocess-uf",
        choices=("basic", "auto"),
        help="also certify a preprocessed source export without symmetry breaking",
    )
    parser.add_argument(
        "--direct-preprocessing",
        action="store_true",
        help="require a source proof without residual solving",
    )
    parser.add_argument("--count", type=int, default=250)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument(
        "--native-uf",
        action="store_true",
        help="compare typed native source replay byte for byte",
    )
    parser.add_argument(
        "--native-completion",
        action="store_true",
        help="also complete the direct preprocessing fragment in C",
    )
    args = parser.parse_args()
    if args.native_completion:
        if not args.direct_preprocessing:
            parser.error("--native-completion requires --direct-preprocessing")
        args.native_uf = True
    if args.native_uf:
        args.source_uf = True
    require(os.environ.get("SLURM_JOB_ID"), "qualification requires SLURM")
    args.out.mkdir(parents=True, exist_ok=False)
    u = args.um
    lra = args.logic == "lra"
    if args.direct_preprocessing and not args.preprocess_uf:
        parser.error("--direct-preprocessing requires --preprocess-uf")
    if args.preprocess_uf:
        args.source_uf = True
    if args.reflexive_uf:
        args.unused_sort_uf = True
    if args.unused_sort_uf:
        args.let_uf = True
    if args.let_uf:
        args.object_ite_uf = True
    if args.object_ite_uf:
        args.boolean_uf = True
    if args.boolean_uf:
        args.gates_uf = True
    if args.gates_uf:
        args.source_uf = True
    if args.source_uf:
        args.complete_uf = True
    if args.complete_uf:
        args.direct_uf = True
    require(not (args.direct_uf and lra), "--direct-uf requires --logic uf")
    rng = random.Random(args.seed)
    counts = Counter()
    report = {
        "job": os.environ["SLURM_JOB_ID"],
        "seed": args.seed,
        "count": args.count,
        "logic": args.logic,
        "timeout_per_stage": 30,
        "solver_version": run([args.solver, "--version"]),
        "binary_sha256": {
            p.name: digest(p)
            for p in (
                args.solver,
                args.reference,
                args.cadical,
                args.carcara,
                u / "check-solution",
                u / "smt/prove-lra" if lra else u / "smt/translate-alethe-uf",
            )
        },
    }
    if args.native_uf:
        for tool in ("build-typed-challenge", "translate-typed-uf"):
            report["binary_sha256"][tool] = digest(u / "smt" / tool)
    axioms = args.out / "axioms.umd"
    run([u / "build-axioms", "--fragment", "finitary" if lra else "equality", axioms])
    if args.direct_preprocessing:
        report["direct"] = check_direct_controls(args)
    elif args.preprocess_uf:
        report["refinement_controls"] = check_preprocessing_controls(args)
    if args.boolean_uf:
        report["boolean_fixtures"] = check_boolean_fixtures(args)
    if lra:
        generate_real = runpy.run_path(str(ROOT / "tests/lra_export_cli.py"))[
            "generate"
        ]
    fixture = (
        ROOT
        / "docs/examples/alethe"
        / ("real-strict.smt2" if lra else "uf-equality.smt2")
    ).read_text()
    for i in range(-1, args.count):
        with TemporaryDirectory(dir=args.out) as temp:
            d = Path(temp)
            source = d / "source.smt2"
            source.write_text(
                fixture
                if i < 0
                else generate_real(i, rng)[0]
                if lra
                else uf_case(rng, i)
            )
            if args.object_ite_uf and i >= 0:
                text = object_ite_source(source.read_text(), i)
                if args.let_uf:
                    text = let_source(text, i, args.reflexive_uf)
                if args.unused_sort_uf:
                    commands = parse("(" + text + "\n)")
                    commands.insert(1 + i % 3, ["declare-sort", "Spare", "0"])
                    if i % 2:
                        commands.insert(1, ["declare-sort", "|unused sort|", "0"])
                    text = "\n".join(map(spelling, commands))
                source.write_text(text)
            elif args.gates_uf and i >= 0:
                source.write_text(gate_source(source.read_text(), i, args.boolean_uf))
            elif args.source_uf:
                source.write_text(grouped_source(source.read_text(), i))
            prepared, native, challenge, sol = (
                d / name
                for name in ("prepared.smt2", "native", "challenge", "solution")
            )
            sidecar = Path(str(prepared) + ".alethe")
            try:
                answer = run([args.reference, source])
                require(answer in ("sat", "unsat"), "inconclusive reference")
                for fmt, target in (("cnf", native), ("alethe-fragment", prepared)):
                    result = run(
                        [
                            args.solver,
                            "--quiet",
                            "--preprocessing-mode=off",
                            "--export-" + fmt,
                            target,
                            "--export-cnf-reduction="
                            + ("core" if i < 0 else ("none", "core", "mus")[i % 3]),
                            source,
                        ]
                    )
                    require(result == answer, f"reference {answer}, producer {result}")
                if args.preprocess_uf:
                    check_preprocessed(args, d, source, answer, report, i < 0)
                if answer == "sat":
                    require(
                        not any(p.exists() for p in (native, prepared, sidecar)),
                        "SAT published proof",
                    )
                else:
                    assertions, lemmas = compare(native, prepared, sidecar, args.logic)
                    if lra:
                        run(
                            [u / "smt/build-lra-challenge", axioms, prepared, challenge]
                        )
                        run(
                            [
                                u / "smt/prove-lra",
                                challenge,
                                sidecar,
                                sol,
                                "--alethe",
                                "--cadical",
                                args.cadical,
                            ]
                        )
                    else:
                        checked = d / "checked.primo"
                        run([u / "smt/translate-alethe-uf", prepared, sidecar, checked])
                        run([u / "smt/build-challenge", axioms, checked, challenge])
                        run(
                            [
                                u / "smt/prove-cnf",
                                checked,
                                d / "bool.cnf",
                                d / "bool.lrat",
                                "--cadical",
                                args.cadical,
                            ]
                        )
                        run(
                            [
                                u / "smt/prove-lrat",
                                challenge,
                                checked,
                                d / "bool.lrat",
                                sol,
                            ]
                        )
                    run([u / "check-solution", challenge, sol], "challenge proven")
                    if args.direct_uf:
                        direct = d / "direct.umd"
                        run(
                            [
                                u / "smt/build-challenge",
                                axioms,
                                prepared,
                                direct,
                                "--prepared",
                            ]
                        )
                        require(
                            digest(challenge) == digest(direct),
                            "prepared challenge changed",
                        )
                        replay = [
                            u / "smt/translate-alethe-uf",
                            prepared,
                            sidecar,
                            d / "direct.ump",
                            "--replay",
                            direct,
                            "--cadical",
                            args.cadical,
                        ]
                        run(replay, "challenge proven")
                        require(
                            digest(sol) == digest(d / "direct.ump"),
                            "different uM proof",
                        )
                        if i < 0:
                            original = sidecar.read_text()
                            sidecar.write_text(
                                original.replace(
                                    ":rule trans :premises (",
                                    ":rule trans :premises (bad ",
                                    1,
                                )
                            )
                            run(replay, "reference", 1)
                            require(
                                digest(sol) == digest(d / "direct.ump"),
                                "failed replay replaced output",
                            )
                            sidecar.write_text(original)
                        report["direct_uf_verified"] = (
                            report.get("direct_uf_verified", 0) + 1
                        )
                        if args.complete_uf:
                            check_complete(args, d, direct, prepared, sidecar, i < 0)
                            report["complete_uf_verified"] = (
                                report.get("complete_uf_verified", 0) + 1
                            )
                    if args.source_uf:
                        gate_controls = args.gates_uf and i == 1
                        check_source(
                            args,
                            d,
                            source,
                            sidecar,
                            i < 0,
                            gate_controls,
                            expect_refl=args.reflexive_uf and i >= 0,
                        )
                        if gate_controls:
                            report["gate_mutations_rejected"] = (
                                5 if args.reflexive_uf else 4
                            )
                        report["source_uf_verified"] = (
                            report.get("source_uf_verified", 0) + 1
                        )
                    if i < 0:
                        require(len(lemmas) == 1, "fixture must need one theory clause")
                        complete = d / "complete.alethe"
                        header = "".join(
                            f"(assume i{k} {spelling(a)})\n"
                            for k, a in enumerate(assertions)
                        )
                        suffix = (
                            "(step end (cl) :rule resolution :premises (lemma.0 "
                            + " ".join(
                                f"i{assertions.index(opposite(lit))}"
                                for lit in lemmas[0]
                            )
                            + "))\n"
                        )
                        complete.write_text(header + sidecar.read_text() + suffix)
                        run([args.carcara, "check", complete, prepared], "valid\n")
                        if lra:
                            a, b = map(spelling, lemmas[0])
                            unused = "(< x y)"
                            weighted = (
                                f"(step lemma.0.sum (cl {a} {b}) :rule la_generic :args (1/2 1/2))\n"
                                f"(step lemma.0.weak (cl {a} {b} {unused}) :rule weakening :premises (lemma.0.sum))\n"
                                f"(step lemma.0 (cl {unused} {a} {b}) :rule reordering :premises (lemma.0.weak))\n"
                            )
                            # The new guard needs its own assertion to close the enlarged clause.
                            guarded = d / "guarded.smt2"
                            guarded.write_text(
                                prepared.read_text().replace(
                                    "(check-sat)", "(assert (not (< x y)))\n(check-sat)"
                                )
                            )
                            # This pinned Carcara lacks rule 33 and rational atoms.
                            # Independently check the weighted arithmetic implication with
                            # the exact decimal. uM checks the full, weakened clause below.
                            complete.write_text(
                                header
                                + f"(step lemma.0 (cl {a} {b}) :rule la_generic :args (0.5 0.5))\n"
                                + suffix
                            )
                            run([args.carcara, "check", complete, prepared], "valid\n")
                            sidecar.write_text(weighted)
                            run(
                                [
                                    u / "smt/build-lra-challenge",
                                    axioms,
                                    guarded,
                                    challenge,
                                ]
                            )
                            run(
                                [
                                    u / "smt/prove-lra",
                                    challenge,
                                    sidecar,
                                    sol,
                                    "--alethe",
                                    "--cadical",
                                    args.cadical,
                                ]
                            )
                            run(
                                [u / "check-solution", challenge, sol],
                                "challenge proven",
                            )
                            bad = weighted.replace("lemma.0.weak))", "unbound))")
                            sidecar.write_text(bad)
                            run(
                                [
                                    u / "smt/prove-lra",
                                    challenge,
                                    sidecar,
                                    sol,
                                    "--alethe",
                                ],
                                "step lemma.0:",
                                1,
                            )
                        else:
                            text = sidecar.read_text()
                            require(
                                ":rule symm" in text
                                and ":rule trans" in text
                                and ":rule cong" in text,
                                "missing equality rules",
                            )
                            sidecar.write_text(
                                text.replace(
                                    ":rule trans :premises (",
                                    ":rule trans :premises (unbound ",
                                    1,
                                )
                            )
                            run(
                                [
                                    u / "smt/translate-alethe-uf",
                                    prepared,
                                    sidecar,
                                    d / "bad",
                                ],
                                "reference",
                                1,
                            )
                            before = "(step lemma.0.empty"
                            n = len(
                                re.findall(
                                    r"^\(step lemma\.0\.e\d+ ", text, re.MULTILINE
                                )
                            )
                            ghost = (
                                f"(step lemma.0.e{n} (cl (= ghost ghost)) :rule refl)\n"
                            )
                            sidecar.write_text(text.replace(before, ghost + before, 1))
                            run(
                                [
                                    u / "smt/translate-alethe-uf",
                                    prepared,
                                    sidecar,
                                    d / "bad",
                                ],
                                "undeclared object term ghost",
                                1,
                            )
                        report["fixture"] = {
                            "carcara": "valid",
                            "kernel": "challenge proven",
                            "negative_reference": "rejected",
                        }
                if i >= 0:
                    counts[answer] += 1
            except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
                import shutil

                shutil.copytree(d, args.out / "failure")
                counts[
                    "timeout" if isinstance(exc, subprocess.TimeoutExpired) else "error"
                ] += 1
                report["failure"] = {"index": i, "diagnostic": str(exc)}
                raise
            finally:
                report["counts"] = dict(counts)
                (args.out / "summary.json").write_text(
                    json.dumps(report, indent=2) + "\n"
                )


if __name__ == "__main__":
    main()
