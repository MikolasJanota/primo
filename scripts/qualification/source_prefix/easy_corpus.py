#!/usr/bin/env python3
"""Screen QF_LRA solver verdicts, freeze a size-ordered cohort, and check its proofs."""

import argparse
import hashlib
import json
import os
import re
import resource
import shutil
import signal
import subprocess
import tempfile
import time
from pathlib import Path


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read(path):
    return json.loads(path.read_text())


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, sort_keys=True) + "\n")
    tmp.replace(path)


def run_stage(directory, name, command, seconds):
    start = time.monotonic()
    with (directory / (name + ".log")).open("wb") as stream:
        proc = subprocess.Popen(
            command,
            cwd=directory,
            stdout=stream,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            rc = proc.wait(timeout=seconds)
            status = "ok" if rc == 0 else "exit"
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            rc = proc.wait()
            status = "timeout"
    return {"status": status, "rc": rc, "seconds": round(time.monotonic() - start, 4)}


def answer(path):
    text = path.read_text(errors="replace")
    matches = re.findall(r"^(sat|unsat|unknown)\s*$", text, re.MULTILINE)
    return matches[0] if len(matches) == 1 and "(error" not in text else "invalid"


def screen(src, tmp, row, tools, expected):
    for name in ("z3", "primo"):
        flag = "-smt2" if name == "z3" else "--quiet"
        stage = run_stage(tmp, name, [tools[name], flag, src], 2)
        row[name] = stage
        if stage["status"] == "ok":
            stage["answer"] = answer(tmp / (name + ".log"))
        if stage.get("answer") != expected:
            return name + "_" + stage.get("answer", stage["status"])
    return "eligible"


def replay(src, tmp, row, tools):
    prefix, challenge, proof = (tmp / n for n in ("prefix", "challenge", "proof"))
    um = tools["um"]
    stages = [
        ("export", [tools["primo"], "--quiet", "--export-source-prefix", prefix, src]),
        ("challenge", [um / "smt/build-lra-challenge", tools["base"], src, challenge]),
        (
            "prove",
            [
                um / "smt/prove-lra",
                challenge,
                prefix,
                proof,
                "--source-prefix",
                "--cadical",
                tools["cadical"],
            ],
        ),
        ("kernel", [um / "check-solution", challenge, proof]),
    ]
    for name, cmd in stages:
        stage = run_stage(tmp, name, cmd, 30)
        row[name] = stage
        log = tmp / (name + ".log")
        if stage["status"] != "ok":
            if name == "prove" and stage["rc"] == 1:
                found = re.search(
                    rb"Unsupported source-prefix input\.(\d+)", log.read_bytes()
                )
                if found:
                    row["first_unproved_input"] = int(found[1])
                    return "unsupported_source_clause"
            return name + "_" + stage["status"]
        if name == "export" and answer(log) != "unsat":
            return "export_verdict_" + answer(log)
        if (
            name == "kernel"
            and b"challenge proven" not in log.read_bytes().splitlines()
        ):
            return "kernel_missing_verdict"
    row["proof_bytes"] = proof.stat().st_size
    row["proof_sha256"] = digest(proof)
    return "verified"


def measure_elimination(src, tmp, row, tools, expected):
    cmd = [tools["primo"], "--quiet", "--stats"]
    if expected == "unsat":
        cmd.extend(["--export-source-prefix", tmp / "prefix"])
    row["stats"] = run_stage(tmp, "stats", [*cmd, src], 30)
    log = tmp / "stats.log"
    if row["stats"]["status"] != "ok" or answer(log) != expected:
        return "stats_failed"
    fields = re.findall(
        r":preprocessing\.monotone-elimination\.(variables|atoms-folded)\s+(\d+)",
        log.read_text(),
    )
    row["counters"] = {k: int(v) for k, v in fields}
    return "measured" if len(row["counters"]) == 2 else "missing_counters"


def census(out, root, manifest, expected, limit):
    paths = [
        root / name
        for name in manifest.read_text().splitlines()
        if name.strip() and not name.startswith("#")
    ]
    statuses = {}
    seen = set()
    rows = []
    inspected = 0
    for path in sorted(paths, key=lambda p: (p.stat().st_size, p)):
        inspected += 1
        with path.open("rb") as stream:
            header = stream.read(65536)
            pattern = rb"^\s*\(set-info\s+:status\s+(unsat|sat|unknown)\s*\)"
            match = re.search(pattern, header, re.MULTILINE)
            if match is None:
                match = re.search(pattern, header + stream.read(), re.MULTILINE)
        status = match[1].decode() if match else "unspecified"
        statuses[status] = statuses.get(status, 0) + 1
        if status != expected:
            continue
        sha = digest(path)
        if sha not in seen:
            rows.append(
                {
                    "path": str(path.relative_to(root)),
                    "bytes": path.stat().st_size,
                    "sha256": sha,
                }
            )
            seen.add(sha)
            if limit is not None and len(rows) == limit:
                break
    out.mkdir(exist_ok=True, parents=True)
    save(out / "candidates.json", rows)
    save(
        out / "census.json",
        {
            "files": len(paths),
            "statuses": statuses,
            "expected": expected,
            "inspected": inspected,
            "unique_candidates": len(rows),
        },
    )


def select(args, candidates):
    counts = {}
    selected = []
    for i, candidate in enumerate(candidates):
        path = args.out / "screen" / f"{i:04d}.json"
        if not path.exists():
            break
        row = read(path)
        assert row["sha256"] == candidate["sha256"]
        result = row["result"]
        counts[result] = counts.get(result, 0) + 1
        if result == "eligible":
            selected.append(dict(candidate, screen_index=i))
        if len(selected) == args.count:
            break
    save(args.out / "cohort.json", selected)
    print(
        json.dumps(
            {
                "selected": len(selected),
                "screened": sum(counts.values()),
                "counts": counts,
            }
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "phase", choices=("census", "screen", "select", "proof", "stats")
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--end", type=int)
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=1)
    parser.add_argument("--status", choices=("sat", "unsat"), default="unsat")
    parser.add_argument("--count", type=int, default=500)
    args = parser.parse_args()
    args.out = args.out.resolve()
    if args.phase == "census":
        work = Path(os.environ["PRIMO_WORKDIR"])
        census(
            args.out,
            Path(os.environ["PRIMO_CORPUS"]),
            work / "benchmarks/qf-lra-full-division.txt",
            args.status,
            args.end,
        )
        return
    cases = read(
        args.out
        / ("cohort.json" if args.phase in ("proof", "stats") else "candidates.json")
    )
    if args.phase == "select":
        select(args, cases)
        return
    work = Path(os.environ["PRIMO_WORKDIR"])
    root = Path(os.environ["PRIMO_CORPUS"])
    tools = {
        "primo": work / "build-slurm-rel/primo",
        "z3": os.environ["PRIMO_SPLIT_REFERENCE"],
    }
    if args.phase == "proof":
        tools.update(
            um=Path(os.environ["PRIMO_PREFIX_UM"]),
            base=os.environ["PRIMO_PREFIX_AXIOMS"],
            cadical=os.environ["PRIMO_SAT_SOLVER"],
        )
    dest = args.out / args.phase
    dest.mkdir(exist_ok=True)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    for i in range(
        args.first + args.shard, min(len(cases), args.end or len(cases)), args.shards
    ):
        record = dest / f"{i:04d}.json"
        if record.exists():
            continue
        row = dict(cases[i], index=i, job=os.environ.get("SLURM_JOB_ID"))
        src = root / row["path"]
        if digest(src) != row["sha256"]:
            raise ValueError(f"input changed: {src}")
        with tempfile.TemporaryDirectory() as scratch:
            tmp = Path(scratch)
            if args.phase == "proof":
                row["result"] = replay(src, tmp, row, tools)
            elif args.phase == "stats":
                row["result"] = measure_elimination(src, tmp, row, tools, args.status)
            else:
                row["result"] = screen(src, tmp, row, tools, args.status)
            if args.phase == "proof" and (row["result"] != "verified" or i == 0):
                saved = dest / f"case-{i:04d}"
                saved.mkdir(exist_ok=True)
                for f in tmp.iterdir():
                    if f.is_file() and (
                        f.suffix == ".log"
                        or f.name in ("prefix", "challenge")
                        or f.name == "proof"
                        and ("kernel" in row or i == 0)
                    ):
                        shutil.copyfile(f, saved / f.name)
            elif (args.phase == "stats" and row["result"] != "measured") or (
                args.phase == "screen"
                and row["result"]
                not in (
                    "eligible",
                    "z3_timeout",
                    "primo_timeout",
                )
            ):
                saved = dest / f"case-{i:04d}"
                saved.mkdir(exist_ok=True)
                for f in tmp.glob("*.log"):
                    shutil.copyfile(f, saved / f.name)
        save(record, row)


if __name__ == "__main__":
    main()
