#!/usr/bin/env python3
"""Hash and forward a proof stream with bounded buffers and no proof file."""

import argparse
import hashlib
import json
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    digest = hashlib.sha256()
    total = 0
    while data := os.read(0, 65536):
        digest.update(data)
        total += len(data)
        remaining = memoryview(data)
        while remaining:
            written = os.write(1, remaining)
            if written <= 0:
                raise OSError("proof forwarding made no progress")
            remaining = remaining[written:]
    args.report.write_text(
        json.dumps({"sha256": digest.hexdigest(), "bytes": total}) + "\n"
    )


if __name__ == "__main__":
    main()
