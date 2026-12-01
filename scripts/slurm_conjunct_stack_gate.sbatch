#!/usr/bin/env bash
# Qualify stack-safe conjunction scans without running solver batches locally.
#SBATCH --job-name=primo-conjunct-stack-gate
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:40:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
export PATH="$PWD/.venv-build/bin:$PWD/.venv/bin:$PWD/contrib/local/clang-tools-env/bin:$PWD/contrib/local/bin:$PATH"
export CMAKE_BUILD_PARALLEL_LEVEL=4
out=${PRIMO_STACK_OUT:?}
stage=${PRIMO_STACK_STAGE:?tests, asan, replay, fuzz or static}
revision=${PRIMO_EXPECTED_GIT:?}
mkdir -p "$out/$stage"
./build-slurm-rel/primo --version | tee "$out/$stage/version.txt"
grep -Fx "git: $revision" "$out/$stage/version.txt"
printf '%s\n' "$SLURM_JOB_ID" > "$out/$stage/slurm-job.txt"
sha256sum build-slurm-rel/primo src/smt/preprocessing.cpp tests/unit/preprocessing_tests.cpp \
  > "$out/$stage/identities.txt"
header_flags=
while IFS= read -r include_dir; do
  test -d "$include_dir"
  header_flags="$header_flags -isystem $include_dir"
done < "${PRIMO_CXX_HEADER_MANIFEST:?}"
export CXXFLAGS="${CXXFLAGS:-}$header_flags"
case "$stage" in
  tests)
    make check -o contrib-required BUILD_DIR=build-slurm-rel > "$out/tests/check.log" 2>&1
    ;;
  asan)
    runtime=${PRIMO_ASAN_RUNTIME_DIR:?}
    export LD_LIBRARY_PATH="$runtime${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    cmake -S . -B build-asan -DCMAKE_BUILD_TYPE=Debug \
      -DCMAKE_PREFIX_PATH="$PWD/contrib/local" -DPRIMO_SANITIZERS=address \
      -DPRIMO_GIT_REVISION_OVERRIDE="$revision" "-DCMAKE_EXE_LINKER_FLAGS=-L$runtime" \
      > "$out/asan/configure.log" 2>&1
    make asan-test -o contrib-required > "$out/asan/asan.log" 2>&1
    ;;
  replay)
    input=${PRIMO_STACK_INPUT:?original crashing input}
    sha256sum "$input" > "$out/replay/input.sha256"
    # Diagnostic runs have longer limits than the stopped 30-second census.
    # Each process is serial and separately recorded; no timing claim follows.
    set +e
    (
      ulimit -v 8388608
      time timeout --kill-after=10 120 build-slurm-rel/primo --quiet "$input"
    ) > "$out/replay/fixed-release.txt" 2>&1
    printf '%s\n' "$?" > "$out/replay/fixed-release.exit"
    (
      export DEBUGINFOD_URLS=
      ulimit -v 8388608
      timeout --signal=INT --kill-after=10 120 gdb -q -batch \
        -iex 'set debuginfod enabled off' -ex 'set pagination off' \
        -ex 'set print frame-arguments none' -ex run -ex 'bt 40' \
        --args "${PRIMO_BASELINE_BIN:?}" --quiet "$input"
    ) > "$out/replay/baseline-gdb.txt" 2>&1
    printf '%s\n' "$?" > "$out/replay/baseline-gdb.exit"
    runtime=${PRIMO_ASAN_RUNTIME_DIR:?}
    (
      export LD_LIBRARY_PATH="$runtime${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
      time timeout --kill-after=10 180 \
        env ASAN_OPTIONS=detect_leaks=0:abort_on_error=1 build-asan/primo --quiet "$input"
    ) > "$out/replay/fixed-asan.txt" 2>&1
    printf '%s\n' "$?" > "$out/replay/fixed-asan.exit"
    set -e
    ;;
  fuzz)
    for logic in QF_UF QF_LIA QF_LRA; do
      python3 scripts/fuzz_external.py --fuzzer fuzzsmt \
        --solver './build-slurm-rel/primo --quiet --check-model' --refs z3 --logic "$logic" \
        --count 1000 --seed 20261201 --timeout 5 \
        --fuzzer-args '-ms 1 -Ms 4 -mv 1 -Mv 6 -mf 1 -mp 1 -ma 1 -Ma 4' \
        --out "$out/fuzz/$logic" > "$out/fuzz/$logic.log" 2>&1
    done
    python3 - "$out/fuzz" <<'PYCODE'
import csv
import json
import os
import sys
from collections import Counter
from pathlib import Path
out = Path(sys.argv[1])
summary = {'commit': os.environ['PRIMO_EXPECTED_GIT'],
           'slurm_job': os.environ['SLURM_JOB_ID'], 'seed': 20261201,
           'count_per_logic': 1000, 'timeout_seconds': 5,
           'solver': './build-slurm-rel/primo --quiet --check-model',
           'reference': 'z3', 'logics': {}}
for logic in ('QF_UF', 'QF_LIA', 'QF_LRA'):
    with (out / logic / 'summary.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    counts = dict(Counter(row['outcome'] for row in rows))
    summary['logics'][logic] = counts
    assert len(rows) == 1000 and set(counts) <= {'PASS', 'UNKNOWN_INVOLVED', 'TIMEOUT'}, counts
(out / 'gate-summary.json').write_text(json.dumps(summary, indent=2) + '\n')
PYCODE
    ;;
  static)
    python3 - "$out/static" <<'PYCODE'
import concurrent.futures
import json
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, 'scripts')
import prepare_static_analysis as prepare
root = Path.cwd()
out = Path(sys.argv[1])
tracked = (root / 'tmp/tracked-files.txt').read_text().splitlines()
expected = [root / name for name in tracked
            if name.endswith(('.cpp', '.hpp', '.h'))
            and name.startswith(('src/', 'tests/', 'docs/examples/'))]
prepare.tracked_sources = lambda repo: sorted(path.resolve() for path in expected)
prepare.prepare(root, root / 'build-slurm-rel', out / 'database')
sources = sorted(str(path.relative_to(root)) for path in expected if path.suffix == '.cpp')
(out / 'tool-version.txt').write_text(subprocess.check_output(['clang-tidy', '--version'], text=True))
def scan(item):
    index, source, mode = item
    command = ['clang-tidy', '-p', str(out / 'database')]
    if mode == 'includes':
        command += ['-checks=-*,clang-diagnostic-*,misc-include-cleaner']
    command += ['--extra-arg=-UNDEBUG', source]
    log = out / f'{mode}-{index:03d}.log'
    with log.open('w') as stream:
        try:
            code = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT,
                                  timeout=600, check=False).returncode
        except subprocess.TimeoutExpired:
            code = 124
    return {'file': source, 'mode': mode, 'exit': code, 'log': log.name}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    rows = list(pool.map(scan, [(i, source, mode) for mode in ('tidy', 'includes')
                               for i, source in enumerate(sources)]))
(out / 'summary.json').write_text(json.dumps(rows, indent=2) + '\n')
assert len(rows) == 2 * len(sources) and all(row['exit'] == 0 for row in rows)
PYCODE
    ;;
  *) echo "invalid stage: $stage" >&2; exit 2 ;;
esac
date -u +%FT%TZ > "$out/$stage/completed.txt"
