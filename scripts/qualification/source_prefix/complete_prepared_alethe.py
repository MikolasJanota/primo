"""Justify a prepared QF_LRA clause stream before replaying its native refutation."""

import argparse
from pathlib import Path

from compare_carcara import check, run
from complete_source_clauses import NumberedClauses, SourceClauses, Unsupported
from conditional_comparisons import connect_conditional_comparisons
from easy_corpus import digest, save
from source_order_clauses import name, parse, serialize


def signed_atom(lit):
    if isinstance(lit, list) and lit[0] == "not":
        return -1, lit[1]
    return 1, lit


def read_prefix(prefix):
    if isinstance(prefix, str):
        (doc,) = parse(prefix)
    else:
        doc = prefix
    if (
        len(doc) != 4
        or doc[0] not in ("primo-source-prefix-v2", "primo-source-prefix-v3")
        or [section[0] for section in doc[1:]] != ["bindings", "cnf", "theory"]
    ):
        raise Unsupported("expected v2 or v3 bindings, cnf and theory")
    bindings, cnf, theory = (s[1:] for s in doc[1:])
    definitions = []
    for term in bindings:
        if not isinstance(term, list) or term[:1] != [":define-real"]:
            break
        definitions.append(term)
    if bool(definitions) != (doc[0] == "primo-source-prefix-v3"):
        raise Unsupported("Real definitions require a v3 prefix")
    remaining = bindings[len(definitions) :]
    if isinstance(prefix, str):
        # Diagnostic callers can edit and replay the returned definition text.
        return "\n".join(map(serialize, definitions)), remaining, cnf, theory
    return definitions, remaining, cnf, theory


def read_exports(problem, prepared, bindings, cnf, theory, sidecar):
    for conditional in problem.aux.values():
        _, children, _ = problem.nodes[conditional]
        if [problem.nodes[c][2] for c in children] != ["Bool", "Real", "Real"]:
            raise Unsupported("expected a Bool guard and two Real branches")
    refs = [0] + [problem.term(node, {}) for node in bindings]
    if any(problem.nodes[i][2] != "Bool" for i in refs[1:]):
        raise Unsupported("expected Boolean SAT variable bindings")
    if (prepared is None) != (sidecar is None):
        raise ValueError("the prepared statement and sidecar must be supplied together")
    forms = parse(prepared) if prepared is not None else []
    fresh = {
        cmd[1]
        for cmd in forms
        if cmd[:1] == ["declare-fun"]
        and cmd[2:] == [[], "Bool"]
        and name(cmd[1]) not in problem.symbols
    }
    fresh_reals = {
        cmd[1]
        for cmd in forms
        if cmd[:1] == ["declare-fun"]
        and cmd[2:] == [[], "Real"]
        and name(cmd[1]) not in problem.symbols
    }
    if prepared is not None and fresh_reals != set(problem.aux):
        raise ValueError("prepared Real declarations differ from prefix definitions")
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
    if prepared is None:
        # The checked publication uses a single numbered prefix. Selected input
        # clauses must still be justified from the original assertions.
        for row in cnf:
            if row[:1] != ["clause"]:
                raise ValueError("missing numbered clause")
            literals = tuple(map(int, row[1:]))
            if any(not 0 < abs(lit) < len(refs) for lit in literals):
                raise ValueError("unbound prefix literal")
            clauses.append(literals)
    else:
        for row, form in zip(cnf, assertions, strict=True):
            terms = form[1:] if isinstance(form, list) and form[0] == "or" else [form]
            clauses.append(match(row, terms, True))
        if not fresh.issubset(atom_ids):
            raise ValueError("incomplete or aliased gate map")
    # The exporter writes one step per line. A zero-weight premise gives a
    # three-step proof of one numbered theory clause (write_alethe_real_lemma).
    lines = iter(sidecar.splitlines(keepends=True)) if sidecar is not None else None
    groups = []
    for record in theory:
        steps = record[2:]
        rules = [step[4] for step in steps]
        if record[0] != "lemma" or rules not in (
            ["la_generic"],
            ["la_generic", "weakening", "reordering"],
        ):
            raise Unsupported("unexpected native theory proof")
        raw = None
        if lines is not None:
            raw = "".join(next(lines, "") for _ in steps)
            if parse(raw) != steps:
                raise ValueError("theory proof differs between prefix and sidecar")
        groups.append((raw, steps[-1]))
        clauses.append(match(record[1], steps[-1][2][1:], False))
    if lines is not None and any(line.strip() for line in lines):
        raise ValueError("unmatched trailing sidecar step")
    return refs, clauses, len(cnf), groups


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


def solve(clauses, cadical, directory, label, *, common_body=None, units=()):
    cnf, trace = (directory / (label + ext) for ext in (".cnf", ".lrat"))
    if common_body is None:
        cnf.write_text(clauses.dimacs())
    else:
        # All local calls share the original clauses. Only the header count
        # and the trailing assumption units vary, so format the body once.
        with cnf.open("wb") as stream:
            stream.write(
                f"p cnf {len(clauses.refs) - 1} {len(clauses.clauses) - 1}\n".encode()
            )
            stream.write(common_body)
            stream.write("".join(f"{u} 0\n" for u in units).encode())
    res = run(
        [cadical, "-q", "-n", "--lrat", "--no-binary", "--no-factor", cnf, trace],
        directory,
        label,
        20,
    )
    if res.get("rc") != 20:
        raise Unsupported(f"{label}: expected UNSAT, got {res}")
    return trace.read_text()


def justify(problem, target, label, cadical, directory, common_body):
    conclusion = " ".join(problem.lit(k) for k in target)
    # Prove the clause by contradiction. Local unit assumptions are discharged
    # before the result can participate in the final prepared-CNF replay.
    tags = [f"{label}.a{i}" for i in range(len(target))]
    local = NumberedClauses(
        problem.refs, problem.clauses + [(-k,) for k in target], problem.labels + tags
    )
    trace = solve(
        local,
        cadical,
        directory,
        label,
        common_body=common_body,
        units=(-k for k in target),
    )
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


def complete(source, prepared, prefix, sidecar, cadical, out, *, publication=False):
    definitions, bindings, cnf, theory = read_prefix(prefix)
    problem = SourceClauses(
        source,
        definitions,
        publication=publication,
        normalize_negations=True,
        normalize_ite_discharge=True,
    )
    for assertion in problem.assertions:
        problem.term(assertion, {})
    refs, clauses, count, groups = read_exports(
        problem, prepared, bindings, cnf, theory, sidecar
    )
    first_bridge = len(problem.clauses)
    connect_conditional_comparisons(problem)
    # These IDs precede all native clauses, so omit_native preserves them.
    branch_ids = range(first_bridge, len(problem.clauses))
    connect_conditional_equalities(problem)
    targets = [f"prepared.{i}" for i in range(count)]
    replay = NumberedClauses(
        [""] + [problem.lit(i) for i in refs[1:]],
        [()] + clauses,
        [""] + targets + [""] * len(groups),
    )
    trace = solve(replay, cadical, out, "prepared")
    steps, used = replay.resolution_slice(trace)
    selected = {i for i in used if i < len(replay.clauses)}
    native_inputs = [
        (i, group)
        for i, group in enumerate(groups, count + 1)
        if not publication or i in selected
    ]

    def selected_groups():
        for number, (raw, conclusion) in native_inputs:
            if raw is None:
                steps = theory[number - count - 1][2:]
                raw = "".join(serialize(step) + "\n" for step in steps)
            yield raw, conclusion

    problem.build("", native_groups=selected_groups())
    native = []
    for (number, _), local in zip(native_inputs, sorted(problem.native), strict=True):
        replay.labels[number] = problem.labels[local]
        native.append(problem.lines[local])
    problem.omit_native()
    closing = replay.write_resolution(steps, used, True, "prepared.r")
    dependencies = set()
    justified = []
    # For named definitions replay the slice of the prepared CNF used by LRAT.
    # References in the final proof keep their original prepared clause IDs.
    obligations = (
        sorted(i - 1 for i in selected if i <= count)
        if definitions or publication
        else range(count)
    )
    common_body = problem.dimacs().partition("\n")[2].encode() if obligations else b""
    for index in obligations:
        label, clause = targets[index], clauses[index]
        target = [
            problem.variables[refs[abs(k)]] * (1 if k > 0 else -1) for k in clause
        ]
        used, steps = justify(problem, target, label, cadical, out, common_body)
        dependencies.update(used)
        justified.extend(steps)
    lines = [problem.lines[i] for i in sorted(dependencies & problem.assumptions)]
    lines += [problem.lines[i] for i in sorted(dependencies - problem.assumptions)]
    if justified or not publication:
        lines += ["(step prepared.false (cl (not false)) :rule false)\n"] + justified
    lines.extend(native)
    lines.extend(closing)
    return problem.write_proof(lines), {
        "prepared_clauses": count,
        "native_lemmas": len(groups),
        "justified_prepared": len(obligations),
        "available_conditional_bridges": len(branch_ids),
        "used_conditional_bridges": sum(i in branch_ids for i in dependencies),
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
    for flag, filename in (
        ("--export-alethe-fragment", "prepared.smt2"),
        ("--export-source-prefix", "prefix"),
    ):
        result = run(
            [
                args.primo,
                "--quiet",
                "--preprocessing-mode=off",
                flag,
                args.out / filename,
                args.source,
            ],
            args.out,
            filename + "-export",
            20,
        )
        if (
            result.get("rc") != 0
            or (args.out / (filename + "-export.out")).read_text().strip() != "unsat"
        ):
            raise Unsupported("export failed: " + filename)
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
