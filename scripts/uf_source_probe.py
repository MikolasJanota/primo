"""Separate diagnostic on four QG inputs with the unused U declaration removed."""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from uf_source_audit import certify, source_copy

EXAMPLES = (
    "qg5/iso_icl068.smt2",
    "qg6/iso_icl_sk006.smt2",
    "qg7/iso_brn_sk025.smt2",
    "loops6/iso_icl018.smt2",
)


def main():
    output = Path("probe-" + os.environ["SLURM_JOB_ID"] + ".json")
    root, solver = sys.argv[1:]
    um = Path(os.environ.get("UF_UM", "../uf45/final")).resolve()
    tools = {
        key: hashlib.sha256(Path(os.environ[key]).read_bytes()).hexdigest()
        for key in ("CARCARA", "CADICAL")
    }
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        ax = Path(tmp) / "ax"
        subprocess.run([um / "build-axioms", "--fragment", "equality", ax], check=True)
        for example in EXAMPLES:
            rel = "QG-classification/" + example
            data = (Path(root) / rel).read_bytes()
            row = {"path": rel, "original_sha256": hashlib.sha256(data).hexdigest()}
            reduced, count = re.subn(r"(?m)^\(declare-sort U 0\)\n", "", data.decode())
            if count != 1 or re.search(r"\bU\b", source_copy(reduced, {})):
                raise ValueError(rel)
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                path = Path(work) / "probe.smt2"
                path.write_text(reduced)
                certify(row, path, solver, um, ax, Path(work))
            rows.append(row)
            output.write_text(json.dumps({"tools": tools, "rows": rows}, indent=2))


if __name__ == "__main__":
    main()
