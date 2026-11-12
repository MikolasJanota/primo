#!/usr/bin/env python3
"""Index native arithmetic witnesses by dense conflict/cut ID and byte range.

This is attribution metadata, not a new proof checker or certificate format.
One expression or cut is parsed at a time; expanded Micromath proofs are absent.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from fractions import Fraction
from pathlib import Path

from check_lia_certificate import inequality as integer_inequality
from check_lra_certificate import name
from lia_coefficients import replay_cut
from minimize_lra_coefficients import Lexer, coefficient


def height(values):
    return max((abs(v).bit_length() for v in values), default=0)


def shape(node):
    """Syntactic input complexity, deliberately separate from measured runtime."""
    stack = [(node, 1)]
    result = {
        "nodes": 0,
        "depth": 0,
        "numeric_bits": 0,
        "multiplications": 0,
        "divisions": 0,
    }
    while stack:
        item, depth = stack.pop()
        result["nodes"] += 1
        result["depth"] = max(result["depth"], depth)
        if isinstance(item, list):
            if item:
                result["multiplications"] += item[0] == "*"
                result["divisions"] += item[0] == "/"
            stack.extend((child, depth + 1) for child in item)
        elif item and item[0] in "-0123456789":
            try:
                value = Fraction(item)
            except ValueError:
                continue
            result["numeric_bits"] = max(
                result["numeric_bits"], height((value.numerator, value.denominator))
            )
    return result


def span_hash(source, start, end):
    h = hashlib.sha256()
    with source.open("rb") as stream:
        stream.seek(start)
        remaining = end - start
        while remaining:
            block = stream.read(min(65536, remaining))
            if not block:
                raise ValueError("truncated certificate span")
            h.update(block)
            remaining -= len(block)
    return h.hexdigest()


def index_certificate(source):
    with source.open("rb") as stream:
        lex = Lexer(stream)
        lex.take("(")
        lex.take("primo-conflicts")
        version, _, _ = lex.expression()
        logic, _, _ = lex.expression()
        if (
            version[0] != "version"
            or logic[0] != "logic"
            or (version[1], logic[1]) not in (("2", "QF_LRA"), ("3", "QF_LIA"))
        ):
            raise ValueError("unsupported native arithmetic envelope")
        lex.take("(")
        lex.take("signature")
        sorts = {}
        while lex.peek() != ")":
            decl, _, _ = lex.expression()
            sorts[name(decl[1])] = decl[3]
        lex.take(")")
        lex.take("(")
        lex.take("cnf")
        lex.skip_body()
        lex.take("(")
        lex.take("conflicts")
        index = 0
        while lex.peek() != ")":
            start = lex.take("(")[1]
            kind = lex.take()[0]
            record = {
                "index": index,
                "kind": kind,
                "start": start,
                "cuts": [],
                "premises": 0,
                "shape": {},
            }
            if kind == "conflict-lra" and logic[1] == "QF_LRA":
                parts, weights = [], []
                while lex.peek() != ")":
                    pair, _, _ = lex.expression()
                    parts.append(pair[0])
                    weights.append(coefficient(pair[1]))
                record.update(
                    premises=len(parts),
                    nonzero_weights=sum(bool(w) for w in weights),
                    weight_bits=max(
                        (height((w.numerator, w.denominator)) for w in weights),
                        default=0,
                    ),
                    shape=shape(parts),
                )
            elif kind == "conflict-lia" and logic[1] == "QF_LIA":
                lex.take("(")
                lex.take("premises")
                rows, expressions = {}, []
                while lex.peek() != ")":
                    premise, _, _ = lex.expression()
                    label = name(premise[0])
                    if label in rows:
                        raise ValueError("duplicate premise label")
                    rows[label] = integer_inequality(premise[1], sorts)
                    expressions.append(premise[1])
                record.update(premises=len(rows), shape=shape(expressions))
                lex.take(")")
                lex.take("(")
                lex.take("proof")
                concluded = False
                while lex.peek() != ")":
                    instruction, cut_start, cut_end = lex.expression()
                    if instruction[0] == "contradiction":
                        row, bound = rows[name(instruction[1])]
                        if row or bound >= 0:
                            raise ValueError("invalid indexed contradiction")
                        concluded = True
                        break
                    if instruction[0] != "cut" or concluded:
                        raise ValueError("invalid cut index")
                    label, divisor = name(instruction[1]), int(instruction[2])
                    if label in rows:
                        raise ValueError("duplicate cut label")
                    refs = instruction[3:]
                    operands = [rows[name(ref[0])] for ref in refs]
                    weights = [int(ref[1]) for ref in refs]
                    result = replay_cut(operands, weights, divisor)
                    rows[label] = result
                    record["cuts"].append(
                        {
                            "index": len(record["cuts"]),
                            "label": label,
                            "start": cut_start,
                            "end": cut_end,
                            "sha256": span_hash(source, cut_start, cut_end),
                            "references": len(refs),
                            "nonzero_weights": sum(bool(w) for w in weights),
                            "weight_bits": height(weights),
                            "divisor_bits": divisor.bit_length(),
                            "result_variables": len(result[0]),
                            "result_bits": height([*result[0].values(), result[1]]),
                        }
                    )
                if not concluded:
                    raise ValueError("missing contradiction")
                lex.take(")")
            else:
                raise ValueError("unexpected conflict kind")
            end = lex.take(")")[2]
            record.update(end=end, sha256=span_hash(source, start, end))
            yield record
            index += 1
        lex.take(")")
        lex.take(")")
        if lex.next() is not None:
            raise ValueError("trailing certificate content")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.output.open("x") as output:
        for record in index_certificate(args.source):
            output.write(json.dumps(record) + "\n")


if __name__ == "__main__":
    main()
