#!/usr/bin/env bash
#SBATCH --job-name=primo-um-selected-replay
#SBATCH --array=0-3%4
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%A-%a.out
#SBATCH --error=logs/%x-%A-%a.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified workspace}"
: "${UM_PROFILE_WORKFLOW:?frozen replay workflow}"
: "${UM_REPLAY_SELECTION:?saved proof-pair selection}"
: "${UM_REPLAY_ARTIFACTS:?saved arithmetic artifact root}"
: "${UM_PROFILE_CHECKER:?qualified checker checkout}"
: "${UM_PROFILE_CHECKER_GIT:?pinned checker revision}"
: "${UM_PROFILE_BUILD_REPORT:?qualified build receipt}"
: "${PRIMO_SAT_SOLVER:?qualified SAT executable}"
while IFS= read -r option; do unset "$option"; done < <(compgen -v MICROMATH_ || true)
out="$PRIMO_WORKDIR/results/um-selected-replay-$SLURM_ARRAY_JOB_ID/case-$SLURM_ARRAY_TASK_ID"
python3 "$UM_PROFILE_WORKFLOW/scripts/replay_checker_update.py" \
  --selection "$UM_REPLAY_SELECTION" --artifacts "$UM_REPLAY_ARTIFACTS" \
  --index "$SLURM_ARRAY_TASK_ID" --micromath "$UM_PROFILE_CHECKER" \
  --checker-git "$UM_PROFILE_CHECKER_GIT" --build-report "$UM_PROFILE_BUILD_REPORT" \
  --cadical "$PRIMO_SAT_SOLVER" --profile "${UM_REPLAY_PROFILE:-new}" --out "$out"
python3 - "$out/summary.json" <<'PY'
import json
import sys
with open(sys.argv[1]) as stream:
    result = json.load(stream)
assert result.get("finished"), "replay did not produce a terminal receipt"
assert result.get("native_solver_rerun") is False, "saved replay unexpectedly reran native solver"
PY
