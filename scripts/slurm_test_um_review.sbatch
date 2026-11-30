#!/usr/bin/env bash
#SBATCH --job-name=primo-um-review-regressions
#SBATCH --cpus-per-task=1
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified workspace}"
: "${UM_PROFILE_WORKFLOW:?frozen workflow with targeted Python tests}"
out="$PRIMO_WORKDIR/results/um-review-regressions-$SLURM_JOB_ID"
mkdir "$out"
for module in test_checker_update.py test_um_qualification.py test_um_efficiency.py test_um_retry_selection.py; do
  python3 -m unittest discover -s "$UM_PROFILE_WORKFLOW/tests/python" -p "$module" -v \
    > "$out/$module.out" 2> "$out/$module.err"
done
printf '%s\n' "$SLURM_JOB_ID" > "$out/FINISHED"
