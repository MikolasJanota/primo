#!/usr/bin/env python3
"""Freeze parser inputs from checksummed 2025 archives and repository manifests.

Run archive decoding and selection in SLURM. Selection uses raw structural
signatures, not semantic parsing; later probes measure exact token categories.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
import re
import subprocess
import tarfile
from collections import Counter
from pathlib import Path, PurePosixPath

LOGICS = ("QF_UF", "QF_LRA", "QF_LIA", "QF_UFLRA", "QF_UFLIA", "UF")
KINDS = ("non-incremental", "incremental")
SIZES = ("small", "medium", "large")
STRUCTURES = ("binder", "quoted-name", "decimal", "plain")
LIMIT = 16 * 1024 * 1024


def digest(path: Path, algorithm: str = "sha256") -> str:
    value = hashlib.new(algorithm)
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def relative_name(name: str, logic: str) -> str:
    parts = PurePosixPath(name).parts
    if PurePosixPath(name).is_absolute() or ".." in parts:
        raise ValueError("unsafe archive path: " + name)
    if logic in parts:
        parts = parts[parts.index(logic) + 1 :]
    if not parts:
        raise ValueError("missing filename: " + name)
    return "/".join(parts)


def signature(data: bytes) -> str:
    # These reproducible byte patterns classify raw token structure. Comments
    # and metadata are deliberately included; this is not a language validator.
    if re.search(rb"\(\s*(?:let|forall|exists)\s*\(", data):
        return "binder"
    if b"|" in data:
        return "quoted-name"
    if re.search(rb"\b[0-9]+\.[0-9]+\b", data):
        return "decimal"
    return "plain"


def requirements(root: Path):
    required = {}
    identities = {}

    def add(kind, logic, name, source, expected=None):
        key = "/".join((kind, logic, relative_name(name, logic)))
        item = required.setdefault(key, {"sources": [], "sha256": expected})
        if item["sha256"] and expected and item["sha256"] != expected:
            raise ValueError("conflicting expected hash: " + key)
        item["sha256"] = item["sha256"] or expected
        item["sources"].append(source)

    for logic in LOGICS[:-1]:
        p = root / ("incremental-preservation-" + logic.lower() + ".txt")
        identities[p.name] = digest(p)
        for line in p.read_text().splitlines():
            if line.strip() and not line.startswith("#"):
                add("non-incremental", logic, line.strip(), p.name)
    for filename, kind, fixed_logic in [
        ("incremental-parser-real-25.json", "non-incremental", None),
        ("native-incremental-qf-lra.json", "incremental", "QF_LRA"),
    ]:
        p = root / filename
        identities[p.name] = digest(p)
        for row in json.loads(p.read_text())["entries"]:
            add(kind, fixed_logic or row["logic"], row["file"], p.name, row["sha256"])
    p = root / "native-uf-incremental-seeds.txt"
    identities[p.name] = digest(p)
    for line in p.read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            add("incremental", "QF_UF", line.strip(), p.name)
    p = root / "native-uf-incremental.json"
    identities[p.name] = digest(p)
    return required, identities


def freeze(args):
    args.out.mkdir(parents=True, exist_ok=False)
    required, manifests = requirements(args.manifests)
    archives = json.loads(args.archives.read_text())
    if len(archives) != len(KINDS) * len(LOGICS) or {
        (item["kind"], item["logic"]) for item in archives
    } != set(itertools.product(KINDS, LOGICS)):
        raise ValueError(
            "catalog must identify each of the twelve logic/use archives once"
        )
    selected, winners, counts, excluded = {}, {}, Counter(), Counter()
    archive_ids = []
    for archive in archives:
        archive_path = PurePosixPath(archive["file"])
        if archive_path.is_absolute() or ".." in archive_path.parts:
            raise ValueError("unsafe archive catalog path")
        path = args.corpus / archive["file"]
        if (
            path.stat().st_size != archive["bytes"]
            or digest(path, "md5") != archive["md5"]
        ):
            raise ValueError("archive identity mismatch: " + archive["file"])
        identity = {**archive, "sha256": digest(path)}
        archive_ids.append(identity)
        print("archive verified", archive["file"], flush=True)
        kind, logic = archive["kind"], archive["logic"]
        with (
            (args.out / (kind + "-" + logic + ".zstd.stderr")).open("w") as error,
            subprocess.Popen(
                ["zstd", "-dc", str(path)], stdout=subprocess.PIPE, stderr=error
            ) as process,
        ):
            with tarfile.open(fileobj=process.stdout, mode="r|") as tar:
                for member in tar:
                    if not member.isfile() or not member.name.endswith(".smt2"):
                        continue
                    name = relative_name(member.name, logic)
                    key = f"{kind}/{logic}/{name}"
                    wanted = key in required
                    if member.size >= LIMIT and not wanted:
                        excluded[(kind, logic)] += 1
                        continue
                    stream = tar.extractfile(member)
                    if stream is None:
                        raise ValueError("missing tar payload: " + member.name)
                    data = stream.read()
                    if len(data) != member.size:
                        raise ValueError("truncated tar member: " + member.name)
                    structure = signature(data)
                    size = (
                        "small"
                        if len(data) < 65536
                        else "medium"
                        if len(data) < 1048576
                        else "large"
                    )
                    cell = (kind, logic, size, structure)
                    eligible = member.size < LIMIT
                    if eligible:
                        counts[cell] += 1
                    rank = hashlib.sha256(
                        ("primo-parser-2025-v1\0" + key).encode()
                    ).hexdigest()
                    winner = eligible and (
                        cell not in winners or rank < winners[cell][0]
                    )
                    if not wanted and not winner:
                        continue
                    sha = hashlib.sha256(data).hexdigest()
                    if (
                        wanted
                        and required[key]["sha256"]
                        and sha != required[key]["sha256"]
                    ):
                        raise ValueError("repository manifest hash mismatch: " + key)
                    if winner:
                        if cell in winners:
                            old = winners[cell][1]
                            if old not in required:
                                (args.out / "inputs" / old).unlink()
                                selected.pop(old)
                        winners[cell] = (rank, key)
                    destination = args.out / "inputs" / key
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_bytes(data)
                    selected[key] = {
                        "file": key,
                        "logic": logic,
                        "kind": kind,
                        "bytes": len(data),
                        "sha256": sha,
                        "size": size,
                        "structure": structure,
                        "rank": rank,
                        "sources": required.get(key, {}).get("sources", []),
                    }
            for _chunk in iter(lambda: process.stdout.read(1024 * 1024), b""):
                pass
            process.stdout.close()
            if process.wait() != 0:
                raise ValueError("zstd decoding failed: " + archive["file"])
    for cell, (_, key) in winners.items():
        selected[key]["sample_cell"] = "/".join(cell)
    missing = sorted(set(required) - selected.keys())
    cells = list(itertools.product(KINDS, LOGICS, SIZES, STRUCTURES))
    result = {
        "schema_version": 1,
        "selection": "minimum SHA256(primo-parser-2025-v1 NUL canonical-path) per raw-signature cell; full original scripts, including existing native seed sessions",
        "size_boundaries": {
            "small": "[0,65536)",
            "medium": "[65536,1048576)",
            "large": "[1048576,16777216)",
        },
        "structure_priority": list(STRUCTURES),
        "structure_limitations": "raw byte signatures include comments and metadata; not a validity test; actual lexer counts recorded separately",
        "oversize_sample_excluded": {
            "/".join(k): v for k, v in sorted(excluded.items())
        },
        "archives": archive_ids,
        "repository_manifests": manifests,
        "strata": [
            {
                "cell": "/".join(cell),
                "eligible": counts[cell],
                "selected": winners.get(cell, (None, None))[1],
            }
            for cell in cells
        ],
        "missing_strata": ["/".join(c) for c in cells if not counts[c]],
        "missing_repository_inputs": missing,
        "target": {
            "mode": "typed",
            "entries": "sample_cell present, kind=non-incremental, size=medium or large; all six supported logics; compatibility auto (unversioned starts at 2.7)",
            "minimum_improvement": 0.10,
            "maximum_other_stratum_or_production_regression": 0.05,
        },
        "entries": [selected[k] for k in sorted(selected)],
    }
    output = args.out / "manifest.json"
    output.write_text(json.dumps(result, indent=2) + "\n")
    (args.out / "manifest.sha256").write_text(digest(output) + "  manifest.json\n")
    print(
        "selected",
        len(selected),
        "missing repository inputs",
        len(missing),
        "missing strata",
        len(result["missing_strata"]),
        flush=True,
    )
    if missing:
        raise ValueError(
            "required repository parser/session inputs missing; inspect manifest"
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archives", type=Path, required=True)
    p.add_argument("--corpus", type=Path, required=True)
    p.add_argument("--manifests", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if not os.environ.get("SLURM_JOB_ID"):
        p.error("archive verification and selection require a SLURM allocation")
    freeze(args)


if __name__ == "__main__":
    main()
