#!/usr/bin/env bash
#SBATCH --job-name=primo-alethe-fragments
#SBATCH --array=0-7%8
#SBATCH --cpus-per-task=1
#SBATCH --mem=5G
#SBATCH --time=00:40:00
#SBATCH --output=logs/%x-%A-%a.out
#SBATCH --error=logs/%x-%A-%a.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?qualified workspace}"
: "${PRIMO_ALETHE_UM:?restored v12 checker}" "${PRIMO_SPLIT_REFERENCE:?Z3}" "${PRIMO_SPLIT_SAT:?CaDiCaL}" "${CARCARA:?Carcara}"
logic=lra
if (( SLURM_ARRAY_TASK_ID >= 4 )); then logic=uf; fi
python3.11 scripts/qualify_alethe_fragments.py --solver "$PWD/build-slurm-rel/primo" --um "$PRIMO_ALETHE_UM" \
  --reference "$PRIMO_SPLIT_REFERENCE" --cadical "$PRIMO_SPLIT_SAT" --carcara "$CARCARA" \
  --logic "$logic" --seed "$((202612030 + SLURM_ARRAY_TASK_ID))" --count 250 \
  --out "$PWD/results/alethe-fragments-$SLURM_ARRAY_JOB_ID/shard-$SLURM_ARRAY_TASK_ID"
