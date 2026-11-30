#!/usr/bin/env bash
#SBATCH --job-name=primo-binding-seeds
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:05:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
export PYTHONPATH="$PWD/scripts${PYTHONPATH:+:$PYTHONPATH}"
python3 "${PRIMO_BINDING_MUTATOR:-scripts/check_binding_seed_mutations.py}" --root "${PRIMO_CORPUS_ROOT:?}" \
  --solver build-slurm-rel/primo --reference contrib/local/bin/z3 \
  --source-commit "${PRIMO_EXPECTED_GIT:?}" --out "${PRIMO_BINDINGS_OUT:?}/seed-mutations"
