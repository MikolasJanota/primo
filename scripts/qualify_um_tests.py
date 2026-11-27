#!/usr/bin/env python3
"""Qualify uM test prerequisites and reject incomplete suite logs."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from micromath_stress import digest
from replay_checker_handoff import CADICAL_SHA256
from replay_checker_update import FUZZ_BINARIES, build_hashes


def prepare(checker: Path, report: Path, revision: str, cadical: Path) -> dict:
    checker, cadical = checker.resolve(), cadical.resolve()
    hashes = build_hashes(checker, report, revision, required=FUZZ_BINARIES)
    if digest(cadical) != CADICAL_SHA256:
        raise ValueError("test SAT solver differs from qualified CaDiCaL")
    discovered = checker / "sat/cadical/build/cadical"
    if not discovered.exists() and not discovered.is_symlink():
        discovered.parent.mkdir(parents=True, exist_ok=True)
        discovered.symlink_to(cadical)
    if not discovered.is_file() or digest(discovered) != CADICAL_SHA256:
        raise ValueError("uM test discovery points to an unqualified SAT solver")
    return {
        "checker_git": revision,
        "binary_sha256": hashes,
        "test_solver": str(discovered),
        "test_solver_sha256": CADICAL_SHA256,
    }


def check_log(log: Path) -> None:
    text = log.read_text()
    if re.search(r"\bskip(?:ped|ping)?\b", text, re.IGNORECASE):
        raise ValueError("uM suite reports skipped tests")
    for marker in ("LRA: source challenges,", "LIA: universal cut laws,"):
        if marker not in text:
            raise ValueError("missing arithmetic suite success marker: " + marker)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare")
    for name in ("checker", "build-report", "cadical", "output"):
        prep.add_argument("--" + name, type=Path, required=True)
    prep.add_argument("--checker-git", required=True)
    check = sub.add_parser("check-log")
    check.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        result = prepare(args.checker, args.build_report, args.checker_git, args.cadical)
        args.output.write_text(json.dumps(result, indent=2) + "\n")
    else:
        check_log(args.log)


if __name__ == "__main__":
    main()
