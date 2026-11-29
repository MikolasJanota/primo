#!/usr/bin/env bash
# Run one qualification stage against a clean workspace prepared by the helper.
# Connection details, header manifest and output directory are supplied privately.
#SBATCH --job-name=primo-smtlib-version-gate
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=00:45:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err

set -euo pipefail
cd "${PRIMO_WORKDIR:?prepared workspace required}"
OUT=${PRIMO_QUAL_OUT:?fresh artifact directory required}
REV=${PRIMO_EXPECTED_GIT:?expected revision required}
STAGE=${PRIMO_QUAL_STAGE:?tests, asan or fuzz required}
export PATH="$PWD/.venv-build/bin:$PWD/.venv/bin:$PWD/contrib/local/clang-tools-env/bin:$PWD/contrib/local/bin:$PATH"
export CMAKE_BUILD_PARALLEL_LEVEL=4
mkdir -p "$OUT"
./build-slurm-rel/primo --version | tee "$OUT/version.txt"
grep -Fx "git: $REV" "$OUT/version.txt"
date -u +%FT%TZ > "$OUT/started.txt"
printf '%s\n' "${SLURM_JOB_ID:?}" > "$OUT/slurm-job.txt"

header_flags=
while IFS= read -r include_dir; do
  test -d "$include_dir"
  header_flags="$header_flags -isystem $include_dir"
done < "${PRIMO_CXX_HEADER_MANIFEST:?matching compiler headers required}"
export CXXFLAGS="${CXXFLAGS:-}$header_flags"

case "$STAGE" in
  tests)
    # Reuse dependencies already verified by the preparation helper. A fresh
    # archive has no meaningful installer timestamps to compare with old stamps.
    if ! .venv/bin/python -m ruff --version >/dev/null 2>&1; then
      python3 -m venv .venv
      .venv/bin/python -m pip install --no-index "${PRIMO_RUFF_WHEEL:?staged Ruff 0.16.1 wheel required}"
    fi
    make check -o contrib-required BUILD_DIR=build-slurm-rel > "$OUT/check.log" 2>&1
    ;;
  asan)
    asan_link_options=()
    if [[ -n ${PRIMO_ASAN_RUNTIME_DIR:-} ]]; then
      test -f "$PRIMO_ASAN_RUNTIME_DIR/libasan.so"
      asan_link_options+=("-DCMAKE_EXE_LINKER_FLAGS=-L$PRIMO_ASAN_RUNTIME_DIR")
      export LD_LIBRARY_PATH="$PRIMO_ASAN_RUNTIME_DIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    fi
    cmake -S . -B build-asan -DCMAKE_BUILD_TYPE=Debug \
      -DCMAKE_PREFIX_PATH="$PWD/contrib/local" -DPRIMO_SANITIZERS=address \
      -DPRIMO_GIT_REVISION_OVERRIDE="$REV" "${asan_link_options[@]}" > "$OUT/asan-configure.log" 2>&1
    make asan-test -o contrib-required > "$OUT/asan.log" 2>&1
    ;;
  fuzz)
    python3 scripts/check_smtlib_versions.py --solver build-slurm-rel/primo \
      --ref contrib/local/bin/z3 --source-commit "$REV" --count 1000 \
      --seed 20261129 --timeout 5 --out "$OUT/matrix" > "$OUT/fuzz.log" 2>&1
    ;;
  *) echo "unknown qualification stage: $STAGE" >&2; exit 2 ;;
esac
date -u +%FT%TZ > "$OUT/completed.txt"
