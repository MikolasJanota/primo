#!/usr/bin/env bash
#SBATCH --job-name=primo-parser-models
#SBATCH --array=0-63%4
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=01:10:00
#SBATCH --output=slurm_logs/%x-%A_%a.out
#SBATCH --error=slurm_logs/%x-%A_%a.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?prepared workspace required}"
srun --ntasks=1 --cpu-bind=cores python3 \
  "${PRIMO_VALIDATION_DRIVER:-scripts/check_parser_production.py}" \
  --inputs "${PRIMO_PARENT_RESULTS:?completed solve directory required}"/shard-* \
  --root "${PRIMO_CORPUS_ROOT:?}" --dolmen "${PRIMO_DOLMEN:?}" \
  --shards "${PRIMO_MODEL_SHARDS:-64}" --shard "$SLURM_ARRAY_TASK_ID" \
  --timeout 60 --dolmen-timeout 60 \
  --out "${PRIMO_MODEL_OUT:?fresh correctness directory required}/shard-$SLURM_ARRAY_TASK_ID"
