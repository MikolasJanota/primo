#!/usr/bin/env bash
# Read tar metadata and verify archive identity; never execute solver inputs.
#SBATCH --job-name=primo-nonincremental-inventory
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --time=00:05:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
export PRIMO_PROFILE_SCRIPT="${BASH_SOURCE[0]}"
python3 - <<'PY'
import collections
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path
sys.path.insert(0, 'scripts')
from freeze_parser_manifest import digest, relative_name

out = Path(os.environ['PRIMO_INVENTORY_OUT'])
out.mkdir(parents=True, exist_ok=False)
root = Path(os.environ['PRIMO_ARCHIVE_ROOT'])
manifest = Path('benchmarks/parser-performance-2025.json')
frozen = json.loads(manifest.read_text())
archives = [item for item in frozen['archives'] if item['kind'] == 'non-incremental']
assert len(archives) == 6
rows = []
for archive in archives:
    path = root / archive['file']
    assert path.stat().st_size == archive['bytes'] and digest(path) == archive['sha256']
    decoder = subprocess.Popen(['zstd', '-dc', str(path)], stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE)
    counts = collections.Counter()
    largest = []
    oversized = []
    try:
        with tarfile.open(fileobj=decoder.stdout, mode='r|') as stream:
            for member in stream:
                if not member.isfile() or not member.name.endswith('.smt2'):
                    continue
                counts['files'] += 1
                counts['uncompressed_input_bytes'] += member.size
                entry = {'file': 'non-incremental/' + archive['logic'] + '/' +
                         relative_name(member.name, archive['logic']), 'bytes': member.size}
                largest.append(entry)
                largest.sort(key=lambda item: (-item['bytes'], item['file']))
                del largest[10:]
                if member.size >= 16 * 1024**2:
                    counts['at_least_16mib'] += 1
                    oversized.append(entry)
                if member.size >= 1024**2:
                    counts['at_least_1mib'] += 1
        decoder.stdout.close()
        stderr = decoder.stderr.read()
        assert decoder.wait(timeout=10) == 0, stderr
    finally:
        if decoder.poll() is None:
            decoder.kill()
        decoder.wait()
        decoder.stdout.close()
        decoder.stderr.close()
    assert counts['at_least_16mib'] == frozen['oversize_sample_excluded'].get(
        'non-incremental/' + archive['logic'], 0)
    rows.append({'logic': archive['logic'], 'archive': archive, 'counts': dict(counts),
                 'largest': largest, 'oversized': sorted(oversized, key=lambda item: -item['bytes'])})
    (out / 'progress.json').write_text(json.dumps(rows, indent=2) + '\n')
    print(archive['logic'], dict(counts), flush=True)
report = {'slurm_job': os.environ['SLURM_JOB_ID'],
          'manifest_sha256': digest(manifest),
          'script_sha256': digest(Path(os.environ['PRIMO_PROFILE_SCRIPT'])),
          'scope': 'All SMT2 regular members in the six frozen non-incremental archives; '
                   'metadata sizes only, no extraction, solving or type checking.',
          'archives': rows,
          'largest': sorted((item for row in rows for item in row['largest']),
                            key=lambda item: (-item['bytes'], item['file']))[:20]}
(out / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report['largest']), flush=True)
PY
