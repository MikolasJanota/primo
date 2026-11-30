#!/usr/bin/env bash
# Run quick first, then remaining; together they cover all frozen non-incremental entries.
#SBATCH --job-name=primo-bindings-timing
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=16G
#SBATCH --time=00:30:00
#SBATCH --output=slurm_logs/%x-%A_%a.out
#SBATCH --error=slurm_logs/%x-%A_%a.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
selection=${PRIMO_BINDINGS_SELECTION:?quick, remaining or target}
phase=${PRIMO_BINDINGS_PHASE:?probes, solve or counters}
shard=${SLURM_ARRAY_TASK_ID:?}
out="${PRIMO_BINDINGS_OUT:?}/$selection-$phase/shard-$shard"
mkdir -p "$out/config"
export PRIMO_BINDINGS_CONFIG="$out/config"
./build-slurm-rel/primo --version | grep -Fx "git: ${PRIMO_EXPECTED_GIT:?}"
python3 - <<'PY'
import json
import os
from pathlib import Path
out = Path(os.environ['PRIMO_BINDINGS_CONFIG'])
source = json.loads(Path('benchmarks/parser-performance-2025.json').read_text())
selection = os.environ['PRIMO_BINDINGS_SELECTION']
assert selection in ('quick', 'remaining', 'target')
if selection == 'target':
    entries = [e for e in source['entries'] if e['file'] ==
               'non-incremental/QF_LIA/20210219-Dartagnan/ReachSafety-Loops/cggmp2005_variant-O0.smt2']
else:
    entries = [e for e in source['entries'] if e['kind'] == 'non-incremental'
               and (('sample_cell' in e) == (selection == 'quick'))]
assert entries
(out / 'manifest.json').write_text(json.dumps({'entries': entries}, indent=2) + '\n')
base = Path(os.environ['PRIMO_BINDINGS_BASELINE'])
profiles = [
    {'id': 'scope-chain', 'source_git': '9799b1ec',
     'probe': str(base / 'build-slurm-rel/primo_parser_probe'),
     'probe_sha256': '19cbb6511066fc1bfc458541777d7b4a7a7a09c57e3e326797e417294ef01860',
     'solver': str(base / 'build-slurm-rel/primo'),
     'solver_sha256': '3756c08fa93880b27b31048a3ad2a514ef123f41769c0a8fd96331d7e2528bce'},
    {'id': 'indexed', 'source_git': os.environ['PRIMO_EXPECTED_GIT'],
     'probe': str(Path('build-slurm-rel/primo_parser_probe').resolve()),
     'counter_probe': str(Path('build-parser-diag/primo_parser_probe').resolve()),
     'solver': str(Path('build-slurm-rel/primo').resolve())},
]
if os.environ['PRIMO_BINDINGS_PHASE'] == 'solve':
    profiles.append({'id': 'z3-reference', 'solver': str(Path('contrib/local/bin/z3').resolve()),
                     'solver_args': []})
elif os.environ['PRIMO_BINDINGS_PHASE'] == 'counters':
    profiles = [profiles[1]]
(out / 'profiles.json').write_text(json.dumps(profiles, indent=2) + '\n')
PY
limit=120
if [[ $phase == solve ]]; then limit=30; fi
limit=${PRIMO_BINDINGS_TIMEOUT:-$limit}
shards=4
if [[ $selection == target ]]; then shards=1; fi
python3 scripts/benchmark_parser.py run --manifest "$out/config/manifest.json" \
  --root "${PRIMO_CORPUS_ROOT:?}" --profiles "$out/config/profiles.json" \
  --phase "$phase" --modes commands,typed --transports preload --timeout "$limit" \
  --shards "$shards" --shard "$shard" --out "$out/run"
