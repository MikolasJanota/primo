#!/usr/bin/env bash
# Independent correctness replay after all timing jobs finish.
#SBATCH --job-name=primo-bindings-models
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=16G
#SBATCH --time=00:20:00
#SBATCH --output=slurm_logs/%x-%A_%a.out
#SBATCH --error=slurm_logs/%x-%A_%a.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
export PATH="$PWD/contrib/local/bin:$PATH"
./build-slurm-rel/primo --version | grep -Fx "git: ${PRIMO_EXPECTED_GIT:?}"
shard=${SLURM_ARRAY_TASK_ID:?}
out="${PRIMO_BINDINGS_OUT:?}/models/shard-$shard"
mkdir -p "$out"
python3 - "$out" "$shard" <<'PY'
import json
import os
import sys
from pathlib import Path
sys.path.insert(0, 'scripts')
import benchmark_parser as measurement
out = Path(sys.argv[1])
shard = int(sys.argv[2])
root = Path(os.environ['PRIMO_BINDINGS_OUT'])
selected = {}
for selection in ('quick', 'remaining'):
    directories = sorted((root / (selection + '-solve')).glob('shard-*/run'))
    assert len(directories) == 4
    for directory in directories:
        metadata = json.loads((directory / 'metadata.json').read_text())
        profile = next(p for p in metadata['profiles'] if p['id'] == 'indexed')
        assert measurement.sha256(Path('build-slurm-rel/primo')) == profile['binary']['sha256']
        for line in (directory / 'rows.jsonl').read_text().splitlines():
            row = json.loads(line)
            if row['profile'] == 'indexed' and row['status'] == 'ok' and 'sat' in row['answers']:
                assert row['answers'] == ['sat'], 'Multi-query SAT requires incremental validation'
                selected[row['file']] = row['input_sha256']
files = sorted(selected)
for file in files:
    assert measurement.sha256(Path(os.environ['PRIMO_CORPUS_ROOT']) / file) == selected[file]
paths = [str(Path(os.environ['PRIMO_CORPUS_ROOT']) / file)
         for index, file in enumerate(files) if index % 4 == shard]
(out / 'manifest.txt').write_text(''.join(path + '\n' for path in paths))
(out / 'selection.json').write_text(json.dumps({'expected_sat_inputs': len(paths),
    'total_sat_inputs': len(files), 'files': {file: selected[file] for index, file in enumerate(files)
                                          if index % 4 == shard}}, indent=2) + '\n')
PY
if [[ -s $out/manifest.txt ]]; then
  python3 scripts/validate_model.py --solver build-slurm-rel/primo \
    --solver-arg=--quiet --solver-arg=--check-model --expect-sat \
    --require-dolmen-pass --dolmen contrib/local/bin/dolmen --dolmen-arg=--strict=false \
    --timeout 120 --dolmen-timeout 60 --manifest "$out/manifest.txt" --out "$out/validation"
fi
