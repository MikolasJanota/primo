#!/usr/bin/env bash
#SBATCH --job-name=primo-broad-models
#SBATCH --array=0-63%16
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=16G
#SBATCH --time=02:00:00
#SBATCH --output=slurm_logs/%x-%A_%a.out
#SBATCH --error=slurm_logs/%x-%A_%a.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
export PATH="$PWD/contrib/local/bin:$PATH"
python3 scripts/benchmark_model_replay.py replay \
  --out "${PRIMO_BROAD_REPLAYS:?}/shard-${SLURM_ARRAY_TASK_ID:?}" \
  --model-timeout 120 --dolmen-timeout 60 --dolmen-size 8G --dolmen-arg=--strict=false
