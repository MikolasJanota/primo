#!/usr/bin/env bash
#SBATCH --job-name=primo-parser-candidate-gate
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=00:45:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
for stage in tests asan diagnostic fuzz; do
  export PRIMO_QUAL_STAGE=$stage
  export PRIMO_QUAL_OUT=results/candidate-qualification/$stage
  srun --ntasks=1 --cpu-bind=cores bash scripts/slurm_parser_probe_gate.sbatch
done
