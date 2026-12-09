#!/bin/bash
#SBATCH --array=0-39%12
#SBATCH --cpus-per-task=1
#SBATCH --time=00:28:00
#SBATCH --mem=4G
#SBATCH --output=logs/alethe-sweep-%A-%a.log
set -eu
cd "${PRIMO_WORKDIR:-$SLURM_SUBMIT_DIR}"
ulimit -v 3145728
ulimit -f 65536
export PRIMO_SHARDS=40
exec "${PYTHON:-python3}" scripts/qualification/source_prefix/sweep_complete_alethe.py \
    "${PRIMO_CORPUS:?}" "${PRIMO_ARCHIVE:-$PWD/results}" "${PRIMO:-$PWD/build-slurm-rel/primo}" \
    "${CADICAL:?}" "${CARCARA:?}" "${CVC5:?}" "$PWD/results/alethe-sweep-$SLURM_ARRAY_JOB_ID" "$@"
