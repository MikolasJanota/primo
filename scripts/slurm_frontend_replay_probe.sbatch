#!/usr/bin/env bash
# Diagnostic replay work/count scaling; no solving or model validation claims.
#SBATCH --job-name=primo-frontend-replay-probe
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --time=00:02:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
export DEBUGINFOD_URLS=
export PRIMO_PROFILE_SCRIPT="${BASH_SOURCE[0]}"
python3 - <<'PY'
import json
import os
import re
import subprocess
from pathlib import Path
import sys
sys.path.insert(0, 'scripts')
import benchmark_parser as measurement

out = Path(os.environ['PRIMO_REPLAY_OUT']).resolve()
out.mkdir(parents=True, exist_ok=False)
probe = Path('build-slurm-rel/primo_parser_probe').resolve()
identity = measurement.identity(probe)
assert identity['version'].strip() == ('primo-parser-probe git: ' + os.environ['PRIMO_EXPECTED_GIT'] + '; metrics: 0')
cpu = min(os.sched_getaffinity(0))
os.sched_setaffinity(0, {cpu})

def fixture(base, rounds, repeated):
    text = '(set-logic QF_LRA)\n' + '(assert true)\n' * base
    if repeated:
        text += '(push 1)(assert true)(pop 1)\n' * rounds
    else:
        text += '(push 1)(assert true)\n' * rounds + f'(pop {rounds})\n'
    return text + '(check-sat)\n'

rows = []
for base, rounds in ((1000, 256), (1000, 512), (2000, 256), (2000, 512)):
    for repeated in (False, True):
        label = f'{base}-{rounds}-{repeated}'
        source = out / (label + '.smt2')
        source.write_text(fixture(base, rounds, repeated))
        command = [str(probe), 'typed', 'preload', 'auto', 'compat', str(source)]
        result = measurement.execute(command, 10, 1024**3, cpu)
        (out / (label + '.stdout')).write_bytes(result.pop('stdout').encode())
        (out / (label + '.stderr')).write_bytes(result.pop('stderr').encode())
        assert not result['timeout'] and result['exit'] == 0, result
        result.update({'base_assertions': base, 'rounds': rounds,
                       'scope_shape': 'repeated' if repeated else 'nested-control',
                       'input_sha256': measurement.sha256(source), 'command': command,
                       'probe': json.loads((out / (label + '.stdout')).read_text())})
        assert result['probe']['status'] == 'ok' and result['probe']['skipped_queries'] == 1
        rows.append(result)
        (out / 'timings.json').write_text(json.dumps(rows, indent=2) + '\n')
counts = []
base, rounds = 8, 4
for repeated in (False, True):
    label = 'repeated' if repeated else 'nested-control'
    source = out / (label + '.smt2')
    source.write_text(fixture(base, rounds, repeated))
    expected = rounds * (base + 2) if repeated else base + rounds + 1
    script = out / (label + '.gdb')
    script.write_text('set pagination off\nset confirm off\nset $calls = 0\n'
                      'break primo::smt::Frontend::process_command\ncommands\n'
                      'silent\nset $calls = $calls + 1\ncontinue\nend\n'
                      'run typed preload auto compat ' + str(source) + '\n'
                      'printf "FRONTEND_COMMAND_CALLS=%d\\n", $calls\nquit\n')
    command = ['gdb', '-q', '-nx', '-batch', '-iex', 'set debuginfod enabled off',
               '-iex', 'set auto-load off', '-x', str(script), str(probe)]
    result = subprocess.run(command, capture_output=True, timeout=20, check=False)
    (out / (label + '.gdb.stdout')).write_bytes(result.stdout)
    (out / (label + '.gdb.stderr')).write_bytes(result.stderr)
    match = re.search(rb'FRONTEND_COMMAND_CALLS=(\d+)', result.stdout)
    count = int(match[1]) if match else None
    assert result.returncode == 0 and count == expected, (label, count, expected)
    counts.append({'scope_shape': label, 'base_assertions': base, 'rounds': rounds,
                   'frontend_calls': count, 'expected': expected, 'command': command})
report = {'source_commit': os.environ['PRIMO_EXPECTED_GIT'],
          'slurm_job': os.environ['SLURM_JOB_ID'], 'probe': identity,
          'batch_sha256': measurement.sha256(Path(os.environ['PRIMO_PROFILE_SCRIPT'])),
          'cpu': cpu, 'memory_bytes_per_timing_process': 1024**3,
          'timeout_seconds_per_timing_process': 10, 'counts': counts, 'timings': rows,
          'note': 'Synthetic all-true QF_LRA assertions isolate session reconstruction. '
                  'Both scope shapes end at the same base context and skip check-sat. '
                  'Repeated scopes use 3M scope/body commands; nested control uses 2M+1. '
                  'One diagnostic trial each; not an optimization throughput comparison.'}
(out / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report), flush=True)
PY
