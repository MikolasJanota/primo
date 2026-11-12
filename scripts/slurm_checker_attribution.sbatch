#!/usr/bin/env bash
#SBATCH --job-name=primo-checker-attribution
#SBATCH --array=0-2%3
#SBATCH --cpus-per-task=3
#SBATCH --mem=8G
#SBATCH --time=00:20:00
#SBATCH --output=logs/%x-%A-%a.out
#SBATCH --error=logs/%x-%A-%a.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified workspace}"
: "${CHECKER_ATTRIBUTION_WORKFLOW:?frozen scripts}"
: "${CHECKER_ATTRIBUTION_GIT:?source base commit}"
: "${CHECKER_ATTRIBUTION_SELECTION:?saved input manifest}"
: "${CHECKER_ATTRIBUTION_SAVED:?saved input root}"
: "${CHECKER_ATTRIBUTION_TAG:?artifact label}"
: "${MICROMATH_UPDATE_DIR:?qualified checker}"
: "${MICROMATH_UPDATE_GIT:?checker revision}"
: "${CHECKER_UPDATE_BUILD_REPORT:?qualified executable hashes}"
: "${MICROMATH_ATTRIBUTION_DIR:?isolated observation build}"
: "${CHECKER_ATTRIBUTION_BUILD_REPORT:?observation executable hashes}"
: "${CHECKER_TIME_TOOL:?shared-storage GNU time}"
: "${CHECKER_TIME_SHA256:?GNU time hash}"
: "${PRIMO_SAT_SOLVER:?qualified SAT executable}"
cd "$PRIMO_WORKDIR"
test "$(sha256sum "$CHECKER_TIME_TOOL" | cut -d' ' -f1)" = "$CHECKER_TIME_SHA256"
python3 -m unittest discover -s "$CHECKER_ATTRIBUTION_WORKFLOW/tests/python" -p test_checker_attribution.py
python3 "$CHECKER_ATTRIBUTION_WORKFLOW/scripts/checker_attribution.py" \
 --selection "$CHECKER_ATTRIBUTION_SELECTION" --saved "$CHECKER_ATTRIBUTION_SAVED" \
 --checker "$MICROMATH_UPDATE_DIR" --build-report "$CHECKER_UPDATE_BUILD_REPORT" \
 --checker-git "$MICROMATH_UPDATE_GIT" --trace-checker "$MICROMATH_ATTRIBUTION_DIR" \
 --trace-build "$CHECKER_ATTRIBUTION_BUILD_REPORT" --cadical "$PRIMO_SAT_SOLVER" \
 --time-tool "$CHECKER_TIME_TOOL" --workflow-git "$CHECKER_ATTRIBUTION_GIT" \
 --index "$SLURM_ARRAY_TASK_ID" \
 --out "$PWD/results/$CHECKER_ATTRIBUTION_TAG-$SLURM_ARRAY_JOB_ID/case-$SLURM_ARRAY_TASK_ID"
