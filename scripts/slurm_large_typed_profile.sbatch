#!/usr/bin/env bash
# Bounded parser/frontend diagnosis. No SAT query or model request is executed.
# PRIMO_PROFILE_FILE selects an exact frozen path; unset selects the largest input.
#SBATCH --job-name=primo-large-typed-profile
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=16G
#SBATCH --time=00:10:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?prepared workspace required}"
export DEBUGINFOD_URLS=
ulimit -v 8388608
export PRIMO_PROFILE_SCRIPT="${BASH_SOURCE[0]}"
python3 - <<'PY'
import collections
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
import benchmark_parser as measurement

out = Path(os.environ['PRIMO_PROFILE_OUT']).resolve()
out.mkdir(parents=True, exist_ok=False)
root = Path(os.environ['PRIMO_CORPUS_ROOT']).resolve()
manifest = Path('benchmarks/parser-performance-2025.json')
entries = json.loads(manifest.read_text())['entries']
selected = os.environ.get('PRIMO_PROFILE_FILE')
if selected:
    matches = [entry for entry in entries if entry['file'] == selected]
    assert len(matches) == 1, 'target must be an exact path in the frozen manifest'
    entry = matches[0]
else:
    entry = max(entries, key=lambda item: item['bytes'])
source = (root / entry['file']).resolve()
source.relative_to(root)
assert source.stat().st_size == entry['bytes']
assert measurement.sha256(source) == entry['sha256']
probe = Path('build-slurm-rel/primo_parser_probe').resolve()
identity = measurement.identity(probe)
assert identity['version'].strip() == ('primo-parser-probe git: ' + os.environ['PRIMO_EXPECTED_GIT'] + '; metrics: 0')
metadata = {
    'source_commit': os.environ['PRIMO_EXPECTED_GIT'],
    'slurm_job': os.environ['SLURM_JOB_ID'],
    'input': entry,
    'manifest_sha256': measurement.sha256(manifest),
    'probe': identity,
    'measurement_driver_sha256': measurement.sha256(Path('scripts/benchmark_parser.py')),
    'sampler_sha256': measurement.sha256(Path('scripts/profile_gdb_samples.py')),
    'batch_sha256': measurement.sha256(Path(os.environ['PRIMO_PROFILE_SCRIPT'])),
    'cpu': min(os.sched_getaffinity(0)),
    'memory_bytes': 8 * 1024**3,
    'unprofiled_timeout_seconds': 120,
    'profile_timeout_seconds': 120,
    'profile_interval_seconds': 0.5,
    'profile_seed': 20261130,
    'note': 'One diagnostic trial per phase, not a five-trial performance comparison. '
            'The typed probe skips SAT/model queries. Deadline-limited GDB samples '
            'are partial frontend observations, not completed-work throughput.',
}
(out / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
rows = []
for mode in ('commands', 'typed'):
    command = [str(probe), mode, 'preload', 'auto', 'compat', str(source)]
    row = measurement.execute(command, 120, metadata['memory_bytes'], metadata['cpu'])
    (out / (mode + '.stdout')).write_bytes(row.pop('stdout').encode('utf-8'))
    (out / (mode + '.stderr')).write_bytes(row.pop('stderr').encode('utf-8'))
    row.update({'mode': mode, 'command': command})
    row['status'] = 'timeout' if row['timeout'] else 'ok' if row['exit'] == 0 else 'error'
    if row['status'] == 'ok':
        row['probe'] = json.loads((out / (mode + '.stdout')).read_text())
        assert row['probe']['status'] == 'ok'
        assert row['probe']['git'] == metadata['source_commit']
        assert row['probe']['metrics_enabled'] == 0
    assert row['status'] in {'ok', 'timeout'}, row
    rows.append(row)
    (out / 'timings.json').write_text(json.dumps(rows, indent=2) + '\n')
    print(mode, row['status'], row['wall_seconds'], flush=True)

os.sched_setaffinity(0, {metadata['cpu']})
profile = out / 'gdb'
command = [sys.executable, 'scripts/profile_gdb_samples.py', '--out', str(profile),
           '--timeout', '120', '--interval', '0.5', '--seed', '20261130', '--',
           str(probe), 'typed', 'preload', 'auto', 'compat', str(source)]
# The shell ulimit also bounds both debugger and inferior, including timeout cleanup.
result = subprocess.run(command, capture_output=True, timeout=150, check=False)
(out / 'sampler.stdout').write_bytes(result.stdout)
(out / 'sampler.stderr').write_bytes(result.stderr)
report = json.loads((profile / 'summary.json').read_text())
assert ((result.returncode == 0 and report['status'] == 'complete') or
        (result.returncode == 1 and report['diagnostic'] == 'profile deadline exceeded')), report
samples = [json.loads(line) for line in (profile / 'samples.jsonl').read_text().splitlines()]
assert len(samples) == report['samples'] and len(samples) >= 20
leaf = collections.Counter(row['frames'][0] if row['frames'] else 'unknown' for row in samples)
inclusive = collections.Counter(name for row in samples for name in set(row['frames']))
summary = {'sample_count': len(samples), 'sampling_status': report['status'],
           'diagnostic': report['diagnostic'], 'top_leaf': leaf.most_common(25),
           'inclusive': inclusive.most_common(40), 'timings': rows,
           'note': metadata['note']}
(out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps(summary), flush=True)
PY
