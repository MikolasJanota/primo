#!/usr/bin/env bash
#SBATCH --job-name=primo-broad-export
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=00:30:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
export PYTHONPATH="$PWD/tmp/broad-tools:$PWD/scripts"
python3 "${PRIMO_REPLAY_BRIDGE:-scripts/broad_smtlib_replay.py}" \
  --manifest "${PRIMO_BROAD_CORPUS:?}/manifest.json" --root "$PRIMO_BROAD_CORPUS/inputs" \
  --campaign "${PRIMO_BROAD_OUT:?}" --shards "${PRIMO_BROAD_SHARDS:-64}" \
  --out "${PRIMO_BROAD_REPLAYS:?}"
