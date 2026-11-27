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
: "${UM_PROFILE_WORKFLOW:?frozen qualification helpers}"
: "${PRIMO_SAT_SOLVER:?qualified CaDiCaL executable}"
out="$PRIMO_WORKDIR/results/um-compaction-tests-$SLURM_JOB_ID"
mkdir "$out"
cd "$MICROMATH_UPDATE_DIR"
test "$(git rev-parse HEAD)" = "$MICROMATH_UPDATE_GIT"
test -z "$(git status --porcelain --untracked-files=no)"
test -f "$CHECKER_UPDATE_BUILD_REPORT/FINISHED"
python3 "$UM_PROFILE_WORKFLOW/scripts/qualify_um_tests.py" prepare \
  --checker "$MICROMATH_UPDATE_DIR" --checker-git "$MICROMATH_UPDATE_GIT" \
  --build-report "$CHECKER_UPDATE_BUILD_REPORT" --cadical "$PRIMO_SAT_SOLVER" \
  --output "$out/qualification.json"
export C_INCLUDE_PATH
C_INCLUDE_PATH=$(cat "$CHECKER_UPDATE_BUILD_REPORT/c-headers.txt")
export DEBUGINFOD_URLS=
git rev-parse HEAD > "$out/checker-git.txt"
prlimit --as=5368709120 --cpu=unlimited --fsize=unlimited -- \
  make -j4 CPPFLAGS="-I. -Isat -I$PRIMO_WORKDIR/contrib/local/include" \
  LDFLAGS="-L$PRIMO_WORKDIR/contrib/local/lib" \
  check-sat check-sat-filters check-lra check-lia build/tests/test-theory \
  build/tests/test-proof-cache \
  > "$out/tests.out" 2> "$out/tests.err"
prlimit --as=5368709120 --cpu=unlimited --fsize=unlimited -- \
  ./build/tests/test-theory > "$out/theory.out" 2> "$out/theory.err"
prlimit --as=5368709120 --cpu=unlimited --fsize=unlimited -- \
  ./build/tests/test-proof-cache > "$out/cache.out" 2> "$out/cache.err"
python3 "$UM_PROFILE_WORKFLOW/scripts/qualify_um_tests.py" check-log --log "$out/tests.out"
sha256sum --check "$CHECKER_UPDATE_BUILD_REPORT/binaries.sha256" > "$out/binary-check.txt"
printf '%s\n' "$SLURM_JOB_ID" > "$out/FINISHED"
