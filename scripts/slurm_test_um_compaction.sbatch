#!/usr/bin/env bash
#SBATCH --job-name=primo-um-compaction-tests
#SBATCH --cpus-per-task=4
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified workspace}"
: "${MICROMATH_UPDATE_DIR:?isolated checker candidate}"
: "${MICROMATH_UPDATE_GIT:?pinned candidate revision}"
: "${CHECKER_UPDATE_BUILD_REPORT:?qualified candidate build}"
out="$PRIMO_WORKDIR/results/um-compaction-tests-$SLURM_JOB_ID"
mkdir "$out"
cd "$MICROMATH_UPDATE_DIR"
test "$(git rev-parse HEAD)" = "$MICROMATH_UPDATE_GIT"
test -z "$(git status --porcelain --untracked-files=no)"
test -f "$CHECKER_UPDATE_BUILD_REPORT/FINISHED"
sha256sum --check "$CHECKER_UPDATE_BUILD_REPORT/binaries.sha256" > "$out/binary-check.txt"
export C_INCLUDE_PATH
C_INCLUDE_PATH=$(cat "$CHECKER_UPDATE_BUILD_REPORT/c-headers.txt")
export DEBUGINFOD_URLS=
git rev-parse HEAD > "$out/checker-git.txt"
prlimit --as=5368709120 --cpu=unlimited --fsize=unlimited -- \
  make -j4 CPPFLAGS="-I. -Isat -I$PRIMO_WORKDIR/contrib/local/include" \
  LDFLAGS="-L$PRIMO_WORKDIR/contrib/local/lib" \
  check-sat check-sat-filters check-lra check-lia build/tests/test-theory \
  > "$out/tests.out" 2> "$out/tests.err"
prlimit --as=5368709120 --cpu=unlimited --fsize=unlimited -- \
  ./build/tests/test-theory > "$out/theory.out" 2> "$out/theory.err"
printf '%s\n' "$SLURM_JOB_ID" > "$out/FINISHED"
