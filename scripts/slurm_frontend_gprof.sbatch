#!/usr/bin/env bash
# Instrumented frontend CPU/call profile; durations are not benchmark timings.
#SBATCH --job-name=primo-frontend-gprof
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=00:20:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?helper-prepared source snapshot required}"
export LC_ALL=C
export PRIMO_PROFILE_SCRIPT="${BASH_SOURCE[0]}"
out=${PRIMO_PROFILE_OUT:?fresh output required}
test ! -e "$out"
mkdir -p "$out"
out=$(cd "$out" && pwd -P)
export PRIMO_PROFILE_OUT="$out"
header_flags=
while IFS= read -r directory; do
  test -d "$directory"
  header_flags="$header_flags -isystem $directory"
done < "${PRIMO_CXX_HEADER_MANIFEST:?matching compiler headers required}"
export CXXFLAGS="$header_flags -pg -g -gdwarf-4"
cmake_bin=${PRIMO_CMAKE:-cmake}
"$cmake_bin" -S . -B build-frontend-gprof -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_PREFIX_PATH="$PWD/contrib/local" -DPRIMO_PARSER_METRICS=OFF \
  -DPRIMO_GIT_REVISION_OVERRIDE="${PRIMO_EXPECTED_GIT:?}" \
  -DCMAKE_EXE_LINKER_FLAGS=-pg -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
  > "$out/configure.log" 2>&1
"$cmake_bin" --build build-frontend-gprof --target primo_parser_probe -j4 \
  > "$out/build.log" 2>&1
cp build-frontend-gprof/CMakeCache.txt "$out/CMakeCache.txt"
cp build-frontend-gprof/compile_commands.json "$out/compile_commands.json"
python3 - <<'PY'
import json
import os
import re
import resource
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, 'scripts')
import benchmark_parser as measurement

out = Path(os.environ['PRIMO_PROFILE_OUT'])
entries = json.loads(Path('benchmarks/parser-performance-2025.json').read_text())['entries']
entry = next(e for e in entries if e['file'] == os.environ['PRIMO_PROFILE_FILE'])
assert entry['kind'] == 'non-incremental'
source = (Path(os.environ['PRIMO_CORPUS_ROOT']) / entry['file']).resolve()
assert measurement.sha256(source) == entry['sha256']
probe = Path('build-frontend-gprof/primo_parser_probe').resolve()
baseline = Path('build-slurm-rel/primo_parser_probe').resolve()
(out / 'gmon').mkdir()
os.environ['GMON_OUT_PREFIX'] = str(out / 'gmon/identity')
identity = measurement.identity(probe)
assert identity['version'].strip() == ('primo-parser-probe git: ' + os.environ['PRIMO_EXPECTED_GIT'] + '; metrics: 0')
baseline_out = Path(os.environ['PRIMO_BASELINE_OUT'])
baseline_metadata = json.loads((baseline_out / 'metadata.json').read_text())
assert baseline_metadata['input']['sha256'] == entry['sha256']
baseline_rows = json.loads((baseline_out / 'timings.json').read_text())
baseline_typed = next(row for row in baseline_rows if row['mode'] == 'typed')
assert baseline_typed['status'] == 'ok'
work_keys = ('units', 'checksum', 'skipped_queries')
expected_work = {key: baseline_typed['probe'][key] for key in work_keys}
metadata = {
    'source_commit': os.environ['PRIMO_EXPECTED_GIT'], 'slurm_job': os.environ['SLURM_JOB_ID'],
    'input': entry, 'probe': identity, 'baseline_probe': measurement.identity(baseline),
    'batch_sha256': measurement.sha256(Path(os.environ['PRIMO_PROFILE_SCRIPT'])),
    'driver_sha256': measurement.sha256(Path('scripts/benchmark_parser.py')),
    'baseline_metadata_sha256': measurement.sha256(baseline_out / 'metadata.json'),
    'baseline_timings_sha256': measurement.sha256(baseline_out / 'timings.json'),
    'expected_work': expected_work,
    'compiler': subprocess.check_output(['c++', '--version'], text=True),
    'gprof': subprocess.check_output(['gprof', '--version'], text=True),
    'profile_flags': 'Release -O3 -DNDEBUG; -pg -g -gdwarf-4; linker -pg; parser metrics OFF',
    'memory_bytes': 8 * 1024**3, 'timeout_seconds': 300,
    'cpu': min(os.sched_getaffinity(0)),
    'note': 'gprof changes the executable and call costs. Its CPU samples and call counts '
            'diagnose work; instrumented duration is not production timing. Shared libraries '
            'are not fully instrumented, so executable sampling totals need not equal all CPU time.',
}
(out / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
os.environ['GMON_OUT_PREFIX'] = str(out / 'gmon/run')
command = [str(probe), 'typed', 'preload', 'auto', 'compat', str(source)]
before = resource.getrusage(resource.RUSAGE_CHILDREN)
result = measurement.execute(command, 300, metadata['memory_bytes'], metadata['cpu'])
after = resource.getrusage(resource.RUSAGE_CHILDREN)
usage = {'user_seconds': after.ru_utime - before.ru_utime,
         'system_seconds': after.ru_stime - before.ru_stime,
         'scope': 'Completed native process and Python exec supervisor; includes wrapper CPU.'}
(out / 'usage.json').write_text(json.dumps(usage, indent=2) + '\n')
stdout = result.pop('stdout');stderr = result.pop('stderr')
(out / 'probe.stdout').write_bytes(stdout.encode())
(out / 'probe.stderr').write_bytes(stderr.encode())
result['command'] = command
result['probe'] = json.loads(stdout) if stdout.strip() else None
(out / 'run.json').write_text(json.dumps(result, indent=2) + '\n')
assert not result['timeout'] and result['exit'] == 0, result
assert result['probe']['status'] == 'ok' and result['probe']['metrics_enabled'] == 0
assert result['probe']['git'] == metadata['source_commit']
assert {key: result['probe'][key] for key in work_keys} == expected_work
files = sorted((out / 'gmon').glob('run.*'))
assert len(files) == 1 and files[0].stat().st_size > 0
report_status = {}
for name, flags in [
    ('flat', ['--flat-profile', '--no-graph']),
    ('call-graph', ['--graph', '--no-flat-profile']),
    ('lines', ['--line', '--inline-file-names', '--flat-profile', '--no-graph']),
]:
    command = ['gprof', '--brief', '--demangle', *flags, str(probe), str(files[0])]
    try:
        observed = subprocess.run(command, capture_output=True, timeout=300, check=False)
    except subprocess.TimeoutExpired as error:
        if name != 'lines':
            raise
        (out / 'lines.txt').write_bytes(error.stdout or b'')
        (out / 'lines.stderr').write_bytes((error.stderr or b'') + b'\nTimed out after 300 seconds.\n')
        report_status[name] = 'timeout; optional source-line report unavailable'
        continue
    (out / (name + '.txt')).write_bytes(observed.stdout)
    (out / (name + '.stderr')).write_bytes(observed.stderr)
    assert observed.returncode == 0, (name, observed.stderr)
    report_status[name] = 'ok'
pattern = re.compile(r'^\s*([0-9]+\.[0-9]+)\s+([0-9]+\.[0-9]+)\s+([0-9]+\.[0-9]+)\s+(.+)$')
def rows(name):
    result = []
    for line in (out / (name + '.txt')).read_text().splitlines():
        match = pattern.match(line)
        if match:
            result.append({'percent': float(match[1]), 'cumulative_seconds': float(match[2]),
                           'self_seconds': float(match[3]), 'details': match[4]})
    return result
flat = rows('flat');lines = rows('lines')
assert flat and any('TermBuilder' in row['details'] for row in flat)
summary = {'metadata': metadata, 'run': result, 'gmon_sha256': measurement.sha256(files[0]),
           'gprof_files': {name: measurement.sha256(out / (name + '.txt'))
                           for name in ('flat', 'call-graph', 'lines')},
           'recorded_executable_sample_seconds': sum(row['self_seconds'] for row in flat),
           'usage': usage,
           'top_flat': flat[:20], 'top_lines': lines[:30], 'report_status': report_status,
           'note': metadata['note']}
(out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps(summary), flush=True)
PY
