#!/usr/bin/env bash
#SBATCH --job-name=qflra-refine-by-size
#SBATCH --array=1-80%8
#SBATCH --cpus-per-task=1
#SBATCH --mem=5G
#SBATCH --time=00:12:00
#SBATCH --output=logs/%x-%A-%a.log
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
ulimit -v 4194304
ulimit -f 262144
# Each array index names a frozen ascending size rank. A smaller range can be
# submitted with sbatch --array=1-10, for example.
export PYTHONPATH=$PWD/scripts/qualification/source_prefix
python3.11 - <<'PY'
import csv
import os
import subprocess
import sys
from pathlib import Path

from easy_corpus import digest

rank = int(os.environ["SLURM_ARRAY_TASK_ID"])
with Path("docs/evidence/data/qflra-v24-open-by-size.csv").open() as f:
    rows = {int(row["rank"]): row for row in csv.DictReader(f)}
row = rows[rank]
src = Path(os.environ["PRIMO_CORPUS"]) / row["path"]
if src.stat().st_size != int(row["bytes"]) or digest(src) != row["sha256"]:
    raise ValueError(f"mismatched original input at rank {rank}")
out = Path("results") / ("source-refinement-" + os.environ["SLURM_ARRAY_JOB_ID"]) / row["index"].zfill(4)
cmd = [sys.executable, "scripts/qualification/source_prefix/refine_source_cnf.py",
       str(src), str(out), "build-slurm-rel/primo", "build-slurm-rel/primo_source_witness",
       os.environ["PRIMO_PREFIX_UM"], os.environ["PRIMO_PREFIX_AXIOMS"], os.environ["PRIMO_SAT_SOLVER"]]
if os.environ.get("PRIMO_SOURCE_GUIDE") == "1":
    cmd.extend(["--guide", "--limit", "2500", "--seconds", "420"])
if os.environ.get("PRIMO_SOURCE_CORE") == "1":
    cmd.extend(["--core-reference", os.environ["PRIMO_SPLIT_REFERENCE"]])
if "PRIMO_SOURCE_MAX_TERM_NODES" in os.environ:
    cmd.extend(["--max-term-nodes", os.environ["PRIMO_SOURCE_MAX_TERM_NODES"]])
raise SystemExit(subprocess.run(cmd).returncode)
PY
