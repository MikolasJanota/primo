#!/usr/bin/env bash
#SBATCH --job-name=primo-parser-event-target-counters
#SBATCH --array=0-20%4
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=00:10:00
#SBATCH --output=slurm_logs/%x-%A_%a.out
#SBATCH --error=slurm_logs/%x-%A_%a.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
shard=$(python3 - "$SLURM_ARRAY_TASK_ID" <<'PY'
import json
import sys
from pathlib import Path
s = json.loads(Path('tmp/parser-candidate-schedule-20261129.json').read_text())
assert len(s['order']) == 171
print(s['order'][int(sys.argv[1])])
PY
)
srun --ntasks=1 --cpu-bind=cores python3 scripts/benchmark_parser.py run \
  --manifest benchmarks/parser-performance-2025.json --root "${PRIMO_CORPUS_ROOT:?}" \
  --profiles tmp/events-target-counter-profiles.json --phase counters \
  --modes typed --transports preload --timeout 120 --shards 171 --shard "$shard" \
  --out "results/events-target-counters-v1/shard-$shard"
