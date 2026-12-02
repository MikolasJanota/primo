#!/usr/bin/env bash
#SBATCH --job-name=primo-parser-measurement
#SBATCH --array=0-3%4
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=00:45:00
#SBATCH --output=slurm_logs/%x-%A_%a.out
#SBATCH --error=slurm_logs/%x-%A_%a.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?prepared workspace required}"
phase=${PRIMO_MEASUREMENT_PHASE:?probes,counters,solve required}
timeout_seconds=120
if [[ $phase == solve ]]; then timeout_seconds=30; fi
mkdir -p "${PRIMO_MEASUREMENT_OUT:?fresh output required}"
{
  uname -a
  if command -v lscpu >/dev/null; then lscpu; else cat /proc/cpuinfo; fi
  sha256sum scripts/benchmark_parser.py benchmarks/parser-performance-2025.json
} > "$PRIMO_MEASUREMENT_OUT/machine-$SLURM_ARRAY_TASK_ID.txt"
srun --ntasks=1 --cpu-bind=cores python3 scripts/benchmark_parser.py run \
  --manifest benchmarks/parser-performance-2025.json --root "${PRIMO_CORPUS_ROOT:?}" \
  --profiles "${PRIMO_MEASUREMENT_PROFILES:?private identity-pinned profile config required}" \
  --phase "$phase" --timeout "$timeout_seconds" \
  --shards "${PRIMO_MEASUREMENT_SHARDS:-4}" --shard "$SLURM_ARRAY_TASK_ID" \
  --out "${PRIMO_MEASUREMENT_OUT:?fresh output required}/shard-$SLURM_ARRAY_TASK_ID"
