#!/usr/bin/env python3
"""Close an EUF fragment against a prepared or restricted original statement."""

import argparse
import os
import re
import subprocess
import tempfile
from pathlib import Path

from check_lra_certificate import parse, require, spelling


def derive(target, hints, emit):
    """Positive RUP subset from the optional LRAT section of the Alethe design note."""
    false = set(target)
    reasons = []
    for label, clause in hints:
        if any(-lit in false for lit in clause):
            continue
        remaining = set(clause) - false
        if not remaining:
            break
        require(len(remaining) == 1, "non-unit hint")
        unit = remaining.pop()
        false.add(-unit)
        reasons.append((unit, label, clause))
    else:
        raise ValueError("no contradiction in the ordered hints")
    for unit, parent, reason in reversed(reasons):
        if -unit in clause:
            clause = tuple(
                dict.fromkeys(
                    [x for x in clause if x != -unit] + [x for x in reason if x != unit]
                )
            )
            label = emit(label, parent, clause)
    require(set(clause) <= set(target), "unresolved propagated literal")
    return label, clause


def reflexive_lemma(out, index, eq):
    """Use the scoped lemma grammar in PreparedUF.md, with one negative premise."""
    label = f"lemma.{index}"
    print(f"(anchor :step {label}.discharge)", file=out)
    print(f"(assume {label}.p0 (not {eq}))", file=out)
    print(f"(step {label}.e0 (cl {eq}) :rule refl)", file=out)
    print(
        f"(step {label}.empty (cl) :rule resolution :premises ({label}.e0 {label}.p0))",
        file=out,
    )
    print(
        f"(step {label}.discharge (cl (not (not {eq})) false) :rule subproof :discharge ({label}.p0))",
        file=out,
    )
    print(f"(step {label}.false (cl (not false)) :rule false)", file=out)
    print(
        f"(step {label}.p0.dn (cl (not (not (not {eq}))) {eq}) :rule not_not)", file=out
    )
    print(
        f"(step {label} (cl {eq}) :rule resolution :premises ({label}.discharge {label}.false {label}.p0.dn))",
        file=out,
    )
    return label


def missing_conflicts(work, solver, commands, equalities, ids, rows, offset):
    """Lift source rows back to EUF. See Original EUF proofs after Basic or Auto preprocessing."""
    declarations = [c for c in commands if c[0].startswith("declare-")]
    reserved = {c[1].strip("|") for c in declarations}
    # A conditional is opaque to congruence. Its arm equalities are ordinary
    # atoms in the residual problem, constrained by the choice clauses.
    symbols = {c[1]: c[-1] for c in declarations if c[0] != "declare-sort"}
    names, terms = {}, {}

    def abstract(expr):
        if not isinstance(expr, list):
            return expr
        if expr[0] != "ite":
            return [abstract(x) for x in expr]
        key = spelling(expr)
        if key not in names:
            arm = expr
            while isinstance(arm, list) and arm[0] == "ite":
                arm = arm[2]
            sort = symbols[arm[0] if isinstance(arm, list) else arm]
            name = f"$proof_choice_{len(names)}"
            while name in reserved:
                name += "_"
            declarations.append(["declare-const", name, sort])
            terms[name] = expr
            names[key] = name
        return names[key]

    # Only the object equalities need theory semantics. All other SAT
    # variables are constrained by the clauses already derived in the proof.
    atoms = {}
    for atom, var in ids.items():
        if atom in equalities:
            atoms[var] = abstract(equalities[atom])
        else:
            name = f"$proof_bool_{var}"
            while name in reserved:
                name += "_"
            declarations.append(["declare-const", name, "Bool"])
            atoms[var] = name
    assertions = []
    for _, clause in rows.values():
        lits = [atoms[x] if x > 0 else ["not", atoms[-x]] for x in clause]
        assertions.append(["assert", lits[0] if len(lits) == 1 else ["or", *lits]])
    source = work / "residual.smt2"
    prepared = work / "residual"
    source.write_text(
        "\n".join(
            map(spelling, [commands[0], *declarations, *assertions, ["check-sat"]])
        )
        + "\n"
    )
    proc = subprocess.run(
        [
            solver,
            "--quiet",
            "--preprocessing-mode=off",
            "--no-uf-symmetry-breaking",
            "--export-cnf-reduction=core",
            "--export-alethe-fragment",
            prepared,
            source,
        ],
        stdout=subprocess.PIPE,
        check=False,
        timeout=120,
    )
    require(
        proc.returncode == 0 and proc.stdout.strip() == b"unsat",
        "no EUF conflict for source clauses",
    )
    steps = parse("(" + prepared.with_suffix(".alethe").read_text() + "\n)")

    # The formula field may itself contain a symbol named lemma.0.
    def rename(node, formula=False):
        if isinstance(node, list):
            return [rename(x, formula) for x in node]
        if formula:
            return terms.get(node, node)
        return re.sub(
            r"^lemma\.(\d+)(?=\.|$)", lambda m: f"lemma.{offset + int(m[1])}", node
        )

    for step in steps:
        require(step[0] in ("anchor", "assume", "step"), "unexpected EUF proof command")
        for i, field in enumerate(step):
            step[i] = rename(field, i == 2 and step[0] != "anchor")
    return steps


def close(work, rows, atoms, cadical, out, retry=None, *, refine=None):
    cnf, trace = work / "query.cnf", work / "query.lrat"
    while True:
        with cnf.open("w") as stream:
            print("p cnf", len(atoms), len(rows), file=stream)
            for _, clause in rows.values():
                print(*clause, 0, file=stream)
        proc = subprocess.run(
            [
                cadical,
                "-q",
                "-n",
                "--lrat",
                "--no-binary",
                "--no-factor",
                cnf,
                trace,
            ],
            stdout=subprocess.PIPE,
            check=False,
            timeout=120,
        )
        if proc.returncode != 10 or b"s SATISFIABLE" not in proc.stdout.splitlines():
            break
        if retry and retry():
            retry = None
        elif refine:
            refine()
            refine = None
            retry = None
        else:
            break
        trace.unlink(missing_ok=True)
    require(
        proc.returncode == 20 and b"s UNSATISFIABLE" in proc.stdout.splitlines(),
        "prepared abstraction was not refuted",
    )
    serial = 0

    def emit(a, b, clause):
        nonlocal serial
        label = f"r{serial}"
        serial += 1
        literals = "".join(
            " " + (atoms[x] if x > 0 else f"(not {atoms[-x]})") for x in clause
        )
        print(
            f"(step {label} (cl{literals}) :rule resolution :premises ({a} {b}))",
            file=out,
        )
        return label

    last = len(rows)
    with trace.open() as stream:
        for line in stream:
            fields = line.split()
            if not fields:
                continue
            key = int(fields[0])
            require(fields[-1] == "0", "unterminated LRAT record")
            if fields[1] == "d":
                require(key == last, "invalid deletion id")
                for old in fields[2:-1]:
                    del rows[int(old)]
                continue
            require(key > last, "non-increasing trace id")
            last = key
            end = fields.index("0", 1)
            target = tuple(map(int, fields[1:end]))
            require(all(abs(x) in atoms for x in target), "unknown SAT atom")
            hints = [rows[int(x)] for x in fields[end + 1 : -1]]
            rows[key] = derive(target, hints, emit)
            if not rows[key][1]:
                return
    raise ValueError("no closing empty clause")


def projections(out, label, expr):
    """Emit indexed Alethe and steps in source order. See the EUF source design note."""
    if isinstance(expr, list) and expr[0] == "and":
        require(len(expr) >= 3, "expected at least two conjuncts")
        for i, child in enumerate(expr[1:]):
            name = f"{label}.{i}"
            print(
                f"(step {name} (cl {spelling(child)}) :rule and :premises ({label}) :args ({i}))",
                file=out,
            )
            yield from projections(out, name, child)
    else:
        yield label, expr


def reduce_signs(name, lits, out):
    """Resolve each written pair of negations before using a SAT literal."""
    for j, lit in enumerate(lits):
        while (
            isinstance(lit, list)
            and lit[0] == "not"
            and isinstance(lit[1], list)
            and lit[1][0] == "not"
        ):
            tag = f"{name}.nn{j}"
            lits[j] = lit[1][1]
            print(
                f"(step {tag} (cl (not {spelling(lit)}) {spelling(lits[j])}) :rule not_not)",
                file=out,
            )
            print(
                f"(step {tag}.r {spelling(['cl', *lits])} :rule resolution :premises ({name} {tag}))",
                file=out,
            )
            name = tag + ".r"
            lit = lits[j]
    return name


def choice_rows(choices, out):
    """Replay::real_ite, instantiated at the object sort, one scope per arm."""
    for i, term in enumerate(choices.values()):
        _, guard, yes, no = term
        for positive, arm in ((True, yes), (False, no)):
            value = "true" if positive else "false"
            label = f"choice{i}.{value}"
            test = guard if positive else ["not", guard]
            fixed = ["ite", value, yes, no]
            eq = ["=", term, arm]
            bound = ["=", guard, value]
            fact = "true" if positive else ["not", "false"]
            other = ["not", "true"] if positive else "false"
            clause = [bound, ["not", guard] if positive else guard, other]
            rule = "equiv_neg1" if positive else "equiv_neg2"
            print(f"(anchor :step {label})", file=out)
            print(f"(assume {label}.a {spelling(test)})", file=out)

            def step(suffix, lits, rule, refs=(), *, label=label):
                premises = (
                    " :premises (" + " ".join(label + "." + r for r in refs) + ")"
                    if refs
                    else ""
                )
                print(
                    f"(step {label}.{suffix} {spelling(['cl', *lits])} :rule {rule}{premises})",
                    file=out,
                )

            step("c", [fact], value)
            step("g", clause, rule)
            step("b", [bound], "resolution", ("g", "a", "c"))
            step("h", [["=", term, fixed]], "cong", ("b",))
            step("v", [["=", fixed, arm]], "ite_simplify")
            step("r", [eq], "trans", ("h", "v"))
            lits = [["not", test], eq]
            print(
                f"(step {label} {spelling(['cl', *lits])} :rule subproof :discharge ({label}.a))",
                file=out,
            )
            yield reduce_signs(label, lits, out), lits


def lift_choices(steps, choices, commands):
    """Reconstruct fresh_auxiliary_constant names in lowering postorder.
    The mapping only proposes a substitution. Both checkers see the source terms.
    """
    reserved = {
        c[1].strip("|") for c in commands if c[0] in ("declare-const", "declare-fun")
    }
    mapping = {}
    serial = 0
    for term in choices.values():
        while (key := f"$primo_ite_{serial}") in reserved:
            serial += 1
        mapping[key] = term
        serial += 1

    def expand(expr):
        if isinstance(expr, list):
            return [expand(x) for x in expr]
        return mapping.get(expr, expr)

    for step in steps:
        if step[0] in ("assume", "step"):
            step[2] = expand(step[2])


def gate_rows(leaves, out, commands, choices, reflexive, equalities):
    """Signed Boolean clauses from Replay::boolean in src/smt/alethe_replay.cpp."""
    seen = set()
    serial = 0

    sorts = {c[1]: c[-1] for c in commands if c[0] in ("declare-const", "declare-fun")}

    def boolean(expr):
        if isinstance(expr, list) and expr[0] == "ite":
            require(len(expr) == 4, "invalid ite arity")
            result = boolean(expr[2])
            require(result == boolean(expr[3]), "mixed ite sorts")
            return result
        head = expr[0] if isinstance(expr, list) else expr
        if head in ("true", "false", "=", "and", "or", "not", "ite", "xor", "=>"):
            return True
        require(head in sorts, "undeclared equality operand")
        return sorts[head] == "Bool"

    def objects(expr):
        if not isinstance(expr, list):
            return
        if expr[0] == "ite":
            require(len(expr) == 4, "invalid object ite")
            key = spelling(expr)
            if key not in choices:
                yield from visit(expr[1])
                yield from objects(expr[2])
                yield from objects(expr[3])
                choices[key] = expr
        else:
            for child in expr[1:]:
                yield from objects(child)

    def visit(expr):
        nonlocal serial
        if not isinstance(expr, list):
            if expr in ("true", "false") and expr not in seen:
                seen.add(expr)
                name = f"g{serial}"
                serial += 1
                lit = expr if expr == "true" else ["not", expr]
                print(f"(step {name} (cl {spelling(lit)}) :rule {expr})", file=out)
                yield name, [lit]
            return
        op, *args = expr
        if op == "=":
            require(
                len(args) == 2 and boolean(args[0]) == boolean(args[1]),
                "invalid equality sorts or arity",
            )
            if not boolean(args[0]):
                if equalities is not None:
                    equalities.setdefault(spelling(expr), expr)
                if args[0] == args[1]:
                    reflexive.setdefault(spelling(expr), None)
                for child in args:
                    yield from objects(child)
                return
        if op == "not":
            require(len(args) == 1, "expected unary not")
            yield from visit(args[0])
            return
        key = spelling(expr)
        if key in seen:
            return
        seen.add(key)
        require(
            op in ("and", "or", "=>", "xor", "ite", "="), "unsupported Boolean gate"
        )
        require(
            len(args) >= 2
            if op in ("and", "or")
            else len(args) == (3 if op == "ite" else 2),
            "wrong gate arity",
        )
        for child in args:
            yield from visit(child)
        # Signed positions in [gate, *operands], numbered from one.
        schemas = {
            "=": [
                ("equiv_pos1", -1, 2, -3),
                ("equiv_pos2", -1, -2, 3),
                ("equiv_neg1", 1, -2, -3),
                ("equiv_neg2", 1, 2, 3),
            ],
            "=>": [
                ("implies_pos", -1, -2, 3),
                ("implies_neg1", 1, 2),
                ("implies_neg2", 1, -3),
            ],
            "xor": [
                ("xor_pos1", -1, 2, 3),
                ("xor_pos2", -1, -2, -3),
                ("xor_neg1", 1, 2, -3),
                ("xor_neg2", 1, -2, 3),
            ],
            "ite": [
                ("ite_pos1", -1, 2, 4),
                ("ite_pos2", -1, -2, 3),
                ("ite_neg1", 1, 2, -4),
                ("ite_neg2", 1, -2, -3),
            ],
        }
        if op in ("and", "or"):
            sign = 1 if op == "and" else -1
            positions = range(2, len(args) + 2)
            indexed, full = (
                ("and_pos", "and_neg") if op == "and" else ("or_neg", "or_pos")
            )
            schemas[op] = [(indexed, -sign, sign * j) for j in positions]
            schemas[op].append((full, sign, *(-sign * j for j in positions)))
        terms = [expr, *args]
        for i, (rule, *positions) in enumerate(schemas[op]):
            name = f"g{serial}"
            serial += 1
            lits = [
                terms[abs(p) - 1] if p > 0 else ["not", terms[-p - 1]]
                for p in positions
            ]
            extra = f" :args ({i})" if rule in ("and_pos", "or_neg") else ""
            print(
                f"(step {name} {spelling(['cl', *lits])} :rule {rule}{extra})", file=out
            )
            name = reduce_signs(name, lits, out)
            yield name, lits

    for _, expr in leaves:
        # A projected false is already the empty input clause. Only
        # embedded constants require a gate and a separate unit proof.
        if expr == "false":
            continue
        if isinstance(expr, list) and expr[0] == "or":
            for child in expr[1:]:
                yield from visit(child)
        else:
            yield from visit(expr)


def source_assertions(commands, statement, uf_reader):
    """Read the same resolved assertions as native EUF replay (PreparedUF.md)."""
    roots = [cmd[1] for cmd in commands if cmd[0] == "assert"]
    pending = roots.copy()
    while pending:
        term = pending.pop()
        if not isinstance(term, list):
            continue
        if term and term[0] == "let":
            proc = subprocess.run(
                [uf_reader, "--expand-lets", statement],
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
            # The reader checks every application as well as binding scope.
            # Keep its diagnostic in the failure receipt, including when the
            # benchmark harness retains only the last line of stderr.
            if proc.returncode:
                detail = proc.stderr.strip().splitlines()
                reason = detail[-1] if detail else f"exit {proc.returncode}"
                reason = reason.removeprefix(f"{statement}:")
                raise ValueError(
                    f"EUF source reader failed during --expand-lets: {reason}"
                )
            rows = parse("(" + proc.stdout + "\n)")
            require(
                len(rows) == len(roots)
                and all(
                    isinstance(r, list) and len(r) == 2 and r[0] == "assert"
                    for r in rows
                ),
                "invalid expanded assertion stream",
            )
            return [r[1] for r in rows], True
        pending.extend(term)
    return roots, False


def complete(
    statement,
    fragment,
    output,
    cadical,
    carcara,
    source=False,
    uf_reader="build-challenge",
    refine_with=None,
):
    require(not refine_with or source, "refinement requires --source")
    for path in (statement, fragment):
        require(
            output.resolve() != path.resolve()
            and not (output.exists() and output.samefile(path)),
            "output aliases input",
        )
    commands = parse("(" + statement.read_text() + "\n)")
    require(
        commands
        and commands[0] == ["set-logic", "QF_UF"]
        and commands[-1] == ["check-sat"],
        "expected a QF_UF statement",
    )
    if source:
        require(
            all(
                cmd[0] in ("declare-sort", "declare-fun", "declare-const", "assert")
                for cmd in commands[1:-1]
            ),
            "unsupported source command",
        )
    else:
        require(
            commands[1] == ["set-info", ":primo-input-refs", "true"],
            "expected prepared statement",
        )
    if source:
        assertions, expanded = source_assertions(commands, statement, uf_reader)
    else:
        assertions = [x[1] for x in commands if x[0] == "assert"]
        expanded = False
    text = fragment.read_text()
    steps = parse("(" + text + "\n)")
    rows, ids = {}, {}

    def add(label, lits):
        clause = []
        for lit in lits:
            neg = isinstance(lit, list) and lit[0] == "not"
            atom = spelling(lit[1] if neg else lit)
            require(
                source or atom not in ("true", "false"),
                "embedded constant in prepared clause",
            )
            var = ids.setdefault(atom, len(ids) + 1)
            clause.append(-var if neg else var)
        rows[len(rows) + 1] = label, tuple(clause)

    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)
        proof = work / "complete.alethe"
        with proof.open("w") as out:
            for i, expr in enumerate(assertions):
                print(f"(assume i{i} {spelling(expr)})", file=out)
            leaves = [(f"i{i}", expr) for i, expr in enumerate(assertions)]
            if source:
                leaves = [
                    leaf
                    for label, expr in leaves
                    for leaf in projections(out, label, expr)
                ]
            empty = next((name for name, expr in leaves if expr == "false"), None)
            for i, (name, expr) in enumerate(leaves):
                if isinstance(expr, list) and expr[0] == "or":
                    body = " ".join(map(spelling, expr[1:]))
                    print(
                        f"(step c{i} (cl {body}) :rule or :premises ({name}))", file=out
                    )
                    name, lits = f"c{i}", expr[1:]
                elif expr == "false":
                    continue
                else:
                    lits = [expr]
                if source:
                    name = reduce_signs(name, lits, out)
                add(name, lits)
            reflexive = {}
            equalities = {} if refine_with else None
            if source:
                choices = {}
                for name, lits in gate_rows(
                    leaves, out, commands, choices, reflexive, equalities
                ):
                    add(name, lits)
                if choices:
                    for name, lits in choice_rows(choices, out):
                        if equalities is not None:
                            equalities.setdefault(spelling(lits[-1]), lits[-1])
                        add(name, lits)
                    lift_choices(steps, choices, commands)
                    text = "\n".join(map(spelling, steps))
            print(text, file=out)
            lemma_count = 0

            def add_lemmas(proof_steps):
                nonlocal lemma_count
                for step in proof_steps:
                    if step[0] == "step" and re.fullmatch(r"lemma\.\d+", step[1]):
                        require(
                            step[1] == f"lemma.{lemma_count}",
                            "non-contiguous lemma IDs",
                        )
                        add(step[1], step[2][1:])
                        if equalities is not None:
                            for lit in step[2][1:]:
                                eq = lit[1] if lit[0] == "not" else lit
                                require(eq[0] == "=", "expected EUF equality")
                                equalities.setdefault(spelling(eq), eq)
                        lemma_count += 1

            add_lemmas(steps)

            def add_reflexive_units():
                nonlocal lemma_count
                # Only reuse atoms already numbered in the source abstraction.
                units = {clause[0] for _, clause in rows.values() if len(clause) == 1}
                index = lemma_count
                for eq in reflexive:
                    if eq in ids and ids[eq] not in units:
                        label = reflexive_lemma(out, index, eq)
                        rows[len(rows) + 1] = label, (ids[eq],)
                        index += 1
                added = index > lemma_count
                lemma_count = index
                return added

            def refine():
                more = missing_conflicts(
                    work, refine_with, commands, equalities, ids, rows, lemma_count
                )
                # close() has already frozen the SAT numbering.
                size = len(ids)
                add_lemmas(more)
                require(len(ids) == size, "refinement introduced an unknown atom")
                for step in more:
                    print(spelling(step), file=out)

            if empty is not None:
                print("(step f (cl (not false)) :rule false)", file=out)
                print(
                    f"(step r0 (cl) :rule resolution :premises ({empty} f))",
                    file=out,
                )
            else:
                close(
                    work,
                    rows,
                    {i: a for a, i in ids.items()},
                    cadical,
                    out,
                    add_reflexive_units if reflexive else None,
                    refine=refine if refine_with else None,
                )
        check = subprocess.run(
            [
                carcara,
                "check",
                *(["--expand-let-bindings"] if expanded else []),
                proof,
                statement,
            ],
            stdout=subprocess.PIPE,
            check=False,
            timeout=120,
        )
        require(
            check.returncode == 0 and check.stdout.strip() == b"valid",
            "Carcara rejected proof",
        )
        os.replace(proof, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("statement", "fragment", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument(
        "--source",
        action="store_true",
        help="use original EUF assertions with Boolean gates",
    )
    parser.add_argument(
        "--uf-reader",
        default="build-challenge",
        help="uM smt/build-challenge for source let expansion",
    )
    parser.add_argument(
        "--refine-with",
        type=Path,
        metavar="PRIMO",
        help="derive missing source EUF conflicts after preprocessing",
    )
    parser.add_argument("--cadical", default="cadical")
    parser.add_argument("--carcara", default="carcara")
    try:
        complete(**vars(parser.parse_args()))
    except (
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        OSError,
        subprocess.TimeoutExpired,
    ) as exc:
        raise SystemExit(f"cannot complete prepared proof: {exc}") from exc
