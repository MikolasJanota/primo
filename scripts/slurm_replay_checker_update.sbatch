#!/usr/bin/env bash
#SBATCH --job-name=primo-checker-update-paired
#SBATCH --array=0-25%8
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%A-%a.out
#SBATCH --error=logs/%x-%A-%a.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified native workspace}"
: "${CHECKER_UPDATE_WORKFLOW:?frozen replay source and selection}"
: "${CHECKER_UPDATE_ARTIFACTS:?saved arithmetic results root}"
: "${CHECKER_OLD_DIR:?preserved old checker}"
: "${CHECKER_NEW_DIR:?isolated new checker}"
: "${CHECKER_OLD_GIT:?old checker revision}"
: "${CHECKER_NEW_GIT:?new checker revision}"
: "${CHECKER_OLD_BUILD:?old build report}"
: "${CHECKER_NEW_BUILD:?new build report}"
: "${PRIMO_SAT_SOLVER:?original LRAT-capable SAT executable}"
cd "$PRIMO_WORKDIR"
if (( SLURM_ARRAY_TASK_ID % 2 == 0 )); then
  profile=old; checker=$CHECKER_OLD_DIR; revision=$CHECKER_OLD_GIT; build=$CHECKER_OLD_BUILD
else
  profile=new; checker=$CHECKER_NEW_DIR; revision=$CHECKER_NEW_GIT; build=$CHECKER_NEW_BUILD
fi
python3 "$CHECKER_UPDATE_WORKFLOW/scripts/replay_checker_update.py" \
  --selection "$CHECKER_UPDATE_WORKFLOW/benchmarks/checker-regressions/checker-update-20261124/selection.json" \
  --artifacts "$CHECKER_UPDATE_ARTIFACTS" --index "$((SLURM_ARRAY_TASK_ID / 2))" \
  --micromath "$checker" --checker-git "$revision" --build-report "$build" \
  --cadical "$PRIMO_SAT_SOLVER" --profile "$profile" \
  --out "$PWD/results/checker-update-$SLURM_ARRAY_JOB_ID/case-$((SLURM_ARRAY_TASK_ID / 2))/$profile"
