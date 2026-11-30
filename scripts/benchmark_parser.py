#!/usr/bin/env python3
"""Reproducible parser phase and production measurements; runs require SLURM.

Each input/profile has one warm-up and five timed trials by default. Counters
are a separate single diagnostic run. Analysis is read-only and may run locally.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import resource
import signal
import socket
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path


def sha256(path: Path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def identity(path):
    path = Path(path).resolve()
    p = subprocess.run(
        [str(path), "--version"], capture_output=True, text=True, timeout=20, check=True
    )
    return {"path": str(path), "sha256": sha256(path), "version": p.stdout + p.stderr}


def execute(command, timeout, memory_bytes, cpu):
    # Apply limits in an exec wrapper, avoiding unsafe preexec_fn callbacks.
    # Pipes timestamp exec and wait4 boundaries, excluding Python startup and
    # supervisor teardown; launcher duration remains separately visible.
    read_fd, write_fd = os.pipe()
    usage_read, usage_write = os.pipe()
    wrapper = [
        sys.executable,
        str(Path(__file__).resolve()),
        "_exec",
        "--memory-bytes",
        str(memory_bytes),
        "--cpu",
        str(cpu),
        "--start-fd",
        str(write_fd),
        "--usage-fd",
        str(usage_write),
        "--",
        *command,
    ]
    begin = time.monotonic_ns()
    try:
        with subprocess.Popen(
            wrapper,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
            pass_fds=(write_fd, usage_write),
        ) as process:
            os.close(write_fd)
            write_fd = None
            os.close(usage_write)
            usage_write = None
            try:
                output, error = process.communicate(timeout=timeout)
                timed_out = False
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                output, error = process.communicate()
                timed_out = True
            end = time.monotonic_ns()
            timestamp = os.read(read_fd, 128).strip()
            started = int(timestamp) if timestamp else begin
            usage = os.read(usage_read, 4096).strip()
            usage = json.loads(usage) if usage else None
            # A killed supervisor cannot report child completion. Timeout rows
            # retain the observed launcher deadline and never enter speed ratios.
            finished = usage["finished_ns"] if usage else end
            return {
                "exit": process.returncode,
                "timeout": timed_out,
                "stdout": output.decode(errors="replace"),
                "stderr": error.decode(errors="replace"),
                "wall_seconds": (finished - started) / 1e9,
                "launcher_wall_seconds": (end - begin) / 1e9,
                "rss_kib": usage["rss_kib"] if usage else None,
            }
    finally:
        os.close(read_fd)
        if write_fd is not None:
            os.close(write_fd)
        os.close(usage_read)
        if usage_write is not None:
            os.close(usage_write)


def response_items(text, legacy=False, *, prefix=False):
    """Frame output without interpreting words inside models or diagnostics.

    This original scanner is only a measurement-output reader. It does not
    validate SMT-LIB syntax or replace the independent model checker. Prefix
    mode retains only delimiter-complete responses before a malformed/truncated
    tail, for post-measurement auditing; it never changes timing admission.
    """
    depth = 0
    quote = None
    comment = False
    start = None
    index = 0
    items = []
    while index < len(text):
        ch = text[index]
        if comment:
            comment = ch not in "\r\n"
        elif quote:
            if quote == '"' and legacy and ch == "\\":
                index += 1
            elif ch == quote:
                if quote == '"' and not legacy and text[index + 1 : index + 2] == '"':
                    index += 1
                else:
                    quote = None
        elif ch == ";":
            if depth == 0 and start is not None:
                items.append(text[start:index])
                start = None
            comment = True
        elif ch in {'"', "|"}:
            if start is None:
                start = index
            quote = ch
        elif ch == "(":
            if depth == 0:
                if start is not None:
                    items.append(text[start:index])
                start = index
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                if prefix:
                    return items
                raise ValueError("unbalanced solver output")
            if depth == 0:
                items.append(text[start : index + 1])
                start = None
        elif depth == 0 and ch.isspace():
            if start is not None:
                items.append(text[start:index])
                start = None
        elif start is None:
            start = index
        index += 1
    if depth or quote:
        if prefix:
            return items
        raise ValueError("incomplete solver output")
    if start is not None and not prefix:
        items.append(text[start:])
    return items


def answer_status(result):
    # Termination takes precedence over all answers, including after SAT output.
    if result["timeout"]:
        return "timeout", []
    if result["exit"] < 0:
        return "crash", []
    try:
        items = response_items(result["stdout"])
    except ValueError:
        try:
            items = response_items(result["stdout"], legacy=True)
        except ValueError:
            return "error", []
    answers = [item for item in items if item in {"sat", "unsat", "unknown"}]
    errors = any(re.match(r"\(\s*error(?:\s|\))", item) for item in items)
    if result["exit"] != 0 or errors:
        return (
            "unsupported"
            if "unsupported" in result["stdout"] + result["stderr"]
            else "error"
        ), answers
    if "unsupported" in items:
        return "unsupported", answers
    if any(
        item not in {"sat", "unsat", "unknown", "success"} and not item.startswith("(")
        for item in items
    ):
        return "error", answers
    if not answers:
        return "no-answer", answers
    return ("unknown" if "unknown" in answers else "ok"), answers


def groups(entry):
    result = [
        "all",
        "logic:" + entry["logic"],
        "use:" + entry["kind"],
        "size:" + entry["size"],
        "structure:" + entry["structure"],
    ]
    result += ["source:" + name for name in entry["sources"]]
    if "sample_cell" in entry:
        result.append("sample")
        if entry["kind"] == "non-incremental" and entry["size"] in ("medium", "large"):
            result.append("target")
    return result


def run(args):
    if not os.environ.get("SLURM_JOB_ID"):
        raise ValueError("measurement batches require a SLURM allocation")
    if args.repeats != 5 and args.phase != "counters":
        raise ValueError("this protocol requires five trials after one warm-up")
    manifest = json.loads(args.manifest.read_text())
    profiles = json.loads(args.profiles.read_text())
    if not profiles or len({p["id"] for p in profiles}) != len(profiles):
        raise ValueError("profiles need distinct IDs")
    if len(set(args.modes.split(","))) != len(args.modes.split(",")) or not set(
        args.modes.split(",")
    ) <= {"lexer", "commands", "typed"}:
        raise ValueError("invalid or duplicate probe modes")
    if len(set(args.transports.split(","))) != len(
        args.transports.split(",")
    ) or not set(args.transports.split(",")) <= {"preload", "stream"}:
        raise ValueError("invalid or duplicate transports")
    args.out.mkdir(parents=True, exist_ok=False)
    cpu = min(os.sched_getaffinity(0))
    metadata = {
        "slurm_job": os.environ["SLURM_JOB_ID"],
        "host": socket.gethostname(),
        "cpu_affinity": sorted(os.sched_getaffinity(0)),
        "child_cpu": cpu,
        "phase": args.phase,
        "repeats": 1 if args.phase == "counters" else args.repeats,
        "warmups": 0 if args.phase == "counters" else 1,
        "failure_policy": "skip remaining trials for the same input/profile/mode/transport after first non-ok result; retain explicit skipped rows",
        "timeout_seconds": args.timeout,
        "memory_bytes": args.memory_bytes,
        "manifest_sha256": sha256(args.manifest),
        "profiles_config_sha256": sha256(args.profiles),
        "driver_sha256": sha256(Path(__file__)),
        "shards": args.shards,
        "shard": args.shard,
        "profiles": [],
        "modes": args.modes.split(","),
        "transports": args.transports.split(","),
        "entries": [
            {"file": e["file"], "sha256": e["sha256"], "groups": groups(e)}
            for e in manifest["entries"]
        ],
    }
    for profile in profiles:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", profile["id"]):
            raise ValueError("unsafe profile ID")
        field = (
            "solver"
            if args.phase == "solve"
            else "counter_probe"
            if args.phase == "counters"
            else "probe"
        )
        if field not in profile:
            raise ValueError("missing binary field: " + field)
        actual = identity(profile[field])
        if args.phase != "solve":
            enabled = re.search(r"metrics:\s*([01])", actual["version"])
            if enabled is None or int(enabled[1]) != int(args.phase == "counters"):
                raise ValueError(
                    "probe instrumentation does not match measurement phase"
                )
        cache = Path(actual["path"]).parent / "CMakeCache.txt"
        if cache.exists():
            actual["cmake_cache_sha256"] = sha256(cache)
            actual["build_settings"] = {
                key: match[1]
                if (
                    match := re.search(
                        r"(?m)^" + re.escape(key) + r":[^=]+=(.*)$", cache.read_text()
                    )
                )
                else None
                for key in (
                    "CMAKE_BUILD_TYPE",
                    "CMAKE_CXX_FLAGS_RELEASE",
                    "PRIMO_PARSER_METRICS",
                )
            }
            if actual["build_settings"]["CMAKE_BUILD_TYPE"] != "Release":
                raise ValueError("timings require a Release build")
        expected = profile.get(field + "_sha256")
        if expected and expected != actual["sha256"]:
            raise ValueError("binary identity changed")
        metadata["profiles"].append({**profile, "binary": actual})
        profile["_binary"] = actual["path"]
    (args.out / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    count = Counter()
    with (args.out / "rows.jsonl").open("w") as output:
        for index, entry in enumerate(manifest["entries"]):
            if index % args.shards != args.shard:
                continue
            path = (args.root / entry["file"]).resolve()
            if sha256(path) != entry["sha256"]:
                raise ValueError("input identity changed: " + entry["file"])
            modes = ["solve"] if args.phase == "solve" else args.modes.split(",")
            transports = (
                ["stream"] if args.phase == "solve" else args.transports.split(",")
            )
            for mode in modes:
                for transport in transports:
                    seed = int(
                        hashlib.sha256(
                            (entry["file"] + mode + transport).encode()
                        ).hexdigest()[:8],
                        16,
                    )
                    trials = (
                        [0] if args.phase == "counters" else range(-1, args.repeats)
                    )
                    failures = {}
                    for trial in trials:
                        offset = (seed + trial) % len(profiles)
                        order = profiles[offset:] + profiles[:offset]
                        for profile in order:
                            command = [profile["_binary"]]
                            if args.phase == "solve":
                                command += profile.get("solver_args", ["--quiet"]) + [
                                    str(path)
                                ]
                            else:
                                command += [
                                    mode,
                                    transport,
                                    profile.get("version", "auto"),
                                    profile.get("policy", "compat"),
                                    str(path),
                                ]
                            skipped = failures.get(profile["id"])
                            result = (
                                execute(command, args.timeout, args.memory_bytes, cpu)
                                if skipped is None
                                else {
                                    "stdout": "",
                                    "stderr": "Not run after failure: " + skipped,
                                    "exit": None,
                                    "timeout": False,
                                    "wall_seconds": None,
                                    "launcher_wall_seconds": None,
                                    "rss_kib": None,
                                }
                            )
                            row = {
                                "file": entry["file"],
                                "input_sha256": entry["sha256"],
                                "groups": groups(entry),
                                "profile": profile["id"],
                                "mode": mode,
                                "transport": transport,
                                "trial": trial,
                                "warmup": trial == -1,
                                "command": command,
                                "wall_seconds": result["wall_seconds"],
                                "launcher_wall_seconds": result[
                                    "launcher_wall_seconds"
                                ],
                                "exit": result["exit"],
                                "timeout": result["timeout"],
                                "rss_kib": result["rss_kib"],
                            }
                            if skipped is not None:
                                row["status"] = "not-run-after-failure"
                                row["seconds"] = None
                                row["failure_artifact"] = skipped
                            elif args.phase == "solve":
                                row["status"], row["answers"] = answer_status(result)
                                row["seconds"] = result["wall_seconds"]
                            else:
                                if result["timeout"]:
                                    row["status"] = "timeout"
                                elif result["exit"] < 0:
                                    row["status"] = "crash"
                                else:
                                    try:
                                        probe = json.loads(result["stdout"])
                                    except ValueError:
                                        probe = {}
                                    row["probe"] = probe
                                    row["seconds"] = probe.get("seconds")
                                    expected_metrics = int(args.phase == "counters")
                                    if (
                                        result["exit"] == 0
                                        and probe.get("status") == "ok"
                                        and probe.get("metrics_enabled")
                                        == expected_metrics
                                    ):
                                        row["status"] = "ok"
                                    else:
                                        row["status"] = (
                                            "unsupported"
                                            if "unsupported" in result["stderr"]
                                            else "error"
                                        )
                            artifact = f"{index:04d}-{mode}-{transport}-{trial}-{profile['id']}"
                            (args.out / (artifact + ".stdout")).write_text(
                                result["stdout"]
                            )
                            (args.out / (artifact + ".stderr")).write_text(
                                result["stderr"]
                            )
                            row["artifact"] = artifact
                            if row["status"] != "ok" and profile["id"] not in failures:
                                failures[profile["id"]] = artifact
                            output.write(json.dumps(row) + "\n")
                            output.flush()
                            os.fsync(output.fileno())
                            count[row["status"]] += 1
            print(index, entry["file"], dict(count), flush=True)
    (args.out / "summary.json").write_text(json.dumps(dict(count), indent=2) + "\n")


def aggregate(rows):
    grouped = defaultdict(list)
    warmups = defaultdict(list)
    for row in rows:
        key = (row["file"], row["mode"], row["transport"], row["profile"])
        if not row["warmup"]:
            grouped[key].append(row)
        else:
            warmups[key].append(row)
    summaries = {}
    for key, items in grouped.items():
        successful = all(
            r["status"] == "ok"
            and r.get("seconds") is not None
            and math.isfinite(r["seconds"])
            and r["seconds"] > 0
            for r in items + warmups[key]
        )
        stable = True
        checks = [
            (
                r["probe"].get("units"),
                r["probe"].get("checksum"),
                r["probe"].get("skipped_queries"),
            )
            for r in items + warmups[key]
            if "probe" in r
        ]
        if checks:
            stable = len(set(checks)) == 1
        answers = [tuple(r.get("answers", [])) for r in items + warmups[key]]
        if key[1] == "solve":
            stable = len(set(answers)) == 1
        complete = (
            {r["trial"] for r in items} == set(range(5))
            and len(items) == 5
            and len(warmups[key]) == 1
        )
        values = [r["seconds"] for r in items if r.get("seconds") is not None]
        summaries[key] = {
            "status": "ok"
            if successful and stable and complete
            else "incomplete-or-failed",
            "groups": items[0]["groups"],
            "count": len(items),
            "median": statistics.median(values) if values else None,
            "min": min(values) if values else None,
            "max": max(values) if values else None,
            "mad": statistics.median(abs(x - statistics.median(values)) for x in values)
            if values
            else None,
            "rss_kib_max": max(
                (
                    r.get("probe", {}).get("rss_kib") or r.get("rss_kib") or 0
                    for r in items
                ),
                default=0,
            ),
            "work_check": checks[0] if checks else answers[0],
            "statuses": dict(Counter(r["status"] for r in items)),
        }
    return summaries


def validate_runs(metadata, rows):
    """Reject incomplete/mixed runs before forming a benchmark comparison."""
    first = metadata[0]
    if first["phase"] == "counters":
        raise ValueError("counter runs are diagnostics, not five-trial comparisons")
    shared = (
        "phase",
        "repeats",
        "warmups",
        "timeout_seconds",
        "memory_bytes",
        "manifest_sha256",
        "profiles_config_sha256",
        "driver_sha256",
        "shards",
        "modes",
        "transports",
        "entries",
        "profiles",
    )
    if any(any(m[key] != first[key] for key in shared) for m in metadata):
        raise ValueError("mixed measurement configuration or identities")
    if len(metadata) != first["shards"] or {m["shard"] for m in metadata} != set(
        range(first["shards"])
    ):
        raise ValueError("missing or duplicate shards")
    entries = {e["file"]: e for e in first["entries"]}
    if len(entries) != len(first["entries"]):
        raise ValueError("duplicate manifest input")
    modes = ["solve"] if first["phase"] == "solve" else first["modes"]
    transports = ["stream"] if first["phase"] == "solve" else first["transports"]
    expected = {
        (file, mode, transport, p["id"], trial)
        for file in entries
        for mode in modes
        for transport in transports
        for p in first["profiles"]
        for trial in range(-1, 5)
    }
    observed = set()
    for row in rows:
        key = tuple(row[k] for k in ("file", "mode", "transport", "profile", "trial"))
        entry = entries.get(row["file"])
        if key not in expected or key in observed:
            raise ValueError("unexpected or duplicate measurement row")
        if (
            row["input_sha256"] != entry["sha256"]
            or row["groups"] != entry["groups"]
            or row["warmup"] != (row["trial"] == -1)
        ):
            raise ValueError("row input identity or work grouping changed")
        observed.add(key)
    if observed != expected:
        raise ValueError(f"missing {len(expected - observed)} measurement rows")


def analyze(args):
    metadata = []
    rows = []
    for directory in args.inputs:
        metadata.append(json.loads((directory / "metadata.json").read_text()))
        rows.extend(
            json.loads(line)
            for line in (directory / "rows.jsonl").read_text().splitlines()
        )
    validate_runs(metadata, rows)
    manifests = {m["manifest_sha256"] for m in metadata}
    if len(manifests) != 1:
        raise ValueError("mixed input manifests")
    profiles = {}
    for m in metadata:
        for p in m["profiles"]:
            if (
                p["id"] in profiles
                and profiles[p["id"]]["binary"]["sha256"] != p["binary"]["sha256"]
            ):
                raise ValueError("mixed binary identity for one profile")
            profiles[p["id"]] = p
    if args.baseline not in profiles:
        raise ValueError("missing baseline profile")
    summary = aggregate(rows)
    paired = defaultdict(list)
    excluded = Counter()
    work_differences = []
    for (file, mode, transport, profile), value in summary.items():
        if profile == args.baseline:
            continue
        base = summary.get((file, mode, transport, args.baseline))
        key = (profile, mode, transport)
        if base is None or base["status"] != "ok" or value["status"] != "ok":
            excluded["/".join(key)] += 1
            continue
        if base["work_check"] != value["work_check"]:
            work_differences.append(
                {"file": file, "mode": mode, "transport": transport, "profile": profile}
            )
            continue
        ratio = value["median"] / base["median"]
        for group in value["groups"]:
            paired[(*key, group)].append(ratio)
    comparisons = [
        {
            "profile": k[0],
            "mode": k[1],
            "transport": k[2],
            "group": k[3],
            "pairs": len(v),
            "geomean_ratio": math.exp(statistics.fmean(math.log(x) for x in v)),
            "median_ratio": statistics.median(v),
            "min_ratio": min(v),
            "max_ratio": max(v),
        }
        for k, v in sorted(paired.items())
    ]
    result = {
        "baseline": args.baseline,
        "manifest_sha256": next(iter(manifests)),
        "profiles": profiles,
        "row_statuses": dict(Counter(r["status"] for r in rows)),
        "comparisons": comparisons,
        "excluded_pairs": dict(excluded),
        "work_differences": work_differences,
        "production_counts": {
            profile: {
                "complete_solved_inputs": sum(
                    v["status"] == "ok"
                    for k, v in summary.items()
                    if k[1] == "solve" and k[3] == profile
                ),
                "input_count": sum(
                    k[1] == "solve" and k[3] == profile for k in summary
                ),
                "par2_seconds": statistics.fmean(
                    v["median"]
                    if v["status"] == "ok"
                    else 2 * metadata[0]["timeout_seconds"]
                    for k, v in summary.items()
                    if k[1] == "solve" and k[3] == profile
                ),
            }
            for profile in profiles
        }
        if metadata[0]["phase"] == "solve"
        else {},
        "per_input": [
            {"file": k[0], "mode": k[1], "transport": k[2], "profile": k[3], **v}
            for k, v in sorted(summary.items())
        ],
        "limitations": "Only complete five-trial, stable-work, mutually successful pairs enter ratios. Raw failures retained. Historical command parsing does not perform current grammar checks. Solve rows need separate answer comparison and SAT-model replay; no automatic promotion.",
    }
    args.out.write_text(json.dumps(result, indent=2) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    r = sub.add_parser("run")
    r.add_argument("--manifest", type=Path, required=True)
    r.add_argument("--root", type=Path, required=True)
    r.add_argument("--profiles", type=Path, required=True)
    r.add_argument("--out", type=Path, required=True)
    r.add_argument("--phase", choices=("probes", "counters", "solve"), default="probes")
    r.add_argument("--modes", default="lexer,commands,typed")
    r.add_argument("--transports", default="preload,stream")
    r.add_argument("--repeats", type=int, default=5)
    r.add_argument("--timeout", type=float, default=120)
    r.add_argument("--memory-bytes", type=int, default=8 * 1024**3)
    r.add_argument("--shards", type=int, default=1)
    r.add_argument("--shard", type=int, default=0)
    a = sub.add_parser("analyze")
    a.add_argument("inputs", type=Path, nargs="+")
    a.add_argument("--baseline", required=True)
    a.add_argument("--out", type=Path, required=True)
    child = sub.add_parser("_exec", help=argparse.SUPPRESS)
    child.add_argument("--memory-bytes", type=int, required=True)
    child.add_argument("--cpu", type=int, required=True)
    child.add_argument("--start-fd", type=int, required=True)
    child.add_argument("--usage-fd", type=int, required=True)
    child.add_argument("command", nargs=argparse.REMAINDER)
    args = p.parse_args()
    if args.action == "run":
        if args.shards < 1 or not 0 <= args.shard < args.shards:
            raise ValueError("invalid shard")
        if args.timeout <= 0 or args.memory_bytes <= 0:
            raise ValueError("invalid resource bound")
        run(args)
    elif args.action == "analyze":
        analyze(args)
    else:
        if not os.environ.get("SLURM_JOB_ID"):
            raise ValueError("measurement execution requires SLURM")
        command = args.command[1:] if args.command[:1] == ["--"] else args.command
        if not command:
            raise ValueError("missing child command")
        pid = os.fork()
        if pid == 0:
            os.close(args.usage_fd)
            resource.setrlimit(
                resource.RLIMIT_AS, (args.memory_bytes, args.memory_bytes)
            )
            os.sched_setaffinity(0, {args.cpu})
            os.write(args.start_fd, str(time.monotonic_ns()).encode())
            os.close(args.start_fd)
            os.execv(command[0], command)
        os.close(args.start_fd)
        _, status, usage = os.wait4(pid, 0)
        finished = time.monotonic_ns()
        os.write(
            args.usage_fd,
            json.dumps(
                {
                    "rss_kib": usage.ru_maxrss,
                    "finished_ns": finished,
                }
            ).encode(),
        )
        os.close(args.usage_fd)
        code = os.waitstatus_to_exitcode(status)
        if code < 0:
            os.kill(os.getpid(), -code)
        raise SystemExit(code)


if __name__ == "__main__":
    main()
