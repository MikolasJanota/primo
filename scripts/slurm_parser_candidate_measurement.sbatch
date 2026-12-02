#!/usr/bin/env bash
#SBATCH --job-name=primo-parser-candidates
#SBATCH --array=0-170%8
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=03:00:00
#SBATCH --output=slurm_logs/%x-%A_%a.out
#SBATCH --error=slurm_logs/%x-%A_%a.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?prepared workspace required}"
shard=$(python3 - "${PRIMO_MEASUREMENT_SCHEDULE:?}" "$SLURM_ARRAY_TASK_ID" <<'PY'
import json
import sys
from pathlib import Path
schedule = json.loads(Path(sys.argv[1]).read_text())
assert len(schedule['order']) == 171 and sorted(schedule['order']) == list(range(171))
print(schedule['order'][int(sys.argv[2])])
PY
)
phase=${PRIMO_MEASUREMENT_PHASE:-probes}
timeout_seconds=120
if [[ $phase == solve ]]; then timeout_seconds=30; fi
out=${PRIMO_MEASUREMENT_OUT:?fresh output required}
mkdir -p "$out"
{
  uname -a
  if command -v lscpu >/dev/null; then lscpu; else cat /proc/cpuinfo; fi
  sha256sum scripts/benchmark_parser.py benchmarks/parser-performance-2025.json \
    "${PRIMO_MEASUREMENT_SCHEDULE:?}"
} > "$out/machine-$shard.txt"
srun --ntasks=1 --cpu-bind=cores python3 scripts/benchmark_parser.py run \
  --manifest benchmarks/parser-performance-2025.json --root "${PRIMO_CORPUS_ROOT:?}" \
  --profiles "${PRIMO_MEASUREMENT_PROFILES:?private SHA-pinned profiles required}" \
  --phase "$phase" --timeout "$timeout_seconds" --shards 171 --shard "$shard" \
  --out "$out/shard-$shard"
