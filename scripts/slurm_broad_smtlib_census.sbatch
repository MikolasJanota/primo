#!/usr/bin/env bash
#SBATCH --job-name=primo-broad-census
#SBATCH --array=0-63%4
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=160G
#SBATCH --time=02:00:00
#SBATCH --output=slurm_logs/%x-%A_%a.out
#SBATCH --error=slurm_logs/%x-%A_%a.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
export PYTHONPATH="$PWD/scripts"
mkdir -p "${PRIMO_BROAD_OUT:?}"
lscpu > "$PRIMO_BROAD_OUT/hardware-${SLURM_ARRAY_TASK_ID:?}.txt"
python3 "${PRIMO_CENSUS_SCRIPT:-scripts/broad_smtlib_census.py}" run \
  --manifest "${PRIMO_BROAD_CORPUS:?}/manifest.json" \
  --root "$PRIMO_BROAD_CORPUS/inputs" --profiles "${PRIMO_BROAD_PROFILES:?}" \
  --shards "${PRIMO_BROAD_SHARDS:-64}" --shard "${SLURM_ARRAY_TASK_ID:?}" \
  --workers 16 --timeout 30 --memory-bytes 8589934592 \
  --campaign "${PRIMO_BROAD_OUT:?}" --out "$PRIMO_BROAD_OUT/shard-$SLURM_ARRAY_TASK_ID"
