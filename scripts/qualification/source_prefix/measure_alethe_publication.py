"""Measure one checked proof export in a fresh process (Linux peak RSS in KiB)."""

import argparse
import hashlib
import json
import os
import resource
import runpy
import sys
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("driver", "primo", "original", "output"):
        parser.add_argument(key, type=Path)
    parser.add_argument("source_sha256")
    args = parser.parse_args()
    if hashlib.sha256(args.original.read_bytes()).hexdigest() != args.source_sha256:
        parser.error("original digest differs")
    # The driver imports its adjacent helpers; use the measured revision's tree.
    sys.path.insert(0, str(args.driver.resolve().parent))
    publish = runpy.run_path(str(args.driver))["export"]
    cadical = os.environ.get("CADICAL", "cadical")
    calls = 0

    def count_calls(event, arguments):
        nonlocal calls
        if event == "subprocess.Popen" and os.fsdecode(arguments[0]) == cadical:
            calls += 1

    sys.addaudithook(count_calls)
    start = time.monotonic()
    verdict = publish(args.primo, args.output, args.original)
    elapsed = time.monotonic() - start
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    child_peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    print(
        json.dumps(
            {
                "verdict": verdict,
                "cadical_calls": calls,
                "seconds": round(elapsed, 6),
                "driver_peak_kib": peak,
                "max_child_peak_kib": child_peak,
                "bytes": args.output.stat().st_size if args.output.exists() else 0,
                "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest()
                if args.output.exists()
                else "",
            }
        )
    )


if __name__ == "__main__":
    main()
