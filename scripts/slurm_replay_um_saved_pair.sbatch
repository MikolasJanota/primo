#!/usr/bin/env bash
#SBATCH --job-name=primo-um-saved-pair
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified workspace}"
: "${UM_PROFILE_WORKFLOW:?frozen replay workflow}"
: "${UM_PROFILE_CHECKER:?qualified uM candidate}"
: "${UM_PROFILE_CHECKER_GIT:?pinned candidate revision}"
: "${UM_PROFILE_BUILD_REPORT:?qualified build receipt}"
: "${UM_PROFILE_CHALLENGE:?saved challenge}"
: "${UM_PROFILE_CERTIFICATE:?saved matching witness envelope}"
: "${PRIMO_SAT_SOLVER:?qualified SAT executable}"
python3 "$UM_PROFILE_WORKFLOW/scripts/replay_um_saved_pair.py" \
  --checker "$UM_PROFILE_CHECKER" --checker-git "$UM_PROFILE_CHECKER_GIT" \
  --build-report "$UM_PROFILE_BUILD_REPORT" --challenge "$UM_PROFILE_CHALLENGE" \
  --certificate "$UM_PROFILE_CERTIFICATE" --cadical "$PRIMO_SAT_SOLVER" \
  --logic "${UM_PROFILE_LOGIC:-lia}" \
  --out "$PRIMO_WORKDIR/results/um-saved-pair-$SLURM_JOB_ID"
