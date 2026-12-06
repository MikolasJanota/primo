#!/usr/bin/env python3
"""Select closed Primo arithmetic lemmas whose clauses omit generated Real ITE names."""

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from quantifier_pool_check import parse, serialize


def source_only_clauses(text):
    groups = {}
    for step in parse(text):
        if len(step) != 7 or step[0] != "step":
            raise ValueError("expected an exported arithmetic step")
        match = re.fullmatch(r"lemma\.(\d+)(?:\.(?:sum|weak))?", step[1])
        if not match:
            raise ValueError(f"unrecognized step identifier {step[1]}")
        groups.setdefault(match[1], []).append(step)

    output = []
    kept = 0
    for number, group in groups.items():
        if any("$primo_ite_" in serialize(step[2]) for step in group):
            continue
        old_id = f"lemma.{number}"
        new_id = f"lemma.{kept}"
        for step in group:
            step[1] = new_id + step[1][len(old_id) :]
            if step[-2] == ":premises":
                names = {old_id + suffix for suffix in ("", ".sum", ".weak")}
                if any(ref not in names for ref in step[-1]):
                    raise ValueError("cross-group references cannot be renumbered")
                step[-1] = [new_id + ref[len(old_id) :] for ref in step[-1]]
            output.append(serialize(step) + "\n")
        kept += 1
    return "".join(output), kept, len(groups)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sidecar", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists() and args.output.samefile(args.sidecar):
        parser.error("the output must differ from the input")
    text, kept, total = source_only_clauses(args.sidecar.read_text())
    args.output.write_text(text)
    print(f"kept {kept}/{total} closed lemma groups")


if __name__ == "__main__":
    main()
