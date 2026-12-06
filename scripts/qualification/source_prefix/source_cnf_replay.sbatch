#!/usr/bin/env bash
#SBATCH --job-name=qflra-source-cnf-residuals
#SBATCH --array=0-19%12
#SBATCH --cpus-per-task=1
#SBATCH --mem=5G
#SBATCH --time=00:26:00
#SBATCH --output=logs/%x-%A-%a.log
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
ulimit -v 4194304
ulimit -f 262144
: "${PRIMO_FROZEN_PROOFS:?set to the prior frozen run directory containing proof/}"
python3.11 scripts/qualification/source_prefix/source_cnf_replay.py --mode "${PRIMO_SOURCE_CNF_MODE:-raw}"
