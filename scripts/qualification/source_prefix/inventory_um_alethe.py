"""Index all written commands in the hash-pinned default Alethe replay cohort."""

import argparse
import csv
import hashlib
from collections import Counter
from pathlib import Path

from alethe_definitions import parse, serialize


def pinned(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"digest mismatch: {path}")
    return data.decode()


def term_shape(term, definitions, sorts):
    """Describe the outer constructor without expanding shared term DAGs."""
    negations = 0
    while True:
        if isinstance(term, str) and term in definitions:
            term = definitions[term]
        elif isinstance(term, list) and term[0] == "not":
            negations += 1
            term = term[1]
        else:
            break

    def sort(t):
        if isinstance(t, str):
            return sorts.get(t, "Real")
        if t[0] == "ite":
            return sort(t[2])
        return "Real" if t[0] in ("+", "-", "*", "/") else "Bool"

    name = sort(term)
    if isinstance(term, list):
        name += f"/{term[0]}/{len(term) - 1}"
        if term[0] in ("=", "ite"):
            name += "/" + sort(term[-1])
    elif term in ("true", "false"):
        name += "/" + term
    return f"{negations}:{name}"


def mechanism(rule, literals, definitions, sorts, previous, args):
    """Record the arguments that select a distinct proof recipe inside equality and scope rules."""

    def expand(t):
        while isinstance(t, str) and t in definitions:
            t = definitions[t]
        return t

    if rule in ("cong", "ite_simplify", "trans", "refl"):
        eq = expand(literals[0])
        if not isinstance(eq, list) or len(eq) != 3 or eq[0] != "=":
            raise ValueError(f"unexpected {rule} conclusion {eq}")
        left, right = map(expand, eq[1:])
        if rule == "cong":
            changed = ",".join(
                str(k)
                for k, (a, b) in enumerate(zip(left[1:], right[1:], strict=True))
                if a != b
            )
            return f"{left[0]}/{len(left) - 1} positions={changed}"
        if rule == "ite_simplify":
            return "condition=" + str(expand(left[1]))
        return (
            "operand="
            + term_shape(eq[1], definitions, sorts).split(":")[1].split("/")[0]
        )
    if rule == "subproof":
        return "last=" + previous
    if rule == "la_generic":
        signs = []
        for a in args:
            value = serialize(a)
            unsigned = value.removeprefix("(- ").removesuffix(")").lstrip("-")
            numerator = unsigned.split("/")[0]
            is_zero = not numerator.replace(".", "").strip("0")
            signs.append(
                "0" if is_zero else "-" if value.startswith(("-", "(-")) else "+"
            )
        return "weights=" + "".join(signs)
    return ""


def inventory(proof, source, *, details=False):
    definitions = {}
    sorts = {"true": "Bool", "false": "Bool"}
    for form in parse(source):
        if form[0] in ("declare-const", "declare-fun"):
            sorts[form[1]] = form[-1]
        elif form[0] == "define-fun":
            sorts[form[1]] = form[3]
    frames = []
    previous = ""
    for cmd in parse(proof):
        op, label = cmd[:2]
        rule = op
        attrs = {}
        literals = []
        if op == "define-fun":
            _, label, params, sorts[label], definitions[label] = cmd
            if params:
                raise ValueError(f"non-ground macro {label}")
        elif op == "anchor":
            if cmd[:2] != ["anchor", ":step"] or len(cmd) != 3:
                raise ValueError(f"unexpected anchor {cmd}")
            label = cmd[2]
        elif op == "assume":
            literals = cmd[2:]
        elif op == "step":
            attrs = dict(zip(cmd[3::2], cmd[4::2], strict=True))
            rule = attrs[":rule"]
            if cmd[2][0] != "cl":
                raise ValueError(f"missing clause at {label}")
            literals = cmd[2][1:]
        else:
            raise ValueError(f"unexpected command {op}")
        names = [serialize(t) for t in literals]
        args = attrs.get(":args", [])
        shape = (
            rule,
            len(frames),
            len(attrs.get(":premises", [])),
            len(attrs.get(":discharge", [])),
            len(literals),
            len(names) - len(set(names)),
            " ".join(term_shape(t, definitions, sorts) for t in literals),
            " ".join(serialize(a) for a in args)
            if rule != "la_generic"
            else " ".join(
                "-" if serialize(a).lstrip("(").startswith("-") else "+" for a in args
            ),
        )
        if details:
            multiplicity = sorted(c for c in Counter(names).values() if c > 1)
            shape += (
                " ".join(map(str, multiplicity)),
                mechanism(rule, literals, definitions, sorts, previous, args),
            )
        yield shape, label
        previous = rule
        if op == "anchor":
            frames.append(label)
        elif rule == "subproof" and (not frames or frames.pop() != label):
            raise ValueError(f"unmatched subproof {label}")
    if frames:
        raise ValueError(f"unclosed anchors {frames}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("ledger", "proofs", "sources", "output"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    with args.ledger.open() as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 395 or len({int(r["index"]) for r in rows}) != 395:
        raise ValueError("expected 395 distinct frozen inputs")
    counts = Counter()
    first = {}
    for row in rows:
        index = int(row["index"])
        proof = pinned(args.proofs / str(index) / "proof.alethe", row["alethe_sha256"])
        source = pinned(args.sources / row["path"], row["source_sha256"])
        for shape, label in inventory(proof, source, details=args.details):
            counts[shape] += 1
            first.setdefault(shape, (index, label))
    with args.output.open("x") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            (
                "rule",
                "scope_depth",
                "premises",
                "discharges",
                "width",
                "written_duplicates",
                "literal_shapes",
                "arguments_or_signs",
                *(("duplicate_multiplicities", "mechanism") if args.details else ()),
                "occurrences",
                "first_index",
                "first_id",
            )
        )
        for shape, count in sorted(counts.items()):
            writer.writerow((*shape, count, *first[shape]))


if __name__ == "__main__":
    main()
