#!/usr/bin/env bash
#SBATCH --job-name=primo-um-massif-qualification
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=00:10:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified workspace}"
: "${UM_PROFILE_CHECKER:?qualified uM checkout}"
out="$PRIMO_WORKDIR/results/um-massif-qualification-$SLURM_JOB_ID"
mkdir "$out"
# Installed debug information is sufficient; avoid network symbol lookups.
export DEBUGINFOD_URLS=
valgrind --version > "$out/version.txt"
set +e
prlimit --as=5368709120 --cpu=unlimited --fsize=unlimited -- \
  valgrind --tool=massif --time-unit=ms --depth=20 \
  --massif-out-file="$out/true.massif" --log-file="$out/true.valgrind" \
  /bin/true > "$out/true.out" 2> "$out/true.err"
printf '%s\n' "$?" > "$out/true.exit"
prlimit --as=5368709120 --cpu=unlimited --fsize=unlimited -- \
  valgrind --tool=massif --time-unit=ms --depth=20 \
  --massif-out-file="$out/help.massif" --log-file="$out/help.valgrind" \
  "$UM_PROFILE_CHECKER/smt/prove-lia" --help > "$out/help.out" 2> "$out/help.err"
printf '%s\n' "$?" > "$out/help.exit"
set -e
test "$(cat "$out/true.exit")" -eq 0
test "$(cat "$out/help.exit")" -eq 0
printf '%s\n' "$SLURM_JOB_ID" > "$out/FINISHED"
