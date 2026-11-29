#!/usr/bin/env python3
"""Original contract fixtures: independent token events, syntax and typing.

Only SLURM runs may execute the comparators. No external implementation or
fixture is imported. Expected admission follows the selected Primo fragment;
independent tool-policy differences require explicit primary-source triage.
Lexical normalization consumes reference event records,
never reparses reference output with Primo.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import socket
import subprocess
from collections import Counter
from pathlib import Path

VERSIONS = ("2.0", "2.5", "2.6", "2.7")


def normalize_events(output: str, version: str, *, reference: bool):
    events = []
    for line in output.splitlines():
        tag, separator, payload = line.partition(" ")
        if not separator:
            raise ValueError("malformed token-event record")
        raw = bytes.fromhex(payload)
        if tag == "symbol" and reference and raw.startswith(b"|"):
            if not raw.endswith(b"|"):
                raise ValueError("malformed quoted reference symbol")
            raw = raw[1:-1]
        if tag == "hex":
            raw = raw.lower()
        if tag == "decimal":
            whole, point, fraction = raw.partition(b".")
            if not point:
                raise ValueError("malformed decimal record")
            raw = whole + b"." + (fraction.rstrip(b"0") or b"0")
        if tag == "string":
            if not (raw.startswith(b'"') and raw.endswith(b'"')):
                raise ValueError("malformed string record")
            data = raw[1:-1]
            decoded = bytearray()
            i = 0
            while i < len(data):
                byte = data[i]
                if (
                    version == "2.0"
                    and byte == 92
                    and i + 1 < len(data)
                    and data[i + 1] in (34, 92)
                ):
                    i += 1
                    byte = data[i]
                elif version != "2.0" and byte == 34:
                    if i + 1 >= len(data) or data[i + 1] != 34:
                        raise ValueError("malformed doubled quote")
                    i += 1
                decoded.append(byte)
                i += 1
            raw = bytes(decoded)
        events.append((tag, raw.hex()))
    return events


def fixtures(version: str):
    legacy = version == "2.0"
    quoted = '"a\\"b\\\\c\\q"' if legacy else '"a""b\\c"'
    vocabulary = (
        "( ! _ as let forall exists par NUMERAL DECIMAL STRING BINARY HEXADECIMAL"
    )
    vocabulary += " match lambda declare-const define-const declare-sort-parameter"
    vocabulary += " declare-datatype declare-datatypes reset reset-assertions get-model"
    vocabulary += " check-sat-assuming |let| |match| |lambda| || )"
    # expected syntax is separate from strict well-formedness. Semantic-gate
    # fixtures deliberately do not demand rejection by an untyped comparator.
    yield {"id": "vocabulary", "kind": "lex", "text": vocabulary, "valid": True}
    yield {
        "id": "atoms",
        "kind": "lex",
        "text": "( |a b| |line\nname| :56 :key 0 42 0.500 #x00aF #b001 "
        + quoted
        + " )",
        "valid": True,
    }
    yield {
        "id": "adjacent-delimiters",
        "kind": "lex",
        "text": '(x)y;comment\n|z|"str"',
        "valid": True,
    }
    for name, token in [
        ("leading-zero", "00"),
        ("empty-hex", "#x"),
        ("bad-binary", "#b12"),
        ("comma-symbol", "a,b"),
        ("quoted-backslash", "|a\\b|"),
        ("quoted-control", "|a\x01b|"),
        ("empty-keyword", ":"),
        ("bad-decimal", "0."),
        ("unterminated-symbol", "|abc"),
    ]:
        yield {"id": name, "kind": "lex", "text": token, "valid": False}
    yield {"id": "unicode-name", "kind": "lex", "text": "|é|", "valid": not legacy}
    yield {
        "id": "string-linebreak",
        "kind": "lex",
        "text": '"a\nb"',
        "valid": not legacy,
    }
    yield {"id": "unicode-comment", "kind": "lex", "text": "; é\n", "valid": not legacy}
    prefix = f"(set-info :smt-lib-version {version})"
    scripts = [
        (
            "boolean",
            "(set-logic QF_UF)(declare-fun p () Bool)(assert p)(check-sat)(exit)",
            True,
            True,
        ),
        (
            "parallel-let-11",
            "(set-logic QF_LIA)(assert (= (let ((x 10)) (let ((x 1) (y x)) (+ x y))) 11))(check-sat)",
            True,
            True,
        ),
        (
            "lexical-definition",
            "(set-logic QF_UF)(declare-fun a () Bool)(define-fun f ((x Bool)) Bool a)(assert (let ((a true)) (f a)))(check-sat)",
            True,
            True,
        ),
        (
            "quantifier-shadowing",
            "(set-logic UF)(declare-sort U 0)(assert (forall ((x U) (x U)) (= x x)))(check-sat)",
            True,
            True,
        ),
        ("empty-let", "(set-logic QF_UF)(assert (let () true))", False, False),
        (
            "malformed-let",
            "(set-logic QF_UF)(assert (let ((x true false)) x))",
            False,
            False,
        ),
        ("empty-quantifier", "(set-logic UF)(assert (forall () true))", False, False),
        ("empty-application", "(set-logic QF_UF)(assert ())", False, False),
        ("extra-check-arg", "(set-logic QF_UF)(check-sat true)", False, False),
        (
            "reserved-declaration",
            "(set-logic QF_UF)(declare-fun let () Bool)",
            False,
            False,
        ),
        ("string-assertion", '(set-logic QF_UF)(assert "false")', True, False),
        (
            "sort-mismatch",
            "(set-logic QF_UF)(declare-sort U 0)(declare-fun a () U)(assert a)",
            True,
            False,
        ),
        (
            "metadata-list",
            "(set-info :custom (:key foo (bar 0)))(set-logic QF_UF)(check-sat)",
            True,
            None,
        ),
        (
            "metadata-reserved-list",
            "(set-info :custom (let))(set-logic QF_UF)(check-sat)",
            version in ("2.6", "2.7"),
            None,
        ),
        (
            "legacy-source",
            "(set-info :source " + quoted + ")(set-logic QF_UF)(check-sat)",
            True,
            None,
        ),
    ]
    for name, text, syntax, wf in scripts:
        yield {
            "id": name,
            "kind": "script",
            "text": prefix + text,
            "valid": syntax,
            "well_formed": wf,
        }
    for name, text in [
        (
            "duplicate-parallel-let",
            "(set-logic QF_UF)(assert (let ((x true) (|x| false)) x))",
        ),
        (
            "duplicate-formal",
            "(set-logic QF_UF)(define-fun f ((x Bool) (|x| Bool)) Bool x)",
        ),
    ]:
        yield {
            "id": name,
            "kind": "semantic",
            "text": prefix + text,
            "valid": False,
            "well_formed": False,
        }
    yield {
        "id": "exit-tail",
        "kind": "script",
        "text": prefix + "(set-logic QF_UF)(exit)garbage(",
        "valid": True,
        "well_formed": None,
        "skip_lex": True,
    }


def execute(command, timeout: float):
    try:
        p = subprocess.run(command, capture_output=True, timeout=timeout, check=False)
        return {
            "command": command,
            "exit": p.returncode,
            "stdout": p.stdout.decode("utf-8", errors="replace"),
            "stderr": p.stderr.decode("utf-8", errors="replace"),
        }
    except subprocess.TimeoutExpired as error:
        return {
            "command": command,
            "exit": None,
            "stdout": (error.stdout or b"").decode(errors="replace"),
            "stderr": (error.stderr or b"").decode(errors="replace"),
        }


def identity(path: Path):
    result = execute([str(path), "--version"], 20)
    if result["exit"] != 0:
        raise ValueError("tool version check failed: " + str(path))
    return {
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "version": result["stdout"] + result["stderr"],
    }


def matches_verdict(result, expected, rejection_codes=(2,)):
    # A signal, timeout or validator-internal failure is never a passing rejection.
    return result["exit"] == 0 if expected else result["exit"] in rejection_codes


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--probe", type=Path, required=True)
    p.add_argument("--blazing", type=Path, required=True)
    p.add_argument("--dolmen", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--timeout", type=float, default=10)
    args = p.parse_args()
    if not os.environ.get("SLURM_JOB_ID"):
        p.error("reference batches require a SLURM allocation")
    tools = {
        name: Path(getattr(args, name)).resolve()
        for name in ("probe", "blazing", "dolmen")
    }
    args.out.mkdir(parents=True, exist_ok=False)
    metadata = {
        "slurm_job": os.environ["SLURM_JOB_ID"],
        "host": socket.gethostname(),
        "timeout_seconds": args.timeout,
        "tools": {name: identity(path) for name, path in tools.items()},
        "driver_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "comparison": "strict fixtures from pinned specifications; direct full category/payload/parenthesis events; separate untyped syntax and typed common-fragment checks",
    }
    (args.out / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    rows = []
    counts = Counter()
    for version in VERSIONS:
        for case in fixtures(version):
            directory = args.out / (version + "-" + case["id"])
            directory.mkdir()
            path = (directory / "input.smt2").resolve()
            path.write_text(case["text"])
            row = {
                "version": version,
                "fixture": case["id"],
                "kind": case["kind"],
                "input_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "failures": [],
            }
            results = {}
            if not case.get("skip_lex"):
                results["primo_events"] = execute(
                    [
                        str(tools["probe"]),
                        "events",
                        "preload",
                        version,
                        "strict",
                        str(path),
                    ],
                    args.timeout,
                )
                results["blazing_events"] = execute(
                    [str(tools["blazing"]), "events", version, str(path)], args.timeout
                )
                expected = case["valid"] if case["kind"] == "lex" else True
                for name in ("primo_events", "blazing_events"):
                    if not matches_verdict(results[name], expected):
                        row["failures"].append(name + "-verdict")
                if (
                    results["primo_events"]["exit"]
                    == results["blazing_events"]["exit"]
                    == 0
                ):
                    a = normalize_events(
                        results["primo_events"]["stdout"], version, reference=False
                    )
                    b = normalize_events(
                        results["blazing_events"]["stdout"], version, reference=True
                    )
                    row["event_count"] = len(a)
                    if a != b:
                        row["failures"].append("event-content")
                        row["normalized_primo"] = a
                        row["normalized_blazing"] = b
            if case["kind"] != "lex":
                results["primo_syntax"] = execute(
                    [
                        str(tools["probe"]),
                        "commands",
                        "preload",
                        version,
                        "strict",
                        str(path),
                    ],
                    args.timeout,
                )
                results["blazing_syntax"] = execute(
                    [str(tools["blazing"]), "syntax", version, str(path)], args.timeout
                )
                if not matches_verdict(results["primo_syntax"], case["valid"]):
                    row["failures"].append("primo-syntax-verdict")
                if case["kind"] != "semantic" and not matches_verdict(
                    results["blazing_syntax"], case["valid"]
                ):
                    row["failures"].append("blazing-syntax-verdict")
                if case["well_formed"] is not None:
                    results["primo_typed"] = execute(
                        [
                            str(tools["probe"]),
                            "typed",
                            "preload",
                            version,
                            "strict",
                            str(path),
                        ],
                        args.timeout,
                    )
                    results["dolmen"] = execute(
                        [
                            str(tools["dolmen"]),
                            "--strict=false",
                            "--type=true",
                            str(path),
                        ],
                        args.timeout,
                    )
                    for name in ("primo_typed", "dolmen"):
                        rejects = (2, 3, 4) if name == "dolmen" else (2,)
                        if not matches_verdict(
                            results[name], case["well_formed"], rejects
                        ):
                            row["failures"].append(name + "-typing-verdict")
            for name, result in results.items():
                (directory / (name + ".json")).write_text(
                    json.dumps(result, indent=2) + "\n"
                )
            row["outcome"] = "disagreement" if row["failures"] else "pass"
            counts[row["outcome"]] += 1
            rows.append(row)
            print(version, case["id"], row["outcome"], row["failures"], flush=True)
    (args.out / "summary.json").write_text(
        json.dumps({"counts": dict(counts), "rows": rows}, indent=2) + "\n"
    )
    return int(counts["disagreement"] != 0)


if __name__ == "__main__":
    raise SystemExit(main())
