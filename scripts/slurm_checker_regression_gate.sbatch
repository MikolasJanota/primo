#!/usr/bin/env bash
#SBATCH --job-name=primo-checker-regression-gate
#SBATCH --array=0-3%4
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%A-%a.out
#SBATCH --error=logs/%x-%A-%a.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified workspace}"
: "${CHECKER_GATE_WORKFLOW:?frozen replay source and gate selection}"
: "${CHECKER_GATE_ARTIFACTS:?saved arithmetic result root}"
: "${MICROMATH_UPDATE_DIR:?pinned checker checkout}"
: "${MICROMATH_UPDATE_GIT:?pinned checker revision}"
: "${CHECKER_UPDATE_BUILD_REPORT:?qualified checker build report}"
: "${PRIMO_SAT_SOLVER:?pinned LRAT-capable SAT executable}"
cd "$PRIMO_WORKDIR"
python3 "$CHECKER_GATE_WORKFLOW/scripts/replay_checker_update.py" \
  --selection "$CHECKER_GATE_WORKFLOW/benchmarks/checker-regressions/checker-gate-20261126/selection.json" \
  --artifacts "$CHECKER_GATE_ARTIFACTS" --index "$SLURM_ARRAY_TASK_ID" \
  --micromath "$MICROMATH_UPDATE_DIR" --checker-git "$MICROMATH_UPDATE_GIT" \
  --build-report "$CHECKER_UPDATE_BUILD_REPORT" --cadical "$PRIMO_SAT_SOLVER" \
  --profile new \
  --out "$PWD/results/checker-gate-$SLURM_ARRAY_JOB_ID/case-$SLURM_ARRAY_TASK_ID"
