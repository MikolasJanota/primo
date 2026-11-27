#!/usr/bin/env bash
#SBATCH --job-name=primo-um-compaction-asan
#SBATCH --cpus-per-task=4
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified workspace}"
: "${MICROMATH_UPDATE_DIR:?isolated sanitizer worktree}"
: "${MICROMATH_UPDATE_GIT:?pinned candidate revision}"
: "${CHECKER_UPDATE_BUILD_REPORT:?release build receipt for headers}"
: "${UM_SANITIZER_LIBDIR:?private ASan/UBSan runtime directory}"
out="$PRIMO_WORKDIR/results/um-compaction-asan-$SLURM_JOB_ID"
mkdir "$out"
cd "$MICROMATH_UPDATE_DIR"
test "$(git rev-parse HEAD)" = "$MICROMATH_UPDATE_GIT"
test -z "$(git status --porcelain --untracked-files=no)"
git rev-parse HEAD > "$out/checker-git.txt"
export C_INCLUDE_PATH
C_INCLUDE_PATH=$(cat "$CHECKER_UPDATE_BUILD_REPORT/c-headers.txt")
export ASAN_OPTIONS=detect_leaks=0:abort_on_error=1
export UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1
export LD_LIBRARY_PATH="$UM_SANITIZER_LIBDIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
# ASan's shadow mapping requires a large virtual address space; the task still
# requests 5GiB. Release replay/address-space comparisons use separate builds.
make -j4 CFLAGS="-O1 -g -Wall -Wextra -fsanitize=address,undefined -fno-omit-frame-pointer -fno-pie" \
  CPPFLAGS="-I. -Isat -I$PRIMO_WORKDIR/contrib/local/include" \
  LDFLAGS="-L$PRIMO_WORKDIR/contrib/local/lib -L$UM_SANITIZER_LIBDIR -fsanitize=address,undefined -no-pie" \
  build/tests/test-theory build/tests/sat/test-lrat-plan build/tests/test-proof-cache \
  > "$out/build.out" 2> "$out/build.err"
./build/tests/test-theory > "$out/theory.out" 2> "$out/theory.err"
./build/tests/sat/test-lrat-plan > "$out/lrat.out" 2> "$out/lrat.err"
./build/tests/test-proof-cache > "$out/cache.out" 2> "$out/cache.err"
printf '%s\n' "$SLURM_JOB_ID" > "$out/FINISHED"
