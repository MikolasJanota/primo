#!/usr/bin/env python3
"""Close a Primo prepared EUF Alethe fragment, then check it with Carcara."""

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


def close(work, rows, atoms, cadical, out):
    cnf, trace = work / "query.cnf", work / "query.lrat"
    with cnf.open("w") as stream:
        print("p cnf", len(atoms), len(rows), file=stream)
        for _, clause in rows.values():
            print(*clause, 0, file=stream)
    proc = subprocess.run(
        [cadical, "-q", "-n", "--lrat", "--no-binary", "--no-factor", cnf, trace],
        stdout=subprocess.PIPE,
        check=False,
        timeout=120,
    )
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


def complete(statement, fragment, output, cadical, carcara):
    for path in (statement, fragment):
        require(
            output.resolve() != path.resolve()
            and not (output.exists() and output.samefile(path)),
            "output aliases input",
        )
    commands = parse("(" + statement.read_text() + "\n)")
    require(
        commands[:2]
        == [["set-logic", "QF_UF"], ["set-info", ":primo-input-refs", "true"]]
        and commands[-1] == ["check-sat"],
        "expected a prepared QF_UF statement",
    )
    assertions = [x[1] for x in commands if x[0] == "assert"]
    text = fragment.read_text()
    steps = parse("(" + text + "\n)")
    rows, ids = {}, {}

    def add(label, lits):
        clause = []
        for lit in lits:
            neg = isinstance(lit, list) and lit[0] == "not"
            atom = spelling(lit[1] if neg else lit)
            require(
                atom not in ("true", "false"), "embedded constant in prepared clause"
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
            for i, expr in enumerate(assertions):
                if isinstance(expr, list) and expr[0] == "or":
                    body = " ".join(map(spelling, expr[1:]))
                    print(
                        f"(step c{i} (cl {body}) :rule or :premises (i{i}))", file=out
                    )
                    add(f"c{i}", expr[1:])
                elif expr != "false":
                    add(f"i{i}", [expr])
            print(text, file=out)
            for step in steps:
                if step[0] == "step" and re.fullmatch(r"lemma\.\d+", step[1]):
                    add(step[1], step[2][1:])
            if "false" in assertions:
                print("(step f (cl (not false)) :rule false)", file=out)
                print(
                    f"(step r0 (cl) :rule resolution :premises (i{assertions.index('false')} f))",
                    file=out,
                )
            else:
                close(work, rows, {i: a for a, i in ids.items()}, cadical, out)
        check = subprocess.run(
            [carcara, "check", proof, statement],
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
