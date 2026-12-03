#!/usr/bin/env bash
#SBATCH --job-name=primo-parser-events-review
#SBATCH --ntasks=1
#SBATCH --exclusive
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=00:30:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
export PATH="$PWD/contrib/local/clang-tools-env/bin:$PATH"
./build-slurm-rel/primo --version | grep -Fx "git: ${PRIMO_EXPECTED_GIT:?}"
python3 - <<'PYCODE'
import concurrent.futures
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, 'scripts')
import prepare_static_analysis as prepare
root = Path.cwd()
out = Path(os.environ['PRIMO_EVENTS_OUT']) / 'static'
out.mkdir(parents=True, exist_ok=False)
tracked = (root / 'tmp/tracked-files.txt').read_text().splitlines()
expected = [root / name for name in tracked
            if name.endswith(('.cpp', '.hpp', '.h'))
            and name.startswith(('src/', 'tests/', 'docs/examples/'))]
# The clean archive has no .git directory. Supply the source inventory from
# git ls-files of that exact local snapshot to the existing preparation API.
prepare.tracked_sources = lambda repo: sorted(path.resolve() for path in expected)
manifest = prepare.prepare(root, root / 'build-parser-diag', out / 'database')
sources = sorted(str(path.relative_to(root)) for path in expected if path.suffix == '.cpp')
(out / 'identity.json').write_text(json.dumps({
    'source_commit': os.environ['PRIMO_EXPECTED_GIT'],
    'slurm_job': os.environ['SLURM_JOB_ID'],
    'inventory_sha256': hashlib.sha256((root / 'tmp/tracked-files.txt').read_bytes()).hexdigest(),
    'sources': sources,
    'clang_tidy_version': subprocess.check_output(['clang-tidy', '--version'], text=True),
}, indent=2) + '\n')
def scan(item):
    index, source, mode = item
    command = ['clang-tidy', '-p', str(out / 'database')]
    if mode == 'includes':
        command += ['-checks=-*,clang-diagnostic-*,misc-include-cleaner']
    command += ['--extra-arg=-UNDEBUG', source]
    log = out / f'{mode}-{index:03d}.log'
    with log.open('w') as stream:
        try:
            result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT,
                                    timeout=600, check=False)
            code = result.returncode
        except subprocess.TimeoutExpired:
            code = 124
    return {'file': source, 'mode': mode, 'exit': code, 'log': log.name}
rows = []
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    for row in pool.map(scan, [(i, source, mode) for mode in ('tidy', 'includes')
                               for i, source in enumerate(sources)]):
        rows.append(row)
        with (out / 'progress.jsonl').open('a') as stream:
            stream.write(json.dumps(row) + '\n')
        print(row['mode'], row['file'], row['exit'], flush=True)
(out / 'summary.json').write_text(json.dumps(rows, indent=2) + '\n')
assert len(rows) == 2 * len(sources) and all(row['exit'] == 0 for row in rows)
PYCODE

for backend in tree events; do
  raw_status=0
  python3 scripts/check_parser_references.py --probe build-slurm-rel/primo_parser_probe \
    --parser "$backend" --blazing "${PRIMO_BLAZING:?}" --dolmen contrib/local/bin/dolmen \
    --out "${PRIMO_EVENTS_OUT:?}/references-$backend" --timeout 10 || raw_status=$?
  if (( raw_status > 1 )); then exit "$raw_status"; fi
  python3 scripts/triage_parser_references.py \
    --raw "$PRIMO_EVENTS_OUT/references-$backend" \
    --catalog benchmarks/parser-reference-triage-qualified-20261129.json \
    --out "$PRIMO_EVENTS_OUT/reference-triage-$backend.json"
done
