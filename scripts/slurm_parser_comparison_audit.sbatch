#!/usr/bin/env bash
#SBATCH --job-name=primo-parser-comparison-audit
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=00:10:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?prepared workspace required}"
out=${PRIMO_ANALYSIS_OUT:?fresh analysis file required}
test ! -e "$out"
python3 scripts/benchmark_parser.py analyze \
  --baseline qualified-tree --out "$out" \
  "${PRIMO_PARENT_RESULTS:?completed probe directory required}"/shard-*
python3 - "$out" <<'PY'
import json
import sys
from pathlib import Path

result = json.loads(Path(sys.argv[1]).read_text())
unexpected = set(result['row_statuses']) - {'ok', 'timeout', 'not-run-after-failure'}
unstable = [row for row in result['per_input']
            if row['status'] != 'ok' and row['statuses'] == {'ok': 5}]
if unexpected or unstable or result['work_differences']:
    raise ValueError({'unexpected_statuses': sorted(unexpected),
                      'unstable_successful_work': unstable,
                      'work_differences': result['work_differences']})
print(json.dumps({'row_statuses': result['row_statuses'],
                  'work_differences': 0, 'unstable_successful_work': 0}))
PY
