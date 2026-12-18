"""Audit timing and model jobs, or summarize the resulting CSV by input.

Set PRIMO_BOUND_SET to full or bofill. Pass timing directories (retries last)
and then the validation directory for full. For bofill pass alternating timing
and validation directories for both orders. Each order needs its own
validation job, even if the SAT answers are identical. With no arguments
the report uses the archived CSV alone.
"""

import csv
import gzip
import io
import json
import os
import random
import statistics
import sys
from collections import Counter
from pathlib import Path

from paired import (
    LIMIT,
    MANIFEST,
    SUITE,
    profile_flags,
    scheduling_cases,
    sha,
    slot_directory,
    sweep_order,
)

DATA = Path("benchmarks/lia-bound-lemmas-20261218")
GENERAL = Path("benchmarks/qflia-defaults-20261119/timing.json")
SCHEDULING = SUITE == "bofill"
COUNT = 652 if SCHEDULING else 200
REPEATS = 2
SOLVED = {"sat", "unsat"}
PROFILES = ("off", "on")
INITIAL = "lia.branching.initial-bound-lemmas"
SPLIT = "lia.branching.split-bound-lemmas"


def audit(paths, columns, *, sweep=False):
    if (SCHEDULING and len(paths) != 2 * REPEATS) or len(paths) < 2:
        raise ValueError("Missing timing or validation directories")
    if SCHEDULING:
        # Both orders reuse slot numbers, file names and profile names.
        # Check job IDs even when two local copies live under different roots.
        jobs = [path.resolve().name for path in paths[1::2]]
        if len(set(jobs)) != REPEATS:
            raise ValueError("Each order requires a distinct validation job")
    seen_replays = set()
    cases = (
        scheduling_cases(MANIFEST)
        if SCHEDULING
        else json.loads(MANIFEST.read_text())["cases"]
    )
    digest = sha(MANIFEST)
    binary = None
    rows = []
    for ordinal in range(COUNT * REPEATS):
        repeat, index = divmod(ordinal, COUNT)
        if SCHEDULING:
            slot = index
            timings = [paths[2 * repeat]]
            validation = paths[2 * repeat + 1]
        else:
            slot = ordinal
            timings, validation = paths[:-1], paths[-1]
        case = cases[index].copy()
        order = ["off", "on"] if (index + repeat) % 2 == 0 else ["on", "off"]
        host = None
        if sweep:
            order = sweep_order(index, repeat)
        for profile in sweep_order(0, 0) if sweep else PROFILES:
            source = slot_directory(timings, slot) / (profile + ".json")
            r = json.loads(source.read_text())
            host = host or r["host"]
            binary = binary or r["solver"]
            flags = profile_flags(profile)
            if SCHEDULING:
                if (
                    r["case"]["label_source"] != "declared"
                    or r["case"]["expected"] not in SOLVED
                ):
                    raise ValueError(source)
                case.setdefault("expected", r["case"]["expected"])
            expected = case["expected"]
            if expected == "unknown":
                retained = MANIFEST.parent / "status-inputs" / "QF_LIA" / case["file"]
                if (
                    sha(retained) != case["sha256"]
                    or "(set-info :status unsat)"
                    not in retained.read_text().splitlines()
                ):
                    raise ValueError(retained)
                expected = "unsat"
            if (
                r["manifest"] != digest
                or r["solver"] != binary
                or r["host"] != host
                or r["order"] != order
                or r["profile"] != profile
                or r["flags"] != flags
                or r["slot"] != slot
                or r["repeat"] != repeat
                or source.parent.parent.name != "lia-links-" + r["job"]
                or r["case"]["sha256"] != case["sha256"]
                or r["case"]["file"] != case["file"]
                or r["case"]["expected"] != expected
                or r["wall_ns"] <= 0
                or r["status"] not in (expected, "memory", "timeout", "unknown")
            ):
                raise ValueError(source)
            if r["status"] == "memory" and "std::bad_alloc" not in r["diagnostic"]:
                raise ValueError(source)
            stats = r.get("stats", {})
            if profile == "off" and (stats.get(INITIAL) or stats.get(SPLIT)):
                raise ValueError(source)
            if stats.get(SPLIT, 0) > 2 * stats.get("lia.branching.unique-atoms", 0):
                raise ValueError(source)
            if r["status"] == "sat":
                with (
                    validation / str(slot) / profile / "summary.csv"
                ).open() as stream:
                    # Reject an aliased summary even under distinct job directories.
                    info = os.fstat(stream.fileno())
                    identity = (info.st_dev, info.st_ino)
                    if identity in seen_replays:
                        raise ValueError(f"Reused validation summary: {stream.name}")
                    seen_replays.add(identity)
                    (m,) = csv.DictReader(stream)
                if (
                    m["answer"] != "sat"
                    or m["validator"] != "dolmen"
                    or m["solver_exit"] != "0"
                    or m["dolmen_exit"] != "0"
                    or m["outcome"] != "pass"
                    or not m["file"].endswith("/QF_LIA/" + case["file"])
                ):
                    raise ValueError(m)
            row = {
                k: r[k]
                for k in (
                    "job",
                    "slot",
                    "host",
                    "repeat",
                    "profile",
                    "status",
                    "wall_ns",
                )
            }
            row.update(
                file=case["file"],
                input_sha256=case["sha256"],
                first=order[0],
                peak_kib=r.get("peak_kib", ""),
            )
            rows.append({k: row.get(k, stats.get(k, "")) for k in columns})
    return rows, binary


def compare(blocks, bootstrap=False):
    # One block per input. Keep all repeats together when resampling.
    def par2(row):
        return int(row["wall_ns"]) / 1e9 if row["status"] in SOLVED else 2 * LIMIT

    report = {"inputs": len(blocks)}
    for index, name in enumerate(PROFILES):
        runs = [r for b in blocks for r in b[index::2]]
        report[name] = {
            "status": dict(Counter(r["status"] for r in runs)),
            "solved_every_repeat": sum(
                all(r["status"] in SOLVED for r in b[index::2]) for b in blocks
            ),
            "mean_par2_s": statistics.mean(map(par2, runs)),
            "total_matched_s": sum(
                int(r["wall_ns"])
                for b in blocks
                if all(x["status"] in SOLVED for x in b)
                for r in b[index::2]
            )
            / 1e9,
            "completed_peak_kib": max(
                (int(r["peak_kib"]) for r in runs if r["status"] in SOLVED),
                default=None,
            ),
        }
    # Include unsolved cases when assessing changes near the time limit.
    if bootstrap and len(blocks) > 1:
        deltas = [
            sum(par2(y) - par2(x) for x, y in zip(b[::2], b[1::2], strict=True))
            / REPEATS
            for b in blocks
        ]
        rng = random.Random(20261218)
        means = sorted(
            sum(rng.choices(deltas, k=len(deltas))) / len(deltas) for _ in range(10000)
        )
        report["par2_delta_s_bootstrap_95"] = [means[249], means[9749]]
    ratios = []
    for block in blocks:
        if all(r["status"] in SOLVED for r in block):
            ratios.append(
                statistics.geometric_mean(
                    int(b["wall_ns"]) / int(a["wall_ns"])
                    for a, b in zip(block[::2], block[1::2], strict=True)
                )
            )
    report["complete_inputs"] = len(ratios)
    if ratios:
        report.update(
            geomean=statistics.geometric_mean(ratios),
            median=statistics.median(ratios),
            faster=sum(x < 1 for x in ratios),
        )
        if bootstrap and len(ratios) > 1:
            rng = random.Random(20261218)
            means = sorted(
                statistics.geometric_mean(rng.choices(ratios, k=len(ratios)))
                for _ in range(10000)
            )
            report["bootstrap_95"] = [means[249], means[9749]]
    return report


def summarize(rows, pilot):
    if (
        len(rows) != COUNT * REPEATS * 2
        or len({r["input_sha256"] for r in rows}) != COUNT
    ):
        raise ValueError("Incomplete input set")
    blocks = [
        [
            r
            for offset in range(0, len(rows), 2 * COUNT)
            for r in rows[offset + i : offset + i + 2]
        ]
        for i in range(0, 2 * COUNT, 2)
    ]
    for i, b in enumerate(blocks):
        if (
            len({r["file"] for r in b}) != 1
            or [int(r["slot"]) for r in b]
            != [
                i if SCHEDULING else i + j * COUNT
                for j in range(REPEATS)
                for _ in PROFILES
            ]
            or [int(r["repeat"]) for r in b] != [0, 0, 1, 1]
            or [r["first"] for r in b]
            != [PROFILES[(i + j) % 2] for j in range(REPEATS) for _ in PROFILES]
            or len({r["input_sha256"] for r in b}) != 1
            or len({r["status"] for r in b if r["status"] in SOLVED}) > 1
            or [r["profile"] for r in b] != list(PROFILES) * REPEATS
        ):
            raise ValueError(i)
    complete = [b for b in blocks if all(r["status"] in SOLVED for r in b)]
    result = {
        "all": compare(blocks, True),
        ("outside_general" if SCHEDULING else "outside_pilot"): compare(
            [b for b in blocks if b[0]["input_sha256"] not in pilot], True
        ),
    }
    groups = {"no_links": [], "initial_only": [], "split_links": []}
    for b in complete:
        linked = b[1::2]
        group = (
            "split_links"
            if any(int(r[SPLIT] or 0) for r in linked)
            else "initial_only"
            if any(int(r[INITIAL] or 0) for r in linked)
            else "no_links"
        )
        groups[group].append(b)
    groups["any_links"] = groups["initial_only"] + groups["split_links"]
    groups["at_least_one_second"] = [
        b for b in complete if min(int(r["wall_ns"]) for r in b) >= 10**9
    ]
    result["complete_subsets"] = {k: compare(g, True) for k, g in groups.items() if g}
    result["counters_on_complete_inputs"] = {
        k: [sum(int(r[k] or 0) for b in complete for r in b[i::2]) for i in range(2)]
        for k in (
            INITIAL,
            SPLIT,
            "lra.bound-notifications",
            "lra.propagation-candidates",
            "lra.propagation-discarded-assigned",
            "lra.theory-propagations",
            "sat.conflicts",
            "sat.decisions",
        )
    }

    def family(block):
        return block[0]["file"].split("/")[int(SCHEDULING)]

    result["families"] = {
        f: compare([b for b in blocks if family(b) == f])
        for f in sorted({family(b) for b in blocks})
    }
    return result


def main():
    with (DATA / "timing.csv").open() as stream:
        pilot = csv.DictReader(stream)
        columns = pilot.fieldnames
        seen = {r["input_sha256"] for r in pilot}
    if SUITE not in {"bofill", "full"}:
        raise ValueError("Set PRIMO_BOUND_SET=full or bofill")
    if SCHEDULING:
        seen = {r["sha256"] for r in json.loads(GENERAL.read_text())["cases"]}
    target = DATA / (SUITE + ".csv.gz")
    if len(sys.argv) == 1:
        with gzip.open(target, "rt", newline="") as stream:
            rows = list(csv.DictReader(stream))
    else:
        rows, binary = audit(list(map(Path, sys.argv[1:])), columns)
        print("solver SHA-256", binary, file=sys.stderr)
        with io.StringIO(newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
            target.write_bytes(gzip.compress(stream.getvalue().encode(), mtime=0))
    print(json.dumps(summarize(rows, seen), indent=2))


if __name__ == "__main__":
    main()
