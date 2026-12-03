#!/usr/bin/env bash
# Non-incremental lexical-let lookup diagnostic. Does not execute check-sat.
#SBATCH --job-name=primo-let-lookup-probe
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --time=00:02:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
export PRIMO_PROFILE_SCRIPT="${BASH_SOURCE[0]}"
python3 - <<'PY'
import collections
import json
import os
import sys
from pathlib import Path
sys.path.insert(0, 'scripts')
import benchmark_parser as measurement
from validate_qfuf_models_with_dolmen import COMMAND_TOKEN, LEGACY_COMMAND_TOKEN, command_spans

out = Path(os.environ['PRIMO_LET_OUT']).resolve()
out.mkdir(parents=True, exist_ok=False)
manifest = json.loads(Path('benchmarks/parser-performance-2025.json').read_text())
entry = next(e for e in manifest['entries'] if e['file'] == os.environ['PRIMO_PROFILE_FILE'])
source = Path(os.environ['PRIMO_CORPUS_ROOT']) / entry['file']
assert measurement.sha256(source) == entry['sha256']
text = source.read_bytes().decode('utf-8')
commands = command_spans(text)
legacy = commands[0][2] == ('set-info', ':smt-lib-version', '2.0')
pattern = LEGACY_COMMAND_TOKEN if legacy else COMMAND_TOKEN
frames = []
depth = maximum = lets = 0
for match in pattern.finditer(text):
    token = match.group()
    if token.isspace() or token.startswith(';'):
        continue
    if token == '(':
        if frames:
            frames[-1]['head_seen'] = True
        frames.append({'head_seen': False, 'let': False})
    elif token == ')':
        frame = frames.pop()
        depth -= frame['let']
    elif frames and not frames[-1]['head_seen']:
        frames[-1]['head_seen'] = True
        if token == 'let':
            frames[-1]['let'] = True
            depth += 1
            lets += 1
            maximum = max(maximum, depth)
assert not frames and depth == 0
shape = {'input': entry, 'top_level_commands': dict(collections.Counter(head[0] for _, _, head in commands)),
         'let_expressions': lets, 'maximum_nested_lets': maximum,
         'method': 'Independent validation token scanner; counts raw let heads and lexical nesting, not solver work.'}
(out / 'input-shape.json').write_text(json.dumps(shape, indent=2) + '\n')
probe = Path('build-slurm-rel/primo_parser_probe').resolve()
identity = measurement.identity(probe)
assert identity['version'].strip() == ('primo-parser-probe git: ' + os.environ['PRIMO_EXPECTED_GIT'] + '; metrics: 0')
cpu = min(os.sched_getaffinity(0))
rows = []
for count in (1000, 2000, 4000, 8000):
    for nearest in (False, True):
        pieces = ['(set-logic QF_LIA)(declare-fun global () Bool)(assert ']
        for i in range(count):
            rhs = 'local' + str(i - 1) if nearest and i else 'global'
            pieces.append('(let ((local' + str(i) + ' ' + rhs + ')) ')
        pieces.extend(['local' + str(count - 1), ')' * count, ')(check-sat)\n'])
        path = out / f'{count}-{nearest}.smt2'
        path.write_text(''.join(pieces))
        command = [str(probe), 'typed', 'preload', 'auto', 'compat', str(path)]
        result = measurement.execute(command, 10, 1024**3, cpu)
        stdout = result.pop('stdout');stderr = result.pop('stderr')
        (out / f'{count}-{nearest}.stdout').write_bytes(stdout.encode())
        (out / f'{count}-{nearest}.stderr').write_bytes(stderr.encode())
        assert not result['timeout'] and result['exit'] == 0, result
        result.update({'nested_lets': count, 'reference_pattern': 'nearest-local' if nearest else 'global-miss',
                       'input_sha256': measurement.sha256(path), 'probe': json.loads(stdout), 'command': command})
        assert result['probe']['status'] == 'ok' and result['probe']['skipped_queries'] == 1
        rows.append(result)
        (out / 'timings.json').write_text(json.dumps(rows, indent=2) + '\n')
report = {'source_commit': os.environ['PRIMO_EXPECTED_GIT'], 'slurm_job': os.environ['SLURM_JOB_ID'],
          'probe': identity, 'script_sha256': measurement.sha256(Path(os.environ['PRIMO_PROFILE_SCRIPT'])),
          'shape': shape, 'timings': rows,
          'note': 'All cases are single-query scripts without push/pop. Both reference patterns denote the same global Bool. '
                  'The nearest-local inputs have longer spellings. One diagnostic timing each; no optimization or SAT claim.'}
(out / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report), flush=True)
PY
