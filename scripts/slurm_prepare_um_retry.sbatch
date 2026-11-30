#!/usr/bin/env bash
#SBATCH --job-name=primo-um-retry-inputs
#SBATCH --array=0-38%16
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified workspace}"
: "${UM_PROFILE_WORKFLOW:?frozen workflow}"
: "${UM_REPLAY_SELECTION:?draft saved-pair selection}"
: "${UM_REPLAY_ARTIFACTS:?saved arithmetic outputs}"
out="$PRIMO_WORKDIR/results/um-retry-inputs-$SLURM_ARRAY_JOB_ID/case-$SLURM_ARRAY_TASK_ID"
mkdir -p "$out"
python3 -m unittest discover -s "$UM_PROFILE_WORKFLOW/tests/python" \
  -p test_um_retry_selection.py -v > "$out/tests.out" 2> "$out/tests.err"
prlimit --as=5368709120 --cpu=unlimited --fsize=unlimited -- \
  python3 "$UM_PROFILE_WORKFLOW/scripts/prepare_um_retry_selection.py" \
  --selection "$UM_REPLAY_SELECTION" --artifacts "$UM_REPLAY_ARTIFACTS" \
  --index "$SLURM_ARRAY_TASK_ID" \
  --derived-prefix "um-coverage-prepared-$SLURM_ARRAY_JOB_ID/case-$SLURM_ARRAY_TASK_ID" \
  --out "$out/selection.json"
printf '%s\n' "$SLURM_JOB_ID" > "$out/FINISHED"
