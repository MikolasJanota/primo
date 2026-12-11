"""Measure the backward slice of a hash-pinned, newline-delimited default Alethe proof."""

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

# These frozen files use nullary proof definitions, unique IDs, one command
# per line, and no comments or string literals. Quoted symbols are one token.
TOKENS = re.compile(rb"\|[^|]*\||[^()\s]+")
ATTRIBUTES = {b":premises", b":discharge", b":args"}


def inspect(proof):
    lines = proof.splitlines(keepends=True)
    definitions = set()
    labels = set()
    for line in lines:
        words = TOKENS.findall(line)
        op, label = words[:2]
        if op == b"anchor":
            continue
        if op not in (b"define-fun", b"assume", b"step"):
            raise ValueError(f"unknown command {op!r}")
        names = definitions if op == b"define-fun" else labels
        if label in names:
            raise ValueError(f"duplicate name {label!r}")
        names.add(label)
    if definitions & labels or not re.match(rb"^\(step\s+\S+\s+\(cl\s*\)", lines[-1]):
        raise ValueError(
            "expected disjoint definition and step IDs and final empty clause"
        )
    needed = {TOKENS.findall(lines[-1])[1]}
    used_definitions = set()
    anchors = set()
    previous_needed = False
    live = bytearray(len(lines))
    counts, sizes, dead, dead_bytes = (Counter() for _ in range(4))
    for i in reversed(range(len(lines))):
        line = lines[i]
        words = TOKENS.findall(line)
        op, label = words[:2]
        rule = op
        if op == b"step":
            rule_at = words.index(b":rule")
            rule = words[rule_at + 1]
        if op == b"anchor":
            keep = words[2] in anchors
            anchors.discard(words[2])
        elif op == b"define-fun":
            keep = label in used_definitions
            if keep:
                used_definitions.update(definitions.intersection(words[4:]))
        else:
            keep = label in needed or previous_needed
            previous_needed = keep and rule == b"subproof"
            if previous_needed:
                anchors.add(label)
            if keep and op == b"step":
                used_definitions.update(definitions.intersection(words[2:rule_at]))
                # Only premise/discharge lists name proof IDs. Numeric rule
                # arguments in the frozen files are separate from these lists.
                attribute = None
                for word in words[rule_at + 2 :]:
                    if word in ATTRIBUTES:
                        attribute = word
                    elif attribute in (b":premises", b":discharge"):
                        if word not in labels:
                            raise ValueError(f"unknown proof ID {word!r}")
                        needed.add(word)
            elif keep:
                used_definitions.update(definitions.intersection(words[2:]))
        name = rule.decode()
        counts[name] += 1
        sizes[name] += len(line)
        if keep:
            live[i] = 1
        else:
            dead[name] += 1
            dead_bytes[name] += len(line)
    if anchors or previous_needed:
        raise ValueError("unmatched subproof dependency")
    sliced = b"".join(line for line, keep in zip(lines, live, strict=True) if keep)
    return sliced, {
        "commands": counts,
        "bytes": sizes,
        "unused_commands": dead,
        "unused_bytes": dead_bytes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proof", type=Path)
    parser.add_argument("sha256", help="expected digest from the frozen replay ledger")
    parser.add_argument("--write-slice", type=Path)
    args = parser.parse_args()
    proof = args.proof.read_bytes()
    if hashlib.sha256(proof).hexdigest() != args.sha256:
        parser.error("frozen proof digest differs")
    sliced, result = inspect(proof)
    if args.write_slice:
        with args.write_slice.open("xb") as stream:
            stream.write(sliced)
    print(json.dumps(result | {"slice_sha256": hashlib.sha256(sliced).hexdigest()}))


if __name__ == "__main__":
    main()
