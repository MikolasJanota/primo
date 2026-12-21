#!/usr/bin/env python3
"""Audit v45 proof coverage and validate SAT models separately from ordinary solving."""

import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from validate_qfuf_models_with_dolmen import command_spans


def source_copy(text, row):
    """Drop metadata and terminal exit only. Preserve every logical command verbatim."""
    spans = command_spans(text)
    keep = []
    sorts = set()
    signature = []
    for index, (start, end, head) in enumerate(spans):
        if head[0] == "set-info" or (head == ("exit",) and index == len(spans) - 1):
            continue
        if head[0] == "declare-sort":
            sorts.add(head[1])
        if head[0] in ("declare-fun", "declare-const"):
            signature.append(text[start:end])
        keep.append(text[start:end])
    source = "\n".join(keep) + "\n"
    row["sorts"] = len(sorts)
    names = set(re.findall(r"\|[^|]*\||[^\s()]+", " ".join(signature)))
    row["used"] = len(names & sorts)
    row["features"] = sorted(
        set(
            re.findall(
                r"\(\s*(let|define-fun|distinct|ite|forall|exists)(?=[\s()])", source
            )
        )
    )
    return source


def stage(row, name, cmd, expected=None, timeout=120):
    started = time.monotonic()
    row["stage"] = name
    with tempfile.TemporaryFile() as log:
        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=log, start_new_session=True
        )
        try:
            out, _ = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            row["reason"] = "timeout"
            return False
        finally:
            row[name + "_s"] = round(time.monotonic() - started, 4)
        if not proc.returncode and (expected is None or out.strip() == expected):
            return True
        log.seek(max(0, log.tell() - 1800))
        row["code"] = proc.returncode
        row["reason"] = (
            (out[:180] + b" " + log.read()).decode(errors="replace").strip()[-600:]
        )
        return False


def certify(row, path, solver, um, ax, work, *, preprocessing="off", direct=False):
    options, refinement = [], []
    if preprocessing != "off":
        row["preprocessing"] = preprocessing
        options = ["--no-uf-symmetry-breaking"]
        if direct:
            options.append("--export-preprocessing-lemmas")
            row["direct"] = True
        else:
            refinement = ["--refine-with", solver]
    elif direct:
        raise ValueError("direct replay requires preprocessing")
    prepared, proof, source, ch, sol = (
        work / n for n in ("prepared", "full.alethe", "src.smt2", "ch", "proof.ump")
    )
    source.write_text(source_copy(path.read_text(), row))
    row["input_bytes"] = path.stat().st_size
    if not stage(
        row,
        "export",
        [
            solver,
            "--quiet",
            "--preprocessing-mode=" + preprocessing,
            *options,
            "--export-cnf-reduction=core",
            "--export-alethe-fragment",
            prepared,
            path,
        ],
        b"unsat",
    ):
        return
    fragment = work / "prepared.alethe"
    row["fragment_bytes"] = fragment.stat().st_size
    if direct:
        row["scopes"] = fragment.read_bytes().count(b"(anchor :step lemma.")
    car = os.environ["CARCARA"]
    if not stage(
        row,
        "complete",
        [
            sys.executable,
            "complete_uf_alethe.py",
            source,
            fragment,
            proof,
            "--source",
            *refinement,
            "--uf-reader",
            um / "smt/build-challenge",
            "--cadical",
            os.environ["CADICAL"],
            "--carcara",
            car,
        ],
        timeout=300,
    ):
        return
    row["proof_bytes"] = proof.stat().st_size
    options = ["--expand-let-bindings"] if "let" in row["features"] else []
    if not stage(row, "carcara", [car, "check", *options, proof, path], b"valid"):
        return
    if not stage(
        row, "challenge", [um / "smt/build-challenge", ax, source, ch, "--source"]
    ):
        return
    if not stage(
        row,
        "replay",
        [
            um / "smt/translate-alethe-uf",
            source,
            proof,
            sol,
            "--source",
            "--complete",
            "--replay",
            ch,
            "--cadical",
            "/nonexistent",
        ],
        b"challenge proven",
    ):
        return
    if stage(row, "kernel", [um / "check-solution", ch, sol], b"challenge proven"):
        row["stage"] = "verified"
        row["solution_bytes"] = sol.stat().st_size
        row["alethe_sha256"] = hashlib.sha256(proof.read_bytes()).hexdigest()


def main():
    from uf_source_solve import profile

    mode, root, solver, parent = sys.argv[1:]
    preprocessing, options = profile()
    shard = os.environ["SLURM_ARRAY_TASK_ID"]
    base = Path(mode) / os.environ["SLURM_ARRAY_JOB_ID"]
    base.mkdir(parents=True, exist_ok=True)
    rows = [
        json.loads(line)
        for line in (Path("solve") / parent / (shard + ".jsonl"))
        .read_text()
        .splitlines()
    ]
    inputs = Path("inputs.txt").read_text().splitlines()
    assert [r["path"] for r in rows] == inputs[
        int(shard) :: int(os.environ["SLURM_ARRAY_TASK_COUNT"])
    ]
    selected = []
    for r in rows:
        if r.get("preprocessing", "off") != preprocessing:
            raise ValueError("solver and audit profiles differ")
        path = Path(root) / r["path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == r["sha256"]
        if r["status"] == ("sat" if mode == "models" else "unsat"):
            selected.append(path)
    if mode == "models":
        manifest = base / (shard + ".txt")
        manifest.write_text("".join(str(p) + "\n" for p in selected))
        if selected:
            sys.exit(
                subprocess.call(
                    [
                        sys.executable,
                        "validate_model.py",
                        "--manifest",
                        manifest,
                        "--solver",
                        solver,
                        *("--solver-arg=" + arg for arg in options),
                        "--solver-arg=--check-model",
                        "--expect-sat",
                        "--dolmen",
                        os.environ["DOLMEN"],
                        "--dolmen-arg=--strict=false",
                        "--require-dolmen-pass",
                        "--timeout",
                        "120",
                        "--dolmen-timeout",
                        "120",
                        "--out",
                        base / shard,
                    ]
                )
            )
        return
    um = Path(os.environ.get("UF_UM", "../uf45/final")).resolve()
    with (
        tempfile.TemporaryDirectory() as tmp,
        (base / (shard + ".jsonl")).open("x", buffering=1) as stream,
    ):
        ax = Path(tmp) / "ax"
        subprocess.run([um / "build-axioms", "--fragment", "equality", ax], check=True)
        for path in selected:
            row = {"path": str(path.relative_to(root)), "stage": "source"}
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                try:
                    certify(
                        row,
                        path,
                        solver,
                        um,
                        ax,
                        Path(work),
                        preprocessing=preprocessing,
                    )
                except (OSError, ValueError, MemoryError) as exc:
                    row["reason"] = repr(exc)
            print(json.dumps(row), file=stream)


if __name__ == "__main__":
    main()
