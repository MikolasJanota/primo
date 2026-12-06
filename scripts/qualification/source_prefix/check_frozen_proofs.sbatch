#!/usr/bin/env bash
#SBATCH --job-name=qflra-frozen-kernel
#SBATCH --array=0-19%12
#SBATCH --cpus-per-task=1
#SBATCH --mem=5G
#SBATCH --time=00:20:00
#SBATCH --output=logs/%x-%A-%a.log
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
ulimit -v 4194304
ulimit -f 262144
IFS=: read -r -a receipts <<< "${PRIMO_PROOF_RECEIPTS:?colon-separated result directories}"
python3.11 scripts/qualification/source_prefix/check_frozen_proofs.py \
    "${PRIMO_COHORT:?}" "${PRIMO_CORPUS:?}" "${PRIMO_PREFIX_UM:?}" "${PRIMO_PREFIX_AXIOMS:?}" \
    "results/frozen-kernel-$SLURM_ARRAY_JOB_ID" "${receipts[@]}" --shard "$SLURM_ARRAY_TASK_ID" --shards 20
