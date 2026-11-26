#!/usr/bin/env bash
#SBATCH --job-name=primo-um-allocation-probe-build
#SBATCH --cpus-per-task=4
#SBATCH --mem=5G
#SBATCH --time=00:20:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified native workspace}"
: "${UM_PROBE_DIR:?isolated checker checkout}"
: "${UM_PROBE_WORKFLOW:?frozen diagnostic source}"
: "${PRIMO_CXX_HEADER_MANIFEST:?provisioned compiler headers}"
out="$PRIMO_WORKDIR/results/um-allocation-probe-build-$SLURM_JOB_ID"
mkdir "$out"
cd "$UM_PROBE_DIR"
git rev-parse HEAD > "$out/checker-git.txt"
test -z "$(git status --porcelain --untracked-files=no)"
c_headers=
while IFS= read -r root; do
  if [[ -f "$root/stdio.h" || -f "$root/bits/libc-header-start.h" || -f "$root/stdarg.h" ]]; then
    c_headers="${c_headers:+$c_headers:}$root"
  fi
done < "$PRIMO_CXX_HEADER_MANIFEST"
test -n "$c_headers"
export C_INCLUDE_PATH="$c_headers"
gcc -O2 -g -Wall -Wextra -c "$UM_PROBE_WORKFLOW/scripts/um_allocation_probe.c" \
  -o allocation-probe.o > "$out/hook-build.out" 2> "$out/hook-build.err"
make -j4 CPPFLAGS="-I. -Isat -I$PRIMO_WORKDIR/contrib/local/include" \
  LDFLAGS="-L$PRIMO_WORKDIR/contrib/local/lib $PWD/allocation-probe.o -Wl,--wrap=reallocarray" \
  smt/prove-lia > "$out/build.out" 2> "$out/build.err"
sha256sum smt/prove-lia allocation-probe.o \
  "$UM_PROBE_WORKFLOW/scripts/um_allocation_probe.c" > "$out/binaries.sha256"
printf '%s\n' "$SLURM_JOB_ID" > "$out/FINISHED"
