#!/usr/bin/env python3
"""Original capture-free let mutations of frozen non-incremental QF_UF seeds."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import benchmark_parser as measurement
from validate_qfuf_models_with_dolmen import COMMAND_TOKEN, command_spans


def wrap_assertions(text, depth, prefix):
    """Unused fresh Bool binders preserve the input's assertions and answers."""
    assert prefix not in text
    pieces = []
    previous = 0
    for start, end, head in command_spans(text):
        if head[0] != "assert":
            continue
        command = text[start:end]
        tokens = (m for m in COMMAND_TOKEN.finditer(command)
                  if not m.group().isspace() and not m.group().startswith(";"))
        assert next(tokens).group() == "("
        head_token = next(tokens)
        assert head_token.group() == "assert"
        body = command[head_token.end() : -1]
        wrappers = "".join(f"(let (({prefix}{i} true)) " for i in range(depth))
        pieces.extend((text[previous:start], "(assert ", wrappers, body, ")" * depth, ")"))
        previous = end
    pieces.append(text[previous:])
    return "".join(pieces)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--solver", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if "SLURM_JOB_ID" not in os.environ:
        parser.error("native mutation batches require SLURM")
    args.out.mkdir(parents=True, exist_ok=False)
    manifest = Path("benchmarks/parser-performance-2025.json")
    entries = [e for e in json.loads(manifest.read_text())["entries"]
               if e["kind"] == "non-incremental" and e["logic"] == "QF_UF"
               and e["bytes"] <= 20000]
    solver = measurement.identity(args.solver)
    reference = measurement.identity(args.reference)
    assert f"git: {args.source_commit}\n" in solver["version"]
    metadata = {"source_commit": args.source_commit, "slurm_job": os.environ["SLURM_JOB_ID"],
                "manifest_sha256": measurement.sha256(manifest),
                "mutator_sha256": measurement.sha256(Path(__file__)), "solver": solver,
                "reference": reference, "input_entries": entries, "mutations_per_seed": 25,
                "timeout_seconds": 5, "memory_bytes": 2 * 1024**3,
                "cpu": min(os.sched_getaffinity(0)),
                "method": "Wrap each assertion with 1..25 unused fresh Bool let bindings; no change to declarations or original assertion text."}
    (args.out / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    completed = 0
    with (args.out / "rows.jsonl").open("w") as log:
        for index, entry in enumerate(entries):
            source = args.root / entry["file"]
            assert measurement.sha256(source) == entry["sha256"]
            text = source.read_bytes().decode("utf-8")
            expected = None
            for depth in range(26):
                current = text if depth == 0 else wrap_assertions(text, depth, "$binding_seed_")
                path = args.out / f"seed-{index}-depth-{depth}.smt2"
                path.write_bytes(current.encode("utf-8"))
                row = {"file": entry["file"], "depth": depth,
                       "sha256": measurement.sha256(path), "runs": {}}
                for name, command in (("indexed", [solver["path"], "--quiet", "--check-model"]),
                                      ("reference", [reference["path"]])):
                    observed = measurement.execute(command + [str(path.resolve())], 5,
                                                   metadata["memory_bytes"], metadata["cpu"])
                    status, answers = measurement.answer_status(observed)
                    row["runs"][name] = {**observed, "status": status, "answers": answers}
                log.write(json.dumps(row) + "\n")
                log.flush()
                assert all(run["status"] == "ok" and len(run["answers"]) == 1
                           for run in row["runs"].values()), row
                actual = row["runs"]["indexed"]["answers"]
                assert actual == row["runs"]["reference"]["answers"], row
                if depth == 0:
                    expected = actual
                assert actual == expected, row
                completed += 1
    assert completed == len(entries) * 26 and len(entries) == 4
    summary = {"seeds": len(entries), "original_pass": len(entries),
               "mutation_pass": completed - len(entries), "wrong_answer": 0, "crash": 0,
               "parser_type_error": 0, "timeout": 0, "unsupported": 0,
               "reference_disagreement": 0}
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
