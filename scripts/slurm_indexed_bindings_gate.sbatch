#!/usr/bin/env bash
# Correctness before paired timing; all native execution stays in SLURM.
#SBATCH --job-name=primo-bindings-gate
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=00:30:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
export PATH="$PWD/.venv-build/bin:$PWD/.venv/bin:$PWD/contrib/local/clang-tools-env/bin:$PATH"
for stage in tests asan diagnostic fuzz; do
  export PRIMO_QUAL_STAGE=$stage
  export PRIMO_QUAL_OUT="${PRIMO_BINDINGS_OUT:?}/$stage"
  srun --ntasks=1 --cpu-bind=cores bash scripts/slurm_parser_probe_gate.sbatch
done
