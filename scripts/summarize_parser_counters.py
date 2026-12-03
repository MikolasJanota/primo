#!/usr/bin/env python3
"""Summarize complete optional parser counters without interpreting diagnostic times.

Input identities, one-trial coverage and successful command-work checks must agree.
Missing instrumentation fields stay null; counts are summed and nesting/RSS use
maxima. This reads retained result files only and never launches a native tool.
"""

import argparse
import collections
import json
from pathlib import Path


def summarize(directories):
    """Validate one complete diagnostic run and aggregate only its counters."""
    dirs = sorted(directories)
    if not dirs:
        raise ValueError("No counter directories supplied")
    metadata = [json.loads((d / "metadata.json").read_text()) for d in dirs]
    first = metadata[0]
    if not len(metadata) == first["shards"]:
        raise ValueError("Invalid counter results: len(metadata) == first['shards']")
    if not {m["shard"] for m in metadata} == set(range(first["shards"])):
        raise ValueError(
            "Invalid counter results: {m['shard'] for m in metadata} == set(range(first['shards']))"
        )
    for key in (
        "phase",
        "repeats",
        "warmups",
        "timeout_seconds",
        "memory_bytes",
        "manifest_sha256",
        "profiles_config_sha256",
        "driver_sha256",
        "profiles",
        "modes",
        "transports",
        "entries",
        "shards",
    ):
        if not all(m[key] == first[key] for m in metadata):
            raise ValueError(
                "Invalid counter results: all((m[key] == first[key] for m in metadata))"
            )
    if not (
        first["phase"] == "counters"
        and first["repeats"] == 1
        and (first["warmups"] == 0)
    ):
        raise ValueError(
            "Invalid counter results: first['phase'] == 'counters' and first['repeats'] == 1 and (first['warmups'] == 0)"
        )
    entries = {e["file"]: e for e in first["entries"]}
    profiles = {p["id"]: p for p in first["profiles"]}
    if len(entries) != len(first["entries"]):
        raise ValueError("Duplicate counter manifest input")
    if len(profiles) != len(first["profiles"]):
        raise ValueError("Duplicate counter profile ID")
    rows = [
        json.loads(line)
        for d in dirs
        for line in (d / "rows.jsonl").read_text().splitlines()
    ]
    expected = {
        (f, m, t, p, 0)
        for f in entries
        for m in first["modes"]
        for t in first["transports"]
        for p in profiles
    }
    seen = set()
    statuses = collections.Counter()
    groups = {}
    work = {}
    for r in rows:
        key = tuple(r[k] for k in ("file", "mode", "transport", "profile", "trial"))
        if not (key in expected and key not in seen):
            raise ValueError(
                "Invalid counter results: key in expected and key not in seen"
            )
        seen.add(key)
        if not (
            r["input_sha256"] == entries[r["file"]]["sha256"]
            and r["groups"] == entries[r["file"]]["groups"]
            and (not r["warmup"])
        ):
            raise ValueError(
                "Invalid counter results: r['input_sha256'] == entries[r['file']]['sha256'] and r['groups'] == entries[r['file']]['groups'] and (not r['warmup'])"
            )
        if r["status"] not in ("ok", "timeout"):
            raise ValueError(
                "Invalid counter results: r['status'] in ('ok', 'timeout')"
            )
        statuses[r["status"]] += 1
        groupkey = (r["mode"], r["transport"], r["profile"])
        groups.setdefault(groupkey, []).append(r)
        if r["status"] == "ok":
            if not r["probe"]["metrics_enabled"] == 1:
                raise ValueError(
                    "Invalid counter results: r['probe']['metrics_enabled'] == 1"
                )
            check = tuple(
                r["probe"][k] for k in ("units", "checksum", "skipped_queries")
            )
            wk = key[:3]
            if not (wk not in work or work[wk] == check):
                raise ValueError(
                    "Invalid counter results: wk not in work or work[wk] == check"
                )
            work[wk] = check
    if not seen == expected:
        raise ValueError("Invalid counter results: seen == expected")
    fields = [
        "tokens",
        "symbol_classifications",
        "copied_bytes",
        "syntax_nodes",
        "syntax_copy_nodes",
        "batches",
        "borrowed_tokens",
        "fallback_tokens",
        "max_nesting",
        "new_calls",
        "new_bytes",
        "frame_scratch_reuses",
    ]
    summaries = []
    for (mode, transport, profile), items in sorted(groups.items()):
        for group in sorted({g for r in items for g in r["groups"]}):
            subset = [r for r in items if group in r["groups"]]
            ok = [r for r in subset if r["status"] == "ok"]
            totals = {}
            for field in fields:
                measured = [r["probe"][field] for r in ok if field in r["probe"]]
                totals[field] = {
                    "measured_rows": len(measured),
                    "value": (
                        max(measured) if field == "max_nesting" else sum(measured)
                    )
                    if len(measured) == len(ok) and ok
                    else None,
                }
            summaries.append(
                {
                    "profile": profile,
                    "mode": mode,
                    "transport": transport,
                    "group": group,
                    "inputs": len(subset),
                    "successful_inputs": len(ok),
                    "statuses": dict(collections.Counter(r["status"] for r in subset)),
                    "counters": totals,
                    "max_process_rss_kib": max(
                        (r["probe"].get("rss_kib", 0) for r in ok), default=0
                    ),
                }
            )
    result = {
        "manifest_sha256": first["manifest_sha256"],
        "config_sha256": first["profiles_config_sha256"],
        "driver_sha256": first["driver_sha256"],
        "row_statuses": dict(statuses),
        "summaries": summaries,
        "scope": "Diagnostic counters only, one actual trial/no warmup; no times compared. Missing counter fields are unmeasured(null), not zero. C++new bytes are cumulative requests, not allmalloc/GMP orpeakmemory. Nesting/RSS use maximum, never sum. Onlysame successful input/work sets may be compared.",
    }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, nargs="+", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = summarize(args.inputs)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(
        json.dumps(
            {
                "rows": sum(result["row_statuses"].values()),
                "statuses": result["row_statuses"],
                "group_summaries": len(result["summaries"]),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
