"""Audit five-profile runs and reproduce summaries from archived timing rows.

As for report.py, select PRIMO_BOUND_SET=full or bofill. With no arguments
read the compressed timing CSV. Set PRIMO_BOUND_SWEEP=small for 1, 2 and 4. With job directories use report.py's order
and require successful independent model replays for every SAT answer.
"""

import csv
import gzip
import io
import json
import sys
from pathlib import Path

from paired import CUTOFFS, SUITE, SWEEP, sweep_order
from report import (
    COUNT,
    DATA,
    INITIAL,
    REPEATS,
    SCHEDULING,
    SOLVED,
    SPLIT,
    audit,
    compare,
)

PROFILES = sweep_order(0, 0)
TERMS = "lia.branching.initial-bound-terms"
CLIPPED = "lia.branching.initial-clipped-terms"
SKIPPED = "lia.branching.skipped-bound-links"


def blocks(rows):
    stride = len(PROFILES)
    if (
        len(rows) != stride * COUNT * REPEATS
        or len({r["input_sha256"] for r in rows}) != COUNT
    ):
        raise ValueError("Incomplete cutoff sweep")
    for index in range(COUNT):
        group = {p: [] for p in PROFILES}
        for repeat in range(REPEATS):
            ordinal = repeat * COUNT + index
            sample = rows[stride * ordinal : stride * (ordinal + 1)]
            if len({r["host"] for r in sample}) != 1:
                raise ValueError("Unpaired hosts")
            for p, r in zip(PROFILES, sample, strict=True):
                if (
                    r["profile"] != p
                    or int(r["slot"]) != (index if SCHEDULING else ordinal)
                    or int(r["repeat"]) != repeat
                    or r["first"] != sweep_order(index, repeat)[0]
                ):
                    raise ValueError(r)
                group[p].append(r)
        runs = [r for pair in group.values() for r in pair]
        if (
            len({(r["file"], r["input_sha256"]) for r in runs}) != 1
            or len({r["status"] for r in runs if r["status"] in SOLVED}) > 1
        ):
            raise ValueError(index)
        yield group


def solved(pair):
    return all(r["status"] in SOLVED for r in pair)


def distribution(complete):
    # Count each term once per input. The prefix rule excludes the first
    # threshold when N+1 earlier entries exist, i.e. at term size N+2.
    low, middle, high = (cutoff + 1 for cutoff in CUTOFFS)
    bins = {
        f"1-{low}": 0,
        f"{low + 1}-{middle}": 0,
        f"{middle + 1}-{high}": 0,
        f"{high + 1}+": 0,
    }
    for group in complete:
        terms = {int(r[TERMS] or 0) for p in PROFILES[1:] for r in group[p]}
        (total,) = terms
        counts = [total]
        for p in PROFILES[1:]:
            (clipped,) = {int(r[CLIPPED] or 0) for r in group[p]}
            counts.append(clipped)
        if counts[-1] or counts != sorted(counts, reverse=True):
            raise ValueError(group["off"][0]["file"])
        for label, before, after in zip(bins, counts[:-1], counts[1:], strict=True):
            bins[label] += before - after
    return bins


def summarize(groups, detailed=False):
    complete = [g for g in groups if all(map(solved, g.values()))]
    summary = {"inputs": len(groups), "matched": len(complete)}
    summary["initial_thresholds_per_term"] = distribution(complete)
    for p in PROFILES:

        def paired(g, profile=p):
            return [r for pair in zip(g["off"], g[profile], strict=True) for r in pair]

        comparison = compare([paired(g) for g in groups], detailed and p != "off")
        common = compare([paired(g) for g in complete]) if complete else {}
        metrics = comparison.pop("on")
        del comparison["off"], comparison["inputs"]
        metrics["gains"] = sum(solved(g[p]) and not solved(g["off"]) for g in groups)
        metrics["losses"] = sum(solved(g["off"]) and not solved(g[p]) for g in groups)
        metrics["vs_off"] = comparison
        metrics["common_seconds"] = common["on"]["total_matched_s"] if complete else 0
        if complete:
            metrics["common_geomean"] = common["geomean"]
        metrics["inputs_with_skips"] = sum(
            any(int(r[SKIPPED] or 0) for r in g[p]) for g in complete
        )
        if not detailed:
            summary[p] = {
                k: metrics[k]
                for k in (
                    "solved_every_repeat",
                    "mean_par2_s",
                    "common_seconds",
                    "inputs_with_skips",
                    "gains",
                    "losses",
                )
            }
            if complete:
                summary[p]["common_geomean"] = common["geomean"]
            continue
        metrics["counters"] = {
            k: sum(int(r[k] or 0) for g in complete for r in g[p])
            for k in (
                TERMS,
                CLIPPED,
                SKIPPED,
                INITIAL,
                SPLIT,
                "sat.decisions",
                "sat.conflicts",
                "sat.clauses",
                "sat.propagations",
                "lra.propagation-candidates",
            )
        }
        summary[p] = metrics
    return summary


def main():
    if SUITE not in ("full", "bofill"):
        raise ValueError("Select full or bofill")
    prefix = "cutoff-small" if SWEEP == "small" else "cutoff"
    target = DATA / f"{prefix}-{SUITE}.csv.gz"
    if len(sys.argv) > 1:
        with (DATA / "timing.csv").open() as stream:
            columns = next(csv.reader(stream)) + [TERMS, CLIPPED, SKIPPED]
        rows, binary = audit(list(map(Path, sys.argv[1:])), columns, sweep=True)
        print("solver SHA-256", binary, file=sys.stderr)
        with io.StringIO(newline="") as out:
            writer = csv.DictWriter(out, fieldnames=columns, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
            target.write_bytes(gzip.compress(out.getvalue().encode(), mtime=0))
    with gzip.open(target, "rt", newline="") as stream:
        groups = list(blocks(list(csv.DictReader(stream))))
    families = {}
    for g in groups:
        family = g["off"][0]["file"].split("/")[int(SCHEDULING)]
        families.setdefault(family, []).append(g)
    print(
        json.dumps(
            {
                "all": summarize(groups, True),
                "families": {k: summarize(v) for k, v in sorted(families.items())},
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
