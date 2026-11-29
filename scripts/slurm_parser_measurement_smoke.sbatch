#!/usr/bin/env bash
#SBATCH --job-name=primo-parser-measurement-smoke
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:10:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
export PATH="$PWD/.venv/bin:$PATH"
out=${PRIMO_MEASUREMENT_OUT:?fresh output required}
mkdir -p "$out"
python3 -m unittest discover -s tests/python > "$out/python-tests.log" 2>&1
python3 - "$out" <<'PY'
import hashlib,json,sys
from pathlib import Path
out=Path(sys.argv[1])
files=['benchmarks/smoke/qf_uf/direct_equality_contradiction.smt2','benchmarks/smoke/qf_uf/sat_uninterpreted_constants.smt2']
entries=[{'file': f,'sha256':hashlib.sha256(Path(f).read_bytes()).hexdigest(),'logic':'QF_UF','kind':'non-incremental','size':'small','structure':'plain','sources':['measurement-smoke']} for f in files]
(out/'manifest.json').write_text(json.dumps({'entries':entries}))
profile={'id':'qualified','source_git':'accepted native tree plus measurement tool snapshot','probe':str(Path('build-slurm-rel/primo_parser_probe').resolve()),'counter_probe':str(Path('build-parser-diag/primo_parser_probe').resolve()),'solver':str(Path('build-slurm-rel/primo').resolve())}
(out/'profiles.json').write_text(json.dumps([profile,{**profile,'id':'same-binary'}]))
PY
for phase in probes solve counters; do
  python3 scripts/benchmark_parser.py run --manifest "$out/manifest.json" --root . \
    --profiles "$out/profiles.json" --phase "$phase" --timeout 5 --out "$out/$phase"
done
for phase in probes solve; do
  python3 scripts/benchmark_parser.py analyze "$out/$phase" --baseline qualified --out "$out/$phase-analysis.json"
done
python3 - "$out" <<'PY'
import json,sys
from pathlib import Path
out=Path(sys.argv[1])
for phase,count in [('probes',144),('solve',24),('counters',24)]:
 rows=[json.loads(line) for line in (out/phase/'rows.jsonl').read_text().splitlines()]
 assert len(rows)==count,(phase,len(rows))
 assert all(r['status']=='ok' for r in rows),[(r['file'],r['status']) for r in rows if r['status']!='ok']
 assert all(r.get('rss_kib',0)>0 for r in rows)
for phase in ('probes','solve'):
 report=json.loads((out/(phase+'-analysis.json')).read_text())
 assert report['comparisons'] and all(r['pairs']==2 for r in report['comparisons'])
 assert not report['work_differences']
print('measurement smoke: complete paired probes,solve,counters; all rows successful')
PY
