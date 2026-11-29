#!/usr/bin/env bash
#SBATCH --job-name=primo-parser-event-version-campaign
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --exclusive
#SBATCH --time=00:30:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
python3 scripts/check_smtlib_versions.py --solver build-slurm-rel/primo \
  --solver-arg=--smtlib-parser=events --ref contrib/local/bin/z3 \
  --source-commit "${PRIMO_EXPECTED_GIT:?}" --count 3000 --seed 2026112903 \
  --timeout 5 --out results/events-campaign-version-matrix-v1
