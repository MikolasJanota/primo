#!/usr/bin/env bash
#SBATCH --job-name=primo-native-export-memory
#SBATCH --array=0-3%4
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%A-%a.out
#SBATCH --error=logs/%x-%A-%a.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified native workspace}"
: "${PRIMO_NATIVE_WORKFLOW:?committed replay workflow snapshot}"
: "${PRIMO_EXPECTED_GIT:?candidate revision}"
: "${PRIMO_NATIVE_BASELINE:?frozen baseline binary}"
: "${PRIMO_NATIVE_SAVED:?frozen source snapshot}"
cd "$PRIMO_WORKDIR"
variant_args=()
if [[ ${PRIMO_NATIVE_CANDIDATE_ONLY:-0} == 1 ]]; then
  variant_args+=(--candidate-only)
fi
python3 "$PRIMO_NATIVE_WORKFLOW/scripts/replay_native_export_failures.py" \
  --selection "${PRIMO_NATIVE_SELECTION:-$PRIMO_NATIVE_WORKFLOW/benchmarks/certificate-regressions/native-export-memory-20261114/selection.json}" \
  --index "$SLURM_ARRAY_TASK_ID" --saved "$PRIMO_NATIVE_SAVED" \
  --baseline "$PRIMO_NATIVE_BASELINE" --candidate "$PWD/build-slurm-rel/primo" \
  --candidate-git "$PRIMO_EXPECTED_GIT" \
  "${variant_args[@]}" \
  --out "$PWD/results/native-export-memory-$SLURM_ARRAY_JOB_ID/case-$SLURM_ARRAY_TASK_ID"
