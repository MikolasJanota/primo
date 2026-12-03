#!/usr/bin/env bash
#SBATCH --job-name=primo-lia-split-fuzz
#SBATCH --array=0-3%4
#SBATCH --cpus-per-task=1
#SBATCH --mem=5G
#SBATCH --time=00:30:00
#SBATCH --output=logs/%x-%A-%a.out
#SBATCH --error=logs/%x-%A-%a.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified split reconstruction workspace}"
: "${PRIMO_EXPECTED_GIT:?qualified native/workflow revision}"
: "${PRIMO_SPLIT_REFERENCE:?trusted Z3 executable}"
: "${PRIMO_SPLIT_SAT:?qualified SAT executable}"
cd "$PRIMO_WORKDIR"
build-slurm-rel/primo --version
grep -Fx "git: $PRIMO_EXPECTED_GIT" <(build-slurm-rel/primo --version)
checker=()
if [[ -n "${PRIMO_ALETHE_UM:-}" ]]; then checker=(--alethe-um "$PRIMO_ALETHE_UM"); fi
python3 scripts/fuzz_lia_split_certificates.py "${checker[@]}" \
  --solver "$PWD/build-slurm-rel/primo" --z3 "$PRIMO_SPLIT_REFERENCE" \
  --cadical "$PRIMO_SPLIT_SAT" --git "$PRIMO_EXPECTED_GIT" \
  --seed "$((202611130 + SLURM_ARRAY_TASK_ID))" --count 250 --timeout 15 \
  --out "$PWD/fuzz-results/lia-split-$SLURM_ARRAY_JOB_ID/shard-$SLURM_ARRAY_TASK_ID"
