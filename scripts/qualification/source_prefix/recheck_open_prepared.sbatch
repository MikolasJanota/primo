#!/bin/bash
#SBATCH --array=0-112%16
#SBATCH --time=00:10:00
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --output=logs/alethe-open-prepared-%A-%a.log
set -eu
cd "${PRIMO_WORKDIR:-$SLURM_SUBMIT_DIR}"
ulimit -v 3145728
exec "${PYTHON:-python3}" scripts/qualification/source_prefix/recheck_open_prepared.py \
    "${PRIMO_CORPUS:?}" "${PRIMO:-$PWD/build-slurm-rel/primo}" "${CADICAL:?}" "${CARCARA:?}" \
    "$PWD/results/alethe-open-prepared-$SLURM_ARRAY_JOB_ID" "$SLURM_ARRAY_TASK_ID"
