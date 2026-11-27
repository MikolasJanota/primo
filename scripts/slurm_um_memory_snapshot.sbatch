#!/usr/bin/env bash
#SBATCH --job-name=primo-um-memory-snapshot
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified workspace}"
: "${UM_PROFILE_WORKFLOW:?frozen snapshot commands}"
: "${UM_PROFILE_CHECKER:?qualified uM checkout}"
: "${UM_PROFILE_CHALLENGE:?matching challenge}"
: "${UM_PROFILE_CERTIFICATE:?validated certificate envelope}"
: "${PRIMO_SAT_SOLVER:?qualified SAT executable}"
export DEBUGINFOD_URLS=
out="$PRIMO_WORKDIR/results/um-memory-snapshot-$SLURM_JOB_ID"
mkdir "$out"
cd "$UM_PROFILE_CHECKER"
git rev-parse HEAD > "$out/checker-git.txt"
sha256sum smt/prove-lia > "$out/producer.sha256"
prlimit --as=5368709120 --cpu=unlimited --fsize=unlimited -- \
  gdb -q -batch -x "$UM_PROFILE_WORKFLOW/scripts/um_memory_snapshot.gdb" --args \
  ./smt/prove-lia "$UM_PROFILE_CHALLENGE" "$UM_PROFILE_CERTIFICATE" - \
  --raw --cadical "$PRIMO_SAT_SOLVER" > "$out/gdb.txt" 2> "$out/gdb.err"
printf '%s\n' "$SLURM_JOB_ID" > "$out/FINISHED"
