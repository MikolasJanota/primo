#!/usr/bin/env bash
#SBATCH --job-name=primo-export-memory-fuzz
#SBATCH --array=0-1%2
#SBATCH --cpus-per-task=1
#SBATCH --mem=5G
#SBATCH --time=01:00:00
#SBATCH --output=logs/%x-%A-%a.out
#SBATCH --error=logs/%x-%A-%a.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified native workspace}"
: "${PRIMO_EXPECTED_GIT:?candidate revision}"
: "${PRIMO_REFERENCE:?trusted Z3 executable}"
: "${PRIMO_SAT_SOLVER:?independent SAT executable}"
cd "$PRIMO_WORKDIR"
grep -Fx "git: $PRIMO_EXPECTED_GIT" <(build-slurm-rel/primo --version)
out="$PWD/fuzz-results/export-memory-$SLURM_ARRAY_JOB_ID/shard-$SLURM_ARRAY_TASK_ID"
mkdir -p "$out"
sha256sum build-slurm-rel/primo "$PRIMO_REFERENCE" "$PRIMO_SAT_SOLVER" > "$out/binaries.sha256"
if [[ $SLURM_ARRAY_TASK_ID == 0 ]]; then
  python3 tests/cnf_export_cli.py --solver "$PWD/build-slurm-rel/primo" \
    --reference "$PRIMO_REFERENCE" --fuzz-count 1000 --seed 202611140 \
    --out "$out/uf"
else
  python3 tests/lra_export_cli.py --solver "$PWD/build-slurm-rel/primo" \
    --reference "$PRIMO_REFERENCE" --sat-solver "$PRIMO_SAT_SOLVER" \
    --count 1000 --seed 202611141 --out "$out/lra"
fi
