#!/usr/bin/env python3
"""Freeze and qualify every available non-incremental input; native work needs SLURM."""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import socket
import subprocess
import tarfile
import threading
from collections import Counter
from pathlib import Path

import benchmark_parser as measurement
from freeze_parser_manifest import relative_name
from validate_qfuf_models_with_dolmen import COMMAND_TOKEN, LEGACY_COMMAND_TOKEN


def write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n")
    temporary.replace(path)


def record_stop(path, value):
    try:
        with path.open("x") as stream:
            json.dump(value, stream, indent=2)
            stream.write("\n")
    except FileExistsError:
        pass


def classify(result, expected):
    status, answers = measurement.answer_status(result)
    # A partial answer followed by unsuccessful termination is always an error.
    if result["exit"] != 0 and any(a in ("sat", "unsat") for a in answers):
        status = "error"
    if status in ("ok", "unknown") and len(answers) != 1:
        status = "multiple-query-output"
    if status == "ok" and expected in ("sat", "unsat") and answers != [expected]:
        status = "wrong-answer"
    if status == "error" and '(error "std::bad_alloc")' in result["stdout"]:
        status = "resource-limit"
    return status, answers


def leading_metadata(text):
    """Read leading metadata/declarations; never tokenize a formula body."""
    tokens = COMMAND_TOKEN
    position = depth = completed = 0
    head = []
    expected = "unknown"
    simple = {
        "set-info",
        "set-logic",
        "set-option",
        "declare-fun",
        "declare-const",
        "declare-sort",
    }
    while position < len(text):
        match = tokens.match(text, position)
        if match is None:
            raise ValueError(f"unterminated metadata token at {position}")
        position = match.end()
        token = match.group()
        if token.isspace() or token.startswith(";"):
            continue
        if token == "(":
            if depth == 0:
                head = []
            depth += 1
        elif token == ")":
            depth -= 1
            if depth < 0:
                raise ValueError("unbalanced metadata")
            if depth == 0:
                if (
                    len(head) == 3
                    and head[:2] == ["set-info", ":status"]
                    and head[2] in ("sat", "unsat", "unknown")
                ):
                    expected = head[2]
                if completed == 0 and head == ["set-info", ":smt-lib-version", "2.0"]:
                    tokens = LEGACY_COMMAND_TOKEN
                completed += 1
        elif depth == 0:
            raise ValueError("expected metadata command")
        elif depth == 1 and len(head) < 3:
            head.append(token)
            if len(head) == 1 and token not in simple:
                return expected
    if depth:
        raise ValueError("unterminated metadata command")
    return expected


def freeze(args):
    args.out.mkdir(parents=True, exist_ok=False)
    frozen = json.loads(args.catalog.read_text())
    archives = [a for a in frozen["archives"] if a["kind"] == "non-incremental"]
    assert len(archives) == 6
    entries = []
    names = set()
    for archive in archives:
        source = args.archives / archive["file"]
        assert source.stat().st_size == archive["bytes"]
        assert measurement.sha256(source) == archive["sha256"]
        with (args.out / (archive["logic"] + ".zstd.stderr")).open("w") as errors:
            decoder = subprocess.Popen(
                ["zstd", "-dc", str(source)], stdout=subprocess.PIPE, stderr=errors
            )
            try:
                with tarfile.open(fileobj=decoder.stdout, mode="r|") as stream:
                    for member in stream:
                        if not member.isfile() or not member.name.endswith(".smt2"):
                            continue
                        name = (
                            "non-incremental/"
                            + archive["logic"]
                            + "/"
                            + relative_name(member.name, archive["logic"])
                        )
                        assert name not in names and not any(
                            c in name for c in "\0\r\n\t"
                        )
                        names.add(name)
                        path = args.out / "inputs" / name
                        path.parent.mkdir(parents=True, exist_ok=True)
                        digest = hashlib.sha256()
                        with (
                            stream.extractfile(member) as data,
                            path.open("wb") as target,
                        ):
                            while chunk := data.read(1024 * 1024):
                                digest.update(chunk)
                                target.write(chunk)
                        assert path.stat().st_size == member.size
                        status = "unknown"
                        metadata_error = None
                        queries = None
                        try:
                            status = leading_metadata(path.read_bytes().decode("utf-8"))
                        except (ValueError, UnicodeError) as error:
                            metadata_error = str(error)
                        entries.append(
                            {
                                "file": name,
                                "logic": archive["logic"],
                                "bytes": member.size,
                                "sha256": digest.hexdigest(),
                                "expected": status,
                                "queries": queries,
                                "metadata_scope": "leading commands only; query structure deferred",
                                "metadata_error": metadata_error,
                            }
                        )
                while decoder.stdout.read(1024 * 1024):
                    pass
                decoder.stdout.close()
                assert decoder.wait(timeout=30) == 0
            finally:
                if decoder.poll() is None:
                    decoder.kill()
                decoder.wait()
                decoder.stdout.close()
        write_json(
            args.out / "progress.json",
            {"files": len(entries), "last_logic": archive["logic"]},
        )
        print(archive["logic"], len(entries), flush=True)
    assert len(entries) == args.expected_inputs
    entries.sort(key=lambda e: hashlib.sha256(e["file"].encode()).hexdigest())
    write_json(
        args.out / "manifest.json",
        {
            "entries": entries,
            "archives": archives,
            "catalog_sha256": measurement.sha256(args.catalog),
            "script_sha256": measurement.sha256(Path(__file__)),
            "slurm_job": os.environ["SLURM_JOB_ID"],
            "host": socket.gethostname(),
            "scope": "All regular SMT2 members in the six frozen non-incremental archives; no size exclusion.",
        },
    )


def run(args):
    args.out.mkdir(parents=True, exist_ok=False)
    manifest = json.loads(args.manifest.read_text())
    entries = manifest["entries"][args.shard :: args.shards]
    profiles = json.loads(args.profiles.read_text())
    assert len({p["id"] for p in profiles}) == len(profiles)
    for profile in profiles:
        profile["binary"] = measurement.identity(profile["solver"])
        assert profile["binary"]["sha256"] == profile["sha256"]
    cpus = sorted(os.sched_getaffinity(0))[: args.workers]
    assert len(cpus) == args.workers
    stop = args.campaign / "STOP.json"
    write_json(
        args.out / "metadata.json",
        {
            "profiles": profiles,
            "manifest_sha256": measurement.sha256(args.manifest),
            "script_sha256": measurement.sha256(Path(__file__)),
            "driver_sha256": measurement.sha256(Path(measurement.__file__)),
            "slurm_job": os.environ["SLURM_JOB_ID"],
            "host": socket.gethostname(),
            "shard": args.shard,
            "shards": args.shards,
            "workers": args.workers,
            "cpus": cpus,
            "timeout_seconds": args.timeout,
            "memory_bytes": args.memory_bytes,
            "method": "Single-pass census; no warm-up or repetitions. Profile order rotates per input; each input's profiles share one pinned worker CPU. Repeat timing changes separately.",
        },
    )
    lock = threading.Lock()
    counts = Counter()
    with (args.out / "rows.jsonl").open("w") as output:

        def process_worker(index):
            for sequence in range(index, len(entries), args.workers):
                if stop.exists():
                    return
                entry = entries[sequence]
                source = args.root / entry["file"]
                assert measurement.sha256(source) == entry["sha256"]
                offset = int(
                    hashlib.sha256(entry["file"].encode()).hexdigest()[:8], 16
                ) % len(profiles)
                ordered = profiles[offset:] + profiles[:offset]
                observed_answers = set()
                for profile in ordered:
                    if stop.exists():
                        return
                    command = [
                        profile["binary"]["path"],
                        *profile.get("args", []),
                        str(source),
                    ]
                    result = measurement.execute(
                        command, args.timeout, args.memory_bytes, cpus[index]
                    )
                    status, answers = classify(result, entry["expected"])
                    row = {
                        "file": entry["file"],
                        "input_sha256": entry["sha256"],
                        "logic": entry["logic"],
                        "expected": entry["expected"],
                        "profile": profile["id"],
                        "command": command,
                        "cpu": cpus[index],
                        "status": status,
                        "answers": answers,
                        **result,
                    }
                    if status == "ok":
                        observed_answers.add(tuple(answers))
                    fatal = profile["id"] == "candidate" and status in {
                        "crash",
                        "error",
                        "wrong-answer",
                        "no-answer",
                        "multiple-query-output",
                    }
                    fatal |= len(observed_answers) > 1
                    with lock:
                        output.write(json.dumps(row) + "\n")
                        output.flush()
                        counts[profile["id"] + "/" + status] += 1
                        if fatal:
                            record_stop(
                                stop,
                                {
                                    "trigger": row,
                                    "observed_answers": list(observed_answers),
                                    "slurm_job": os.environ["SLURM_JOB_ID"],
                                },
                            )
                            return
                with lock:
                    progress = dict(counts)
                print(sequence, entry["file"], progress, flush=True)

        def worker(index):
            try:
                return process_worker(index)
            except Exception as error:
                record_stop(
                    stop,
                    {
                        "infrastructure_error": repr(error),
                        "slurm_job": os.environ["SLURM_JOB_ID"],
                    },
                )
                raise

        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(worker, range(args.workers)))
    write_json(
        args.out / "summary.json",
        {"counts": dict(counts), "inputs": len(entries), "stopped": stop.exists()},
    )
    return 2 if stop.exists() else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="phase", required=True)
    stage = sub.add_parser("freeze")
    stage.add_argument("--catalog", type=Path, required=True)
    stage.add_argument("--archives", type=Path, required=True)
    stage.add_argument("--out", type=Path, required=True)
    stage.add_argument("--expected-inputs", type=int, default=32095)
    bench = sub.add_parser("run")
    for name in ("manifest", "profiles", "root", "out", "campaign"):
        bench.add_argument("--" + name, type=Path, required=True)
    bench.add_argument("--shard", type=int, required=True)
    bench.add_argument("--shards", type=int, required=True)
    bench.add_argument("--workers", type=int, default=4)
    bench.add_argument("--timeout", type=float, default=30)
    bench.add_argument("--memory-bytes", type=int, default=8 * 1024**3)
    args = parser.parse_args()
    if "SLURM_JOB_ID" not in os.environ:
        parser.error("corpus staging and native batches require SLURM")
    if args.phase == "freeze":
        freeze(args)
        return 0
    if not 0 <= args.shard < args.shards or args.workers < 1 or args.timeout <= 0:
        parser.error("invalid shard/worker/time limit")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
