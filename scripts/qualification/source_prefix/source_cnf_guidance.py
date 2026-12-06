"""Generate candidate Alethe lemmas by solving the native CNF with its registered Real atoms."""

import re
from collections import defaultdict
from pathlib import Path

from source_order_clauses import inequality, name, parse, serialize


def core_request(source, path):
    """Name original assertions in a single non-incremental, quantifier-free query."""
    text = source.read_text()
    prefix = "$qf_core_"
    while prefix in text:
        prefix += "_"
    declarations = []
    assertions = []
    checks = 0
    for cmd in parse(text):
        if cmd[0] in ("set-info", "set-option", "exit"):
            continue
        if cmd[0] == "check-sat":
            checks += 1
        elif checks:
            raise ValueError("assertion-core guidance requires one final check-sat")
        elif cmd[0] in (
            "set-logic",
            "declare-fun",
            "declare-const",
            "define-fun",
            "declare-sort",
            "define-sort",
        ):
            declarations.append(serialize(cmd))
        elif cmd[0] == "assert" and len(cmd) == 2:
            assertions.append(serialize(cmd[1]))
        else:
            raise ValueError(f"unsupported assertion-core command {cmd[0]}")
    if checks != 1 or not assertions:
        raise ValueError("expected one check-sat with assertions")
    header = "\n".join(declarations) + "\n"
    named = "".join(
        f"(assert (! {term} :named {prefix}{i}))\n" for i, term in enumerate(assertions)
    )
    path.write_text(
        "(set-option :produce-unsat-cores true)\n"
        + header
        + named
        + "(check-sat)\n(get-unsat-core)\n"
    )
    return prefix, header, assertions


def core_source(reply, request, path):
    prefix, header, assertions = request
    forms = parse(reply)
    if (
        len(forms) != 2
        or forms[0] != "unsat"
        or not isinstance(forms[1], list)
        or not forms[1]
    ):
        raise ValueError("expected unsat followed by a nonempty named assertion core")
    names = {prefix + str(i): i for i in range(len(assertions))}
    if any(not isinstance(n, str) or n not in names for n in forms[1]) or len(
        set(forms[1])
    ) != len(forms[1]):
        raise ValueError("unknown or repeated assertion-core name")
    indices = sorted(names[n] for n in forms[1])
    path.write_text(
        header
        + "".join(f"(assert {assertions[i]})\n" for i in indices)
        + "(check-sat)\n"
    )
    return indices


def write_query(path, source, variable_count, clauses, selected):
    declarations = [
        cmd
        for cmd in parse(source.read_text())
        if cmd[0] == "declare-const"
        and cmd[2] == "Real"
        or cmd[0] == "declare-fun"
        and cmd[2:] == [[], "Real"]
    ]
    symbols = {name(cmd[1]) for cmd in declarations}
    prefix = "$guide_bool_"
    while any(symbol.startswith(prefix) for symbol in symbols):
        prefix += "_"

    def literal(k):
        n = abs(k)
        term = selected[n][0] if n in selected else prefix + str(n)
        return term if k > 0 else f"(not {term})"

    with path.open("w") as stream:
        stream.write("(set-logic QF_LRA)\n")
        for decl in declarations:
            stream.write(serialize(decl) + "\n")
        for i in range(1, variable_count + 1):
            if i not in selected:
                stream.write(f"(declare-const {prefix}{i} Bool)\n")
        for line in clauses:
            tokens = [int(t) for t in line.split()]
            if (
                not tokens
                or tokens[-1] != 0
                or any(not 0 < abs(k) <= variable_count for k in tokens[:-1])
            ):
                raise ValueError("invalid DIMACS clause")
            literals = [literal(k) for k in tokens[:-1]]
            if len(literals) > 1:
                body = f"(or {' '.join(literals)})"
            else:
                body = literals[0] if literals else "false"
            stream.write(f"(assert {body})\n")
        stream.write("(check-sat)\n")
    return dict.fromkeys(symbols, "Real")


def normalized(coefficients, bound, strict):
    terms = {k: c for k, c in coefficients.items() if c}
    if not terms:
        return None
    scale = abs(terms[min(terms)])
    key = (
        tuple(sorted((k, c / scale) for k, c in terms.items())),
        bound / scale,
        strict,
    )
    return key, 1 / scale


def guided_lemmas(path: Path, first, rows, sorts):
    """Renumber closed groups and connect equivalent signed half-spaces in both directions."""
    steps = parse(path.read_text())
    ids = {}
    for step in steps:
        if (
            len(step) != 7
            or step[0] != "step"
            or not isinstance(step[1], str)
            or not re.fullmatch(r"lemma\.[0-9]+(?:\.(?:sum|weak))?", step[1])
            or step[1] in ids
            or not isinstance(step[2], list)
            or step[2][:1] != ["cl"]
        ):
            raise ValueError("unexpected Alethe conflict step")
        _, number, *suffix = step[1].split(".")
        ids[step[1]] = ".".join(["lemma", str(first + int(number)), *suffix])
    atoms = {}
    count = first
    lines = []
    for step in steps:
        step[1] = ids[step[1]]
        if step[5] == ":premises":
            step[6] = [ids[reference] for reference in step[6]]
        for literal in step[2][1:]:
            atom = literal[1] if literal[0] == "not" else literal
            if isinstance(atom, list) and atom[0] in ("<", "<=", ">", ">="):
                atoms[serialize(atom)] = atom
        lines.append(serialize(step) + "\n")
        count += step[4] == "la_generic"

    originals = defaultdict(list)
    for spelling, cs, bound, strict in rows:
        for positive in (True, False):
            sign = 1 if positive else -1
            shape = normalized(
                {k: sign * c for k, c in cs.items()},
                sign * bound,
                strict if positive else not strict,
            )
            if shape is not None:
                key, scale = shape
                originals[key].append((spelling, positive, scale))

    guide_count = count - first
    for spelling, atom in atoms.items():
        # Alethe can print a quoted numeric-looking symbol without its bars.
        # The arithmetic sidecar parser accepts signed numeral tokens. Avoid
        # creating an implication for an ambiguous spelling in this signature.
        if any(
            token in sorts
            for token in re.findall(r"(?<=[ (])-[0-9]+(?:\.[0-9]+)?(?=[ )])", spelling)
        ):
            continue
        try:
            shape = normalized(*inequality(atom, sorts))
        except ValueError:
            continue
        if shape is None:
            continue
        key, scale = shape
        for other, positive, factor in originals[key]:
            if positive and other == spelling:
                continue
            literal = other if positive else f"(not {other})"
            opposite = f"(not {other})" if positive else other
            for left, right, a, b in (
                (opposite, spelling, factor, scale),
                (f"(not {spelling})", literal, scale, factor),
            ):
                weights = " ".join(
                    f"{w.numerator}.0" if w.denominator == 1 else str(w) for w in (a, b)
                )
                lines.append(
                    f"(step lemma.{count} (cl {left} {right}) :rule la_generic :args ({weights}))\n"
                )
                count += 1
    return "".join(lines), guide_count, count - first - guide_count
