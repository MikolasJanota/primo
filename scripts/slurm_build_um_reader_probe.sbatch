#!/usr/bin/env bash
#SBATCH --job-name=primo-um-reader-probe-build
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=00:20:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified workspace}"
: "${UM_READER_CHECKER:?isolated unchanged checker checkout}"
: "${UM_READER_GIT:?pinned checker source}"
: "${UM_READER_WORKFLOW:?frozen diagnostic source}"
: "${PRIMO_CXX_HEADER_MANIFEST:?provisioned compiler headers}"
out="$PRIMO_WORKDIR/results/um-reader-probe-build-$SLURM_JOB_ID"
mkdir "$out"
cd "$UM_READER_CHECKER"
test "$(git rev-parse HEAD)" = "$UM_READER_GIT"
test -z "$(git status --porcelain --untracked-files=no)"
c_headers=
while IFS= read -r root; do
  if [[ -f "$root/stdio.h" || -f "$root/bits/libc-header-start.h" || -f "$root/stdarg.h" ]]; then
    c_headers="${c_headers:+$c_headers:}$root"
  fi
done < "$PRIMO_CXX_HEADER_MANIFEST"
test -n "$c_headers"
export C_INCLUDE_PATH="$c_headers"
git rev-parse HEAD > "$out/revision.txt"
gcc --version > "$out/compiler.txt"
lscpu > "$out/cpu.txt"
gcc -O2 -g -Wall -Wextra -Werror -c "$UM_READER_WORKFLOW/scripts/um_lrat_reader_probe.c" \
  -o "$out/reader-probe.o" > "$out/hook-build.out" 2> "$out/hook-build.err"
make -j4 CPPFLAGS="-I. -Isat -I$PRIMO_WORKDIR/contrib/local/include" \
  LDFLAGS="-L$PRIMO_WORKDIR/contrib/local/lib $out/reader-probe.o -Wl,--wrap=getline -Wl,--wrap=reallocarray" \
  build-axioms smt/build-lra-challenge smt/build-lia-challenge \
  smt/prove-lra smt/prove-lia check-solution sat/build-challenge sat/prove-lrat \
  > "$out/build.out" 2> "$out/build.err"
sha256sum build-axioms smt/build-lra-challenge smt/build-lia-challenge smt/prove-lra \
  smt/prove-lia check-solution sat/build-challenge sat/prove-lrat > "$out/binaries.sha256"
sha256sum "$UM_READER_WORKFLOW/scripts/um_lrat_reader_probe.c" "$out/reader-probe.o" \
  > "$out/probe.sha256"
printf '%s\n' "$SLURM_JOB_ID" > "$out/FINISHED"
