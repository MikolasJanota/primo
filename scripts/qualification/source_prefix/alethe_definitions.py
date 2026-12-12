"""Write an original-input Alethe fragment from Primo's Real definitions and clauses."""

import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from quantifier_pool_check import copy_tree, parse, serialize, tokenize


def proof_definitions(source, records):
    """Translate ordered QF_LRA source-prefix definitions into proof-local macros."""
    definitions = []
    names = set()
    for record in parse(records) if isinstance(records, str) else records:
        if (
            not isinstance(record, list)
            or len(record) != 3
            or record[0] != ":define-real"
            or not isinstance(record[1], str)
            or not isinstance(record[2], list)
            or len(record[2]) != 4
            or record[2][0] != "ite"
        ):
            raise ValueError("expected a ground Real ITE definition")
        _, symbol, term = record
        name = symbol.strip("|")
        if name in names:
            raise ValueError(f"duplicate definition of {symbol}")
        names.add(name)
        definitions.append((symbol, term))

    if not definitions:
        return []
    # An abbreviation must be fresh even if the input quoted its name.
    for token in tokenize(source) if isinstance(source, str) else source.names:
        if token.strip("|") in names:
            raise ValueError(f"proof definition shadows input name {token}")
    pending = names.copy()
    header = []
    for symbol, term in definitions:
        # The source-prefix writer prints integral Reals as bare numerals.
        # In a proof-local ITE Carcara needs Real branches even for constants.
        term = copy_tree(term)
        nodes = [term]
        while nodes:
            args = nodes.pop()
            for i, token in enumerate(args):
                if isinstance(token, list):
                    nodes.append(token)
                elif token.strip("|") in pending:
                    raise ValueError(f"{symbol} uses {token} before its definition")
                elif token.isascii() and token.isdecimal():
                    args[i] = token + ".0"
        header.append(f"(define-fun {symbol} () Real {serialize(term)})\n")
        pending.remove(symbol.strip("|"))
    return header


def write_fragment(source, definitions, sidecar, stream):
    for line in proof_definitions(source.read_text(), definitions.read_text()):
        stream.write(line.encode())
    with sidecar.open("rb") as clauses:
        shutil.copyfileobj(clauses, stream)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("source", "definitions", "sidecar"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    write_fragment(args.source, args.definitions, args.sidecar, sys.stdout.buffer)


if __name__ == "__main__":
    main()
