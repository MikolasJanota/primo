#!/usr/bin/env python3
"""Write a path-by-path inventory of an ordered downstream uM patch queue."""

import argparse
import csv
import subprocess
import sys
from collections import defaultdict
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("base")
    parser.add_argument("previous", help="previously measured downstream revision")
    parser.add_argument("tip")
    args = parser.parse_args()

    def git(*cmd):
        return subprocess.check_output(["git", "-C", args.repo, *cmd])

    def tree(revision):
        files = {}
        for record in git("ls-tree", "-r", "-z", revision).split(b"\0"):
            if record:
                metadata, path = record.split(b"\t", 1)
                mode, _, oid = metadata.split()
                files[path] = mode.decode() + ":" + oid.decode()
        return files

    base, previous, tip = (
        git("rev-parse", rev + "^{commit}").decode().strip()
        for rev in (args.base, args.previous, args.tip)
    )
    parent = base
    chain = (
        git("rev-list", "--reverse", "--first-parent", f"{base}..{tip}")
        .decode()
        .splitlines()
    )
    if previous != base and previous not in chain:
        parser.error("previous revision must belong to this queue")
    edits = defaultdict(list)
    for number, commit in enumerate(chain, 1):
        parents = git("show", "-s", "--format=%P", commit).decode().split()
        if parents != [parent]:
            parser.error("queue must be a linear sequence rooted at base")
        for path in git(
            "diff", "--name-only", "--no-renames", "-z", parent, commit
        ).split(b"\0"):
            if path:
                edits[path].append(f"{number:04d}")
        parent = commit
    if parent != tip:
        parser.error("base must be an ancestor of tip")
    versions = [tree(rev) for rev in (base, previous, tip)]
    writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    writer.writerow(
        ["path", "patches", "upstream_mode_blob", "previous_mode_blob", "tip_mode_blob"]
    )
    for path in sorted(edits):
        writer.writerow(
            [
                path.decode(),
                ",".join(edits[path]),
                *(v.get(path, "-") for v in versions),
            ]
        )


if __name__ == "__main__":
    main()
