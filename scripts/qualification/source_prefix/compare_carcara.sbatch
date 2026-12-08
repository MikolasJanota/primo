#!/usr/bin/env bash
#SBATCH --job-name=qflra-compare-carcara
#SBATCH --array=0-19%12
#SBATCH --time=00:16:00
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --output=logs/%x-%A-%a.log
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
ulimit -v 3145728
ulimit -f 65536
export PYTHONPATH=$PWD/scripts:$PWD/scripts/qualification/source_prefix
out="results/carcara-comparison-$SLURM_ARRAY_JOB_ID"
python3.11 "${PRIMO_COMPARISON_SCRIPT:-scripts/qualification/source_prefix/compare_carcara.py}" \
  "${PRIMO_PROOF_LEDGER:-docs/evidence/data/qflra-frozen-unsat-proofs.csv}" "${PRIMO_CORPUS:?}" \
  "$PWD/results" "${CARCARA:?}" "${CVC5:?}" "$out" --shard "$SLURM_ARRAY_TASK_ID" --shards 20 "$@"
