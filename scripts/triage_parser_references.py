#!/usr/bin/env python3
"""Apply an explicit, identity-bound admission-policy audit to raw comparator results."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


def classify(raw, metadata, root: Path, catalog):
    expected = {(r["version"], r["fixture"]): r for r in catalog["records"]}
    counts = Counter()
    rows = []
    identities_match = set(catalog["reference_tools"]) == {"blazing", "dolmen"} and all(
        metadata["tools"][name] == identity
        for name, identity in catalog["reference_tools"].items()
    )
    for item in raw["rows"]:
        row = dict(item)
        row["classification"] = "pass" if not item["failures"] else "unresolved"
        audit = expected.get((item["version"], item["fixture"]))
        if item["failures"] and identities_match and audit:
            input_path = root / (item["version"] + "-" + item["fixture"]) / "input.smt2"
            same = (
                item["input_sha256"] == audit["input_sha256"]
                and hashlib.sha256(input_path.read_bytes()).hexdigest()
                == item["input_sha256"]
                and sorted(item["failures"]) == sorted(audit["failures"])
                and all(
                    f
                    in {
                        "blazing_events-verdict",
                        "blazing-syntax-verdict",
                        "dolmen-typing-verdict",
                    }
                    for f in item["failures"]
                )
            )
            for name, observation in audit["observed"].items():
                result = json.loads(
                    (
                        root
                        / (item["version"] + "-" + item["fixture"])
                        / (name + ".json")
                    ).read_text()
                )
                same = same and result["exit"] == observation["exit"]
                same = same and observation["stderr_contains"] in result["stderr"]
            if same:
                row["classification"] = audit["classification"]
                row["basis"] = audit["basis"]
        counts[row["classification"]] += 1
        rows.append(row)
    if not identities_match:
        counts["reference-identity-mismatch"] += 1
    return {
        "reference_identities_match": identities_match,
        "counts": dict(counts),
        "rows": rows,
        "unresolved": counts["unresolved"] + counts["reference-identity-mismatch"],
        "scope": catalog["scope"],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--catalog", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    result = classify(
        json.loads((args.raw / "summary.json").read_text()),
        json.loads((args.raw / "metadata.json").read_text()),
        args.raw,
        json.loads(args.catalog.read_text()),
    )
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["counts"], sort_keys=True))
    return int(result["unresolved"] != 0)


if __name__ == "__main__":
    raise SystemExit(main())
