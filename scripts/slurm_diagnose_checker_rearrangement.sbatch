#!/usr/bin/env bash
#SBATCH --job-name=primo-checker-uart-diagnostic
#SBATCH --cpus-per-task=4
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified native workspace}"
: "${CHECKER_DIR:?isolated instrumented checker checkout}"
: "${PRIMO_CXX_HEADER_MANIFEST:?provisioned compiler headers}"
: "${CHECKER_CHALLENGE:?saved matching checker challenge}"
: "${CHECKER_CERTIFICATE:?saved native certificate}"
: "${PRIMO_SAT_SOLVER:?pinned SAT executable}"
out="$PRIMO_WORKDIR/results/checker-uart-diagnostic-$SLURM_JOB_ID"
mkdir "$out"
cd "$CHECKER_DIR"
git diff > "$out/diagnostic.patch"
git rev-parse HEAD > "$out/checker-git.txt"
c_headers=
while IFS= read -r root; do
  if [[ -f "$root/stdio.h" || -f "$root/bits/libc-header-start.h" || -f "$root/stdarg.h" ]]; then
    c_headers="${c_headers:+$c_headers:}$root"
  fi
done < "$PRIMO_CXX_HEADER_MANIFEST"
test -n "$c_headers"
export C_INCLUDE_PATH="$c_headers"
make -j4 CPPFLAGS="-I. -Isat -I$PRIMO_WORKDIR/contrib/local/include" \
  LDFLAGS="-L$PRIMO_WORKDIR/contrib/local/lib" \
  smt/prove-lra > "$out/build.out" 2> "$out/build.err"
sha256sum smt/prove-lra > "$out/binary.sha256"
set +e
prlimit --as=5368709120 --cpu=unlimited --fsize=unlimited -- \
  ./smt/prove-lra "$CHECKER_CHALLENGE" "$CHECKER_CERTIFICATE" - \
  --raw --cadical "$PRIMO_SAT_SOLVER" > /dev/null 2> "$out/producer.err"
rc=$?
set -e
printf '%s\n' "$rc" > "$out/producer.exit"
printf '%s\n' "$SLURM_JOB_ID" > "$out/FINISHED"
