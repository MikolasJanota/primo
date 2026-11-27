#!/usr/bin/env bash
#SBATCH --job-name=primo-um-storage-checkpoint
#SBATCH --array=0-2%3
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%A-%a.out
#SBATCH --error=logs/%x-%A-%a.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified workspace}"
: "${UM_PROFILE_WORKFLOW:?frozen checkpoint commands}"
: "${UM_COMPACT_BASELINE:?baseline checkout}"
: "${UM_COMPACT_CLAUSE:?clause candidate checkout}"
: "${UM_COMPACT_BOTH:?combined candidate checkout}"
: "${UM_PROFILE_CHALLENGE:?matching challenge}"
: "${UM_PROFILE_CERTIFICATE:?matching witness envelope}"
: "${PRIMO_SAT_SOLVER:?qualified SAT executable}"
variants=("$UM_COMPACT_BASELINE" "$UM_COMPACT_CLAUSE" "$UM_COMPACT_BOTH")
cd "${variants[$SLURM_ARRAY_TASK_ID]}"
out="$PRIMO_WORKDIR/results/um-storage-checkpoint-$SLURM_ARRAY_JOB_ID/variant-$SLURM_ARRAY_TASK_ID"
mkdir -p "$out"
export DEBUGINFOD_URLS=
git rev-parse HEAD > "$out/checker-git.txt"
sha256sum smt/prove-lia > "$out/producer.sha256"
prlimit --as=5368709120 --cpu=unlimited --fsize=unlimited -- \
  gdb -q -batch -x "$UM_PROFILE_WORKFLOW/scripts/um_compaction_checkpoint.gdb" --args \
  ./smt/prove-lia > "$out/gdb.txt" 2> "$out/gdb.err"
printf '%s\n' "$SLURM_JOB_ID" > "$out/FINISHED"
