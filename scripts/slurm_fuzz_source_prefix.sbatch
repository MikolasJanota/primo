#!/usr/bin/env bash
#SBATCH --job-name=primo-prefix-fuzz
#SBATCH --cpus-per-task=1
#SBATCH --mem=3G
#SBATCH --time=00:28:00
#SBATCH --array=0-9%10
#SBATCH --output=logs/%x-%A-%a.out
#SBATCH --error=logs/%x-%A-%a.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?qualified Primo workspace}"
python3 scripts/fuzz_source_prefix.py --solver "$PWD/build-slurm-rel/primo" \
  --reference "${PRIMO_SPLIT_REFERENCE:?Z3}" --cadical "${PRIMO_SAT_SOLVER:?CaDiCaL}" \
  --um "${PRIMO_PREFIX_UM:?restored and built v15 checkout}" \
  --count 100 --seed "$((2026120400 + SLURM_ARRAY_TASK_ID))" \
  --out "$PWD/results/source-prefix-fuzz-$SLURM_ARRAY_JOB_ID/shard-$SLURM_ARRAY_TASK_ID"
