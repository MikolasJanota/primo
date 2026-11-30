#!/usr/bin/env bash
#SBATCH --job-name=primo-bindings-fuzz
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --time=00:20:00
#SBATCH --output=slurm_logs/%x-%A_%a.out
#SBATCH --error=slurm_logs/%x-%A_%a.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
export PATH="$PWD/contrib/local/bin:$PATH"
./build-slurm-rel/primo --version | grep -Fx "git: ${PRIMO_EXPECTED_GIT:?}"
command -v fuzzsmt
command -v z3
shard=${SLURM_ARRAY_TASK_ID:?}
seed=$((202611300 + shard))
python3 scripts/fuzz_external.py --fuzzer fuzzsmt \
  --solver './build-slurm-rel/primo --quiet --check-model' --refs z3 --logic QF_UF \
  --count 750 --seed "$seed" --timeout 5 \
  --fuzzer-args '-ms 1 -Ms 4 -mv 1 -Mv 6 -mf 1 -mp 1 -ma 1 -Ma 4' \
  --out "${PRIMO_BINDINGS_OUT:?}/fuzzsmt-$shard"
python3 - "${PRIMO_BINDINGS_OUT:?}/fuzzsmt-$shard" <<'PYCODE'
import csv
import json
import os
import sys
from collections import Counter
from pathlib import Path
out = Path(sys.argv[1])
rows = list(csv.DictReader((out / 'summary.csv').open()))
counts = Counter(row['outcome'] for row in rows)
summary = {'source_commit': os.environ['PRIMO_EXPECTED_GIT'],
           'slurm_job': os.environ['SLURM_JOB_ID'],
           'shard': os.environ['SLURM_ARRAY_TASK_ID'],
           'seed': 202611300 + int(os.environ['SLURM_ARRAY_TASK_ID']),
           'generated': len(rows), 'counts': dict(counts)}
(out / 'gate-summary.json').write_text(json.dumps(summary, indent=2) + '\n')
assert len(rows) == 750 and set(counts) <= {'PASS', 'UNKNOWN_INVOLVED', 'TIMEOUT'}, summary
PYCODE
