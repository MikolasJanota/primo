#!/usr/bin/env bash
#SBATCH --job-name=primo-um-storage-fuzz
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified workspace}"
: "${UM_PROFILE_WORKFLOW:?frozen workflow}"
: "${UM_PROFILE_CHECKER:?pinned checker}"
: "${UM_PROFILE_CHECKER_GIT:?candidate revision}"
: "${UM_PROFILE_BUILD_REPORT:?qualified build including SAT frontends}"
: "${PRIMO_SAT_SOLVER:?qualified reference}"
test "$(git -C "$UM_PROFILE_CHECKER" rev-parse HEAD)" = "$UM_PROFILE_CHECKER_GIT"
test -z "$(git -C "$UM_PROFILE_CHECKER" status --porcelain --untracked-files=no)"
python3 "$UM_PROFILE_WORKFLOW/scripts/fuzz_um_clause_storage.py" \
  --checker "$UM_PROFILE_CHECKER" --cadical "$PRIMO_SAT_SOLVER" \
  --checker-git "$UM_PROFILE_CHECKER_GIT" --build-report "$UM_PROFILE_BUILD_REPORT" \
  --count 1000 --seed 20261127 \
  --out "$PRIMO_WORKDIR/results/um-storage-fuzz-$SLURM_JOB_ID"
