"""Justify a v2 prepared QF_LRA clause stream before replaying its native refutation."""

import argparse
from pathlib import Path

from compare_carcara import check, run
from complete_source_clauses import NumberedClauses, SourceClauses, Unsupported
from easy_corpus import digest, save
from source_order_clauses import parse, serialize


def signed_atom(lit):
    if isinstance(lit, list) and lit[0] == "not":
        return -1, lit[1]
    return 1, lit


def read_exports(problem, prepared, prefix, sidecar):
    (doc,) = parse(prefix)
    if len(doc) != 4 or [doc[0], *(s[0] for s in doc[1:])] != [
        "primo-source-prefix-v2",
        "bindings",
        "cnf",
        "theory",
    ]:
        raise Unsupported("expected v2 bindings, cnf and theory")
    bindings, cnf, theory = (s[1:] for s in doc[1:])
    refs = [0] + [problem.term(node, {}) for node in bindings]
    forms = parse(prepared)
    fresh = {
        cmd[1]
        for cmd in forms
        if cmd[:1] == ["declare-fun"]
        and cmd[2:] == [[], "Bool"]
        and cmd[1] not in problem.symbols
    }
    atom_ids = {}
    spellings = {}
    assertions = [cmd[1] for cmd in forms if cmd[0] == "assert"]

    def match(row, terms, allow_gates):
        if row[0] != "clause":
            raise ValueError("missing numbered clause")
        clause = tuple(map(int, row[1:]))
        for signed, term in zip(clause, terms, strict=True):
            sign, atom = signed_atom(term)
            if not 0 < sign * signed <= len(bindings):
                raise ValueError("prefix literal polarity or variable mismatch")
            key, variable = serialize(atom), abs(signed)
            if (
                atom_ids.setdefault(key, variable) != variable
                or spellings.setdefault(variable, key) != key
            ):
                raise ValueError("inconsistent prepared atom numbering")
            gate = allow_gates and isinstance(atom, str) and atom in fresh
            if not gate and atom != bindings[variable - 1]:
                raise ValueError("prefix atom differs from prepared atom")
        return clause

    clauses = []
    for row, form in zip(cnf, assertions, strict=True):
        terms = form[1:] if isinstance(form, list) and form[0] == "or" else [form]
        clauses.append(match(row, terms, True))
    if not fresh.issubset(atom_ids):
        raise ValueError("incomplete or aliased gate map")
    for record, step in zip(theory, parse(sidecar), strict=True):
        if record[0] != "lemma" or record[2:] != [step] or step[4] != "la_generic":
            raise Unsupported("expected matching weighted sidecar step")
        clauses.append(match(record[1], step[2][1:], False))
    return refs, clauses, len(cnf)


def connect_conditional_equalities(problem):
    # Rule 26, with x = I and I = branch as premises. SourceClauses.real_ite
    # supplies the latter equality under its guard.
    for i, (op, args, _) in enumerate(problem.nodes.copy()):
        if op != "=" or len(args) != 2:
            continue
        x, conditional = args
        kind, children, sort = problem.nodes[conditional]
        if kind == "ite" and sort == "Real":
            for branch in children[1:]:
                arm = problem.intern("=", (conditional, branch), "Bool")
                result = problem.intern("=", (x, branch), "Bool")
                problem.add([-i, -arm, result], "eq_transitive")


def solve(clauses, cadical, directory, label):
    cnf, trace = (directory / (label + ext) for ext in (".cnf", ".lrat"))
    cnf.write_text(clauses.dimacs())
    res = run(
        [cadical, "-q", "-n", "--lrat", "--no-binary", "--no-factor", cnf, trace],
        directory,
        label,
        20,
    )
    if res.get("rc") != 20:
        raise Unsupported(f"{label}: expected UNSAT, got {res}")
    return trace.read_text()


def justify(problem, target, label, cadical, directory):
    conclusion = " ".join(problem.lit(k) for k in target)
    # Prove the clause by contradiction. Local unit assumptions are discharged
    # before the result can participate in the final prepared-CNF replay.
    tags = [f"{label}.a{i}" for i in range(len(target))]
    local = NumberedClauses(
        problem.refs, problem.clauses + [(-k,) for k in target], problem.labels + tags
    )
    trace = solve(local, cadical, directory, label)
    used, resolution = local.resolution_steps(trace, True, label + ".r")
    assumptions = [problem.lit(-k) for k in target]
    anchor = label + ".sub"
    lines = [f"(anchor :step {anchor})\n"]
    lines += [
        f"(assume {tag} {term})\n" for tag, term in zip(tags, assumptions, strict=True)
    ]
    lines.extend(resolution)
    complements = " ".join(f"(not {term})" for term in assumptions)
    lines += [
        f"(step {anchor} (cl {complements} false) :rule subproof :discharge ({' '.join(tags)}))\n",
        f"(step {label} (cl {conclusion}) :rule resolution :premises ({anchor} prepared.false))\n",
    ]
    return {i for i in used if i < len(problem.clauses)}, lines


def complete(source, prepared, prefix, sidecar, cadical, out):
    problem = SourceClauses(source, "")
    for form in problem.forms:
        if form[0] == "assert":
            problem.term(form[1], {})
    refs, clauses, count = read_exports(problem, prepared, prefix, sidecar)
    connect_conditional_equalities(problem)
    problem.build(sidecar)
    native = [(problem.labels[i], problem.lines[i]) for i in sorted(problem.native)]
    if len(native) != len(clauses) - count:
        raise ValueError("incomplete sidecar import")
    problem.omit_native()
    targets = [f"prepared.{i}" for i in range(count)]
    replay = NumberedClauses(
        [""] + [problem.lit(i) for i in refs[1:]],
        [()] + clauses,
        [""] + targets + [label for label, _ in native],
    )
    trace = solve(replay, cadical, out, "prepared")
    selected, closing = replay.resolution_steps(trace, True, "prepared.r")
    dependencies = set()
    justified = []
    for label, clause in zip(targets, clauses[:count], strict=True):
        target = [
            problem.variables[refs[abs(k)]] * (1 if k > 0 else -1) for k in clause
        ]
        used, steps = justify(problem, target, label, cadical, out)
        dependencies.update(used)
        justified.extend(steps)
    lines = problem.header + problem.macros
    lines += [problem.lines[i] for i in sorted(dependencies & problem.assumptions)]
    lines += [problem.lines[i] for i in sorted(dependencies - problem.assumptions)]
    lines += ["(step prepared.false (cl (not false)) :rule false)\n"] + justified
    lines += [text for _, text in native] + closing
    return "".join(lines), {
        "prepared_clauses": count,
        "native_lemmas": len(native),
        "sat_variables": len(refs) - 1,
        "selected_prepared_indices": [i - 1 for i in sorted(selected) if i <= count],
        "selected_native_indices": [
            i - count - 1 for i in sorted(selected) if i > count
        ],
        "selected_prepared": sum(i <= count for i in selected),
        "selected_native": sum(i > count for i in selected),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "primo", "cadical", "carcara", "out"):
        parser.add_argument(key, type=lambda s: Path(s).resolve())
    args = parser.parse_args()
    args.out.mkdir(parents=True)
    for flag, name in (
        ("--export-alethe", "prepared.smt2"),
        ("--export-source-prefix", "prefix"),
    ):
        result = run(
            [
                args.primo,
                "--quiet",
                "--preprocessing-mode=off",
                flag,
                args.out / name,
                args.source,
            ],
            args.out,
            name + "-export",
            20,
        )
        if (
            result.get("rc") != 0
            or (args.out / (name + "-export.out")).read_text().strip() != "unsat"
        ):
            raise Unsupported("export failed: " + name)
    side = args.out / "prepared.smt2.alethe"
    proof, receipt = complete(
        args.source.read_text(),
        (args.out / "prepared.smt2").read_text(),
        (args.out / "prefix").read_text(),
        side.read_text(),
        args.cadical,
        args.out,
    )
    file = args.out / "candidate.alethe"
    file.write_text(proof)
    checker = [
        args.carcara,
        "check",
        "--allow-int-real-subtyping",
        "--expand-let-bindings",
    ]
    checked = check(checker, file, args.source, args.out, "check")
    if checked["status"] != "valid":
        raise ValueError(f"Carcara: {checked}")
    checked_file = args.out / "complete.alethe"
    file.rename(checked_file)
    save(
        args.out / "result.json",
        receipt
        | {
            "source_sha256": digest(args.source),
            "proof_sha256": digest(checked_file),
            "prepared_sha256": digest(args.out / "prepared.smt2"),
            "prefix_sha256": digest(args.out / "prefix"),
            "dimacs_sha256": digest(args.out / "prepared.cnf"),
            "sidecar_sha256": digest(side),
            "verdict": checked["status"],
        },
    )


if __name__ == "__main__":
    main()
