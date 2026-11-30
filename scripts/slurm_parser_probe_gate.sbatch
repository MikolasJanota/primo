#!/usr/bin/env bash
#SBATCH --job-name=primo-parser-probe-gate
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=00:45:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?prepared workspace required}"
export PATH="$PWD/.venv-build/bin:$PWD/.venv/bin:$PWD/contrib/local/clang-tools-env/bin:$PWD/contrib/local/bin:$PATH"
export CMAKE_BUILD_PARALLEL_LEVEL=4
OUT=${PRIMO_QUAL_OUT:?fresh output directory required}
REV=${PRIMO_EXPECTED_GIT:?expected native revision required}
STAGE=${PRIMO_QUAL_STAGE:?tests, asan, diagnostic or fuzz required}
mkdir -p "$OUT"
./build-slurm-rel/primo --version | tee "$OUT/version.txt"
grep -Fx "git: $REV" "$OUT/version.txt"
printf '%s\n' "$SLURM_JOB_ID" > "$OUT/slurm-job.txt"
header_flags=
while IFS= read -r include_dir; do
  test -d "$include_dir"
  header_flags="$header_flags -isystem $include_dir"
done < "${PRIMO_CXX_HEADER_MANIFEST:?matching compiler headers required}"
export CXXFLAGS="${CXXFLAGS:-}$header_flags"
case "$STAGE" in
  tests)
    make check -o contrib-required BUILD_DIR=build-slurm-rel > "$OUT/check.log" 2>&1
    python3 tests/parser_probe_smoke.py build-slurm-rel/primo_parser_probe > "$OUT/probe-smoke.log" 2>&1
    ;;
  asan)
    runtime=${PRIMO_ASAN_RUNTIME_DIR:?matching ASan runtime required}
    test -f "$runtime/libasan.so"
    export LD_LIBRARY_PATH="$runtime${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    cmake -S . -B build-asan -DCMAKE_BUILD_TYPE=Debug \
      -DCMAKE_PREFIX_PATH="$PWD/contrib/local" -DPRIMO_SANITIZERS=address \
      -DPRIMO_GIT_REVISION_OVERRIDE="$REV" -DPRIMO_BUILD_PARSER_PROBE=ON \
      -DPRIMO_PARSER_METRICS=OFF "-DCMAKE_EXE_LINKER_FLAGS=-L$runtime" > "$OUT/configure.log" 2>&1
    make asan-test -o contrib-required > "$OUT/asan.log" 2>&1
    ;;
  diagnostic)
    cmake -S . -B build-parser-diag -DCMAKE_BUILD_TYPE=Release \
      -DCMAKE_PREFIX_PATH="$PWD/contrib/local" -DPRIMO_GIT_REVISION_OVERRIDE="$REV" \
      -DPRIMO_BUILD_PARSER_PROBE=ON -DPRIMO_PARSER_METRICS=ON > "$OUT/configure.log" 2>&1
    cmake --build build-parser-diag --target primo_parser_probe primo_smtlib_parser_tests primo_quantifier_frontend_tests -j4 > "$OUT/build.log" 2>&1
    ctest --test-dir build-parser-diag -R '^primo_(smtlib_parser_tests|quantifier_frontend_tests|parser_probe_smoke)$' --output-on-failure > "$OUT/tests.log" 2>&1
    build-parser-diag/primo_parser_probe --version > "$OUT/probe-version.txt"
    ;;
  fuzz)
    python3 scripts/check_smtlib_versions.py --solver build-slurm-rel/primo \
      --ref contrib/local/bin/z3 --source-commit "$REV" --count 1000 \
      --seed 20261129 --timeout 5 --out "$OUT/matrix" > "$OUT/fuzz.log" 2>&1
    ;;
  *) echo "invalid stage: $STAGE" >&2; exit 2 ;;
esac
date -u +%FT%TZ > "$OUT/completed.txt"
