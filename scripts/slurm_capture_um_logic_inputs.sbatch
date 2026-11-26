#!/usr/bin/env bash
#SBATCH --job-name=primo-um-logic-capture
#SBATCH --array=0-3%4
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%A-%a.out
#SBATCH --error=logs/%x-%A-%a.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified native workspace}"
: "${UM_PROBE_WORKFLOW:?frozen capture source}"
: "${UM_PROBE_CASES:?saved failing full-sweep results}"
: "${CHECKER_FULL_WORKFLOW:?frozen full-sweep manifest}"
: "${CHECKER_FULL_ARTIFACTS:?saved arithmetic inputs root}"
cases=(3190 96 3165 121)
index=${cases[$SLURM_ARRAY_TASK_ID]}
out="$PRIMO_WORKDIR/results/um-logic-capture-$SLURM_ARRAY_JOB_ID/case-$index"
selection="$CHECKER_FULL_WORKFLOW/benchmarks/checker-regressions/checker-full-20261126"
python3 "$UM_PROBE_WORKFLOW/scripts/capture_um_logic_inputs.py" \
  --selection "$selection/selection.json" --fallback "$selection/fallback.json" \
  --saved "$CHECKER_FULL_ARTIFACTS/full-arithmetic-certificates-365550" \
  --original "$UM_PROBE_CASES/case-$index/summary.json" --index "$index" \
  --solver "$PRIMO_WORKDIR/build-slurm-rel/primo" --out "$out"
