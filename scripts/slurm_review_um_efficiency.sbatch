#!/usr/bin/env bash
#SBATCH --job-name=primo-um-efficiency-review
#SBATCH --array=0-3%4
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%A-%a.out
#SBATCH --error=logs/%x-%A-%a.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified workspace}"
: "${UM_EFF_WORKFLOW:?frozen workflow and four-case selection}"
: "${UM_EFF_ARTIFACTS:?saved arithmetic artifacts}"
: "${UM_EFF_BASELINE_DIR:?qualified baseline checkout}"
: "${UM_EFF_BASELINE_BUILD:?baseline build receipt}"
: "${UM_EFF_CLAUSE_DIR:?qualified clause-only checkout}"
: "${UM_EFF_CLAUSE_BUILD:?clause-only build receipt}"
: "${UM_EFF_BOTH_DIR:?qualified combined checkout}"
: "${UM_EFF_BOTH_BUILD:?combined build receipt}"
: "${PRIMO_SAT_SOLVER:?qualified SAT executable}"
# Keep proof/backend settings identical for every variant.
while IFS= read -r option; do unset "$option"; done < <(compgen -v MICROMATH_ || true)
names=(baseline clause both)
checkers=("$UM_EFF_BASELINE_DIR" "$UM_EFF_CLAUSE_DIR" "$UM_EFF_BOTH_DIR")
builds=("$UM_EFF_BASELINE_BUILD" "$UM_EFF_CLAUSE_BUILD" "$UM_EFF_BOTH_BUILD")
revisions=(35d18f040b58fab5a2f42be9efe7b9224b895e8d \
  18eea53e5b30c0d0c8b26d57231cabb84a29483e 2c9e59b6688466e1399509a5997a5a26195db59c)
out="$PRIMO_WORKDIR/results/um-efficiency-review-$SLURM_ARRAY_JOB_ID/case-$SLURM_ARRAY_TASK_ID"
mkdir -p "$out"
for repetition in 0 1 2; do
  for offset in 0 1 2; do
    variant=$(((SLURM_ARRAY_TASK_ID + repetition + offset) % 3))
    destination="$out/repeat-$repetition-${names[$variant]}"
    python3 "$UM_EFF_WORKFLOW/scripts/replay_checker_update.py" \
      --selection "$UM_EFF_WORKFLOW/benchmarks/checker-regressions/um-efficiency-review-20261127/selection.json" \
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
