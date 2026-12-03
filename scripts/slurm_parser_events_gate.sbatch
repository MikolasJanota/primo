#!/usr/bin/env bash
#SBATCH --job-name=primo-parser-events-gate
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --exclusive
#SBATCH --time=00:45:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?prepared event-prototype workspace required}"
export PATH="$PWD/.venv-build/bin:$PWD/.venv/bin:$PWD/contrib/local/clang-tools-env/bin:$PWD/contrib/local/bin:$PATH"
out=${PRIMO_EVENTS_OUT:?fresh qualification directory required}
test ! -e "$out"
mkdir -p "$out"
sha256sum build-slurm-rel/primo build-slurm-rel/primo_parser_probe > "$out/binaries-before.sha256"
for stage in tests asan diagnostic; do
  export PRIMO_QUAL_STAGE=$stage
  export PRIMO_QUAL_OUT="$out/$stage"
  srun --ntasks=1 --cpu-bind=cores bash scripts/slurm_parser_probe_gate.sbatch
done
srun --ntasks=1 --cpu-bind=cores python3 tests/smtlib_versions.py \
  build-slurm-rel/primo --smtlib-parser=events > "$out/events-cli.log" 2>&1
runtime=${PRIMO_ASAN_RUNTIME_DIR:?matching ASan runtime required}
export LD_LIBRARY_PATH="$runtime${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
srun --ntasks=1 --cpu-bind=cores python3 tests/smtlib_versions.py \
  build-asan/primo --smtlib-parser=events > "$out/events-cli-asan.log" 2>&1
srun --ntasks=1 --cpu-bind=cores cmake --build build-parser-diag \
  --target primo_smt_session_tests -j4 > "$out/diagnostic/session-build.log" 2>&1
srun --ntasks=1 --cpu-bind=cores ctest --test-dir build-parser-diag \
  -R '^primo_smt_session_tests$' --output-on-failure > "$out/diagnostic/session-tests.log" 2>&1
srun --ntasks=1 --cpu-bind=cores python3 scripts/check_smtlib_versions.py \
  --solver build-slurm-rel/primo --solver-arg=--smtlib-parser=events \
  --ref contrib/local/bin/z3 --source-commit "${PRIMO_EXPECTED_GIT:?}" \
  --count 1000 --seed "${PRIMO_EVENTS_FUZZ_SEED:-2026112901}" --timeout 5 \
  --out "$out/fuzz-matrix" > "$out/fuzz.log" 2>&1
sha256sum build-slurm-rel/primo build-slurm-rel/primo_parser_probe > "$out/binaries-after.sha256"
cmp "$out/binaries-before.sha256" "$out/binaries-after.sha256"
date -u +%FT%TZ > "$out/completed.txt"
