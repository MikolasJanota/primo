#!/usr/bin/env bash
#SBATCH --job-name=primo-checker-attribution-build
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=00:10:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified native workspace}"
: "${CHECKER_ATTRIBUTION_WORKFLOW:?frozen measurement scripts}"
: "${MICROMATH_ATTRIBUTION_DIR:?isolated detached worktree}"
: "${MICROMATH_UPDATE_GIT:?pinned checker revision}"
: "${PRIMO_CXX_HEADER_MANIFEST:?provisioned compiler headers}"
cd "$MICROMATH_ATTRIBUTION_DIR"
out="$PRIMO_WORKDIR/results/checker-attribution-build-$SLURM_JOB_ID"
mkdir -p "$out"
test "$(git rev-parse HEAD)" = "$MICROMATH_UPDATE_GIT"
test -z "$(git status --porcelain --untracked-files=no)"
git rev-parse HEAD > "$out/revision.txt"
gcc --version > "$out/compiler.txt"
lscpu > "$out/cpu.txt"
export CPLUS_INCLUDE_PATH="$(paste -sd: "$PRIMO_CXX_HEADER_MANIFEST")"
c_headers=
while IFS= read -r root; do
  if [[ -f "$root/stdio.h" || -f "$root/bits/libc-header-start.h" || -f "$root/stdarg.h" ]]; then
    c_headers="${c_headers:+$c_headers:}$root"
  fi
done < "$PRIMO_CXX_HEADER_MANIFEST"
export C_INCLUDE_PATH="$c_headers"
python3 "$CHECKER_ATTRIBUTION_WORKFLOW/scripts/prepare_micromath_attribution.py" "$PWD" --report "$out/patch.json"
sha256sum "$CHECKER_ATTRIBUTION_WORKFLOW/scripts/micromath_attribution_probe.cpp" \
 "$CHECKER_ATTRIBUTION_WORKFLOW/scripts/prepare_micromath_attribution.py" \
 "$PRIMO_CXX_HEADER_MANIFEST" "$PRIMO_WORKDIR/contrib/local/include/gmp.h" \
 "$PRIMO_WORKDIR/contrib/local/lib/libgmp.a" > "$out/dependencies.sha256"
make clean > "$out/clean.out" 2> "$out/clean.err"
for kind in LRA LIA KERNEL; do
  flags=()
  if [[ "$kind" != KERNEL ]]; then flags=(-DMM_TRACE_PRODUCER "-DMM_TRACE_$kind"); fi
  g++ -std=c++20 -O2 -g -Wall -Wextra -Werror -fno-exceptions -fno-rtti -fno-threadsafe-statics \
    -I. -Isat -I"$PRIMO_WORKDIR/contrib/local/include" "${flags[@]}" \
    -c "$CHECKER_ATTRIBUTION_WORKFLOW/scripts/micromath_attribution_probe.cpp" -o "$out/$kind.o" \
    >> "$out/probe-build.out" 2>> "$out/probe-build.err"
done
common=(-Wl,--wrap=linear_polynomial_expression -Wl,--wrap=linear_constant_expression -Wl,--wrap=linear_constant)
for theory in lra lia; do
  upper="${theory^^}"
  wrap=("-Wl,--wrap=${theory}_certificate_read" "-Wl,--wrap=${theory}_prove_conflict")
  if [[ "$theory" == lra ]]; then wrap+=(-Wl,--wrap=rational_expression_positive); else wrap+=(-Wl,--wrap=lia_equal); fi
  make -j4 CPPFLAGS="-I. -Isat -I$PRIMO_WORKDIR/contrib/local/include" \
    LDFLAGS="-L$PRIMO_WORKDIR/contrib/local/lib $out/$upper.o ${common[*]} ${wrap[*]}" \
    "smt/prove-$theory" >> "$out/build.out" 2>> "$out/build.err"
done
make -j4 CPPFLAGS="-I. -Isat -I$PRIMO_WORKDIR/contrib/local/include" \
  LDFLAGS="-L$PRIMO_WORKDIR/contrib/local/lib $out/KERNEL.o" \
  check-solution >> "$out/build.out" 2>> "$out/build.err"
sha256sum smt/prove-lra smt/prove-lia check-solution > "$out/binaries.sha256"
git diff --stat > "$out/patch-stat.txt"
printf '%s\n' "$SLURM_JOB_ID" > "$out/FINISHED"
