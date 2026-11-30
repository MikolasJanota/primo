#!/usr/bin/env bash
#SBATCH --job-name=primo-um-sharing-compare
#SBATCH --array=0-3%4
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%A-%a.out
#SBATCH --error=logs/%x-%A-%a.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified workspace}"
: "${UM_PROFILE_WORKFLOW:?frozen replay workflow}"
: "${UM_EFF_ARTIFACTS:?saved arithmetic inputs}"
: "${UM_SHARE_BASELINE:?qualified baseline checkout}"
: "${UM_SHARE_BASELINE_GIT:?pinned baseline}"
: "${UM_SHARE_BASELINE_BUILD:?baseline build receipt}"
: "${UM_SHARE_CANDIDATE:?qualified candidate checkout}"
: "${UM_SHARE_CANDIDATE_GIT:?pinned candidate}"
: "${UM_SHARE_CANDIDATE_BUILD:?candidate build receipt}"
: "${PRIMO_SAT_SOLVER:?qualified SAT executable}"
while IFS= read -r option; do unset "$option"; done < <(compgen -v MICROMATH_ || true)
names=(baseline "${UM_REPLAY_CANDIDATE_NAME:-handles}")
checkers=("$UM_SHARE_BASELINE" "$UM_SHARE_CANDIDATE")
revisions=("$UM_SHARE_BASELINE_GIT" "$UM_SHARE_CANDIDATE_GIT")
builds=("$UM_SHARE_BASELINE_BUILD" "$UM_SHARE_CANDIDATE_BUILD")
selection=${UM_REPLAY_SELECTION:-$UM_PROFILE_WORKFLOW/benchmarks/checker-regressions/um-efficiency-review-20261127/selection.json}
repetitions=${UM_REPLAY_REPETITIONS:-3}
[[ "$repetitions" =~ ^[1-9][0-9]*$ ]]
out="$PRIMO_WORKDIR/results/${UM_REPLAY_RUN_NAME:-um-sharing-compare}-$SLURM_ARRAY_JOB_ID/case-$SLURM_ARRAY_TASK_ID"
mkdir -p "$out"
for ((repetition=0;repetition<repetitions;repetition++)); do
  for offset in 0 1; do
    variant=$(((SLURM_ARRAY_TASK_ID + repetition + offset) % 2))
    destination="$out/repeat-$repetition-${names[$variant]}"
    python3 "$UM_PROFILE_WORKFLOW/scripts/replay_checker_update.py" \
      --selection "$selection" \
      --artifacts "$UM_EFF_ARTIFACTS" --index "$SLURM_ARRAY_TASK_ID" \
      --micromath "${checkers[$variant]}" --checker-git "${revisions[$variant]}" \
      --build-report "${builds[$variant]}" --cadical "$PRIMO_SAT_SOLVER" \
      --profile new --out "$destination"
    python3 - "$destination/summary.json" <<'PY'
import json
import sys
with open(sys.argv[1]) as stream:
    result = json.load(stream)
assert result.get("finished") and result.get("status") == "verified", result.get("status")
PY
  done
done
printf '%s\n' "$SLURM_JOB_ID" > "$out/FINISHED"
