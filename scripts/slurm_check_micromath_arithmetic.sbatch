#!/usr/bin/env bash
#SBATCH --job-name=primo-checker-arithmetic-tests
#SBATCH --cpus-per-task=4
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified native workspace}"
: "${CHECKER_DIR:?isolated candidate checker checkout}"
: "${CHECKER_GIT:?pinned candidate revision}"
: "${PRIMO_CXX_HEADER_MANIFEST:?provisioned compiler headers}"
: "${PRIMO_SAT_SOLVER:?pinned CaDiCaL executable}"
out="$PRIMO_WORKDIR/results/checker-arithmetic-tests-$SLURM_JOB_ID"
mkdir "$out"
cd "$CHECKER_DIR"
test "$(git rev-parse HEAD)" = "$CHECKER_GIT"
test -z "$(git status --porcelain --untracked-files=no)"
git rev-parse HEAD > "$out/checker-git.txt"
c_headers=
while IFS= read -r root; do
  if [[ -f "$root/stdio.h" || -f "$root/bits/libc-header-start.h" || -f "$root/stdarg.h" ]]; then
    c_headers="${c_headers:+$c_headers:}$root"
  fi
done < "$PRIMO_CXX_HEADER_MANIFEST"
test -n "$c_headers"
export C_INCLUDE_PATH="$c_headers"
test -x "$PRIMO_SAT_SOLVER"
export PATH="$(dirname "$PRIMO_SAT_SOLVER"):$PATH"
sha256sum "$PRIMO_SAT_SOLVER" > "$out/cadical.sha256"
prlimit --as=5368709120 --cpu=unlimited --fsize=unlimited -- \
  make -j4 CPPFLAGS="-I. -Isat -I$PRIMO_WORKDIR/contrib/local/include" \
  LDFLAGS="-L$PRIMO_WORKDIR/contrib/local/lib" \
  check-lra check-lia > "$out/tests.out" 2> "$out/tests.err"
printf '%s\n' "$SLURM_JOB_ID" > "$out/FINISHED"
