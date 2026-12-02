#!/usr/bin/env bash
#SBATCH --job-name=primo-parser-answer-audit
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=00:10:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
python3 - <<'PY'
import json
import os
import sys
from pathlib import Path
sys.path.insert(0, os.environ['PRIMO_VALIDATION_TOOLS'])
import check_parser_production as gate
parent = Path(os.environ['PRIMO_PARENT_RESULTS'])
root = Path(os.environ['PRIMO_CORPUS_ROOT']).resolve()
out = Path(os.environ['PRIMO_AUDIT_OUT'])
out.mkdir(parents=True, exist_ok=False)
metadata, rows = gate.load_runs(sorted(parent.glob('shard-*')))
disagreements = gate.answer_disagreements(rows)
summary = gate.measurement.aggregate(rows)
entries = {e['file']: e for e in metadata['entries']}
counts = {}
verified = []
errors = []
for (file, mode, transport, profile), value in sorted(summary.items()):
    if value['status'] != 'ok':
        continue
    if file not in counts:
        path = (root / file).resolve()
        path.relative_to(root)
        if gate.measurement.sha256(path) != entries[file]['sha256']:
            raise ValueError('input changed after measurement')
        counts[file] = sum(head[0] in {'check-sat', 'check-sat-assuming'}
                           for _, _, head in gate.scoped.command_spans(path.read_text()))
    row = {'file': file, 'input_sha256': entries[file]['sha256'], 'profile': profile,
           'expected_queries': counts[file], 'answers': value['work_check']}
    verified.append(row)
    if counts[file] != len(value['work_check']):
        errors.append(row)
result = {'slurm_job': os.environ['SLURM_JOB_ID'],
          'manifest_sha256': metadata['manifest_sha256'],
          'parent_files': gate.parent_file_identities(sorted(parent.glob('shard-*'))),
          'driver_sha256': gate.measurement.sha256(Path(gate.__file__)),
          'command_scanner_sha256': gate.measurement.sha256(Path(gate.scoped.__file__)),
          'complete_profiles': len(verified), 'unique_complete_inputs': len(counts),
          'answer_disagreements': disagreements, 'query_count_errors': errors,
          'verified': verified}
(out / 'summary.json').write_text(json.dumps(result, indent=2) + '\n')
assert not disagreements and not errors, result
PY
