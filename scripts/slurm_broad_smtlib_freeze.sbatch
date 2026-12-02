#!/usr/bin/env bash
#SBATCH --job-name=primo-broad-freeze
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:45:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
export PYTHONPATH="$PWD/scripts"
python3 "${PRIMO_CENSUS_SCRIPT:-scripts/broad_smtlib_census.py}" freeze \
  --catalog benchmarks/parser-performance-2025.json --archives "${PRIMO_ARCHIVE_ROOT:?}" \
  --out "${PRIMO_BROAD_CORPUS:?}"
