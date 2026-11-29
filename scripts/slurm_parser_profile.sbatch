#!/usr/bin/env bash
#SBATCH --job-name=primo-parser-profile
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=00:15:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?prepared workspace required}"
export PATH="$PWD/.venv-build/bin:$PATH"
out=${PRIMO_PROFILE_OUT:?fresh directory required}
test ! -e "$out"
mkdir -p "$out"
out=$(cd "$out" && pwd -P)
header_flags=
while IFS= read -r directory; do
  test -d "$directory"
  header_flags="$header_flags -isystem $directory"
done < "${PRIMO_CXX_HEADER_MANIFEST:?matching compiler headers required}"
export CXXFLAGS="${CXXFLAGS:-}$header_flags -pg"
cmake -S . -B build-parser-pg -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_PREFIX_PATH="$PWD/contrib/local" -DPRIMO_PARSER_METRICS=OFF \
  -DPRIMO_GIT_REVISION_OVERRIDE="${PRIMO_EXPECTED_GIT:?}" \
  -DCMAKE_EXE_LINKER_FLAGS=-pg > "$out/configure.log" 2>&1
cmake --build build-parser-pg --target primo_parser_probe -j4 > "$out/build.log" 2>&1
python3 - "${PRIMO_CORPUS_ROOT:?}" "$out" <<'PY'
import hashlib,json,os,sys
from pathlib import Path
root,out=map(Path,sys.argv[1:])
entries=json.loads(Path('benchmarks/parser-performance-2025.json').read_text())['entries']
selected=[]
for logic in os.environ.get('PRIMO_PROFILE_LOGICS','QF_UF').split(','):
 targets=[e for e in entries if e['logic']==logic and 'sample_cell' in e and e['kind']=='non-incremental' and e['size'] in ('medium','large')]
 if not targets: raise SystemExit('no frozen target for logic '+logic)
 entry=max(targets,key=lambda e:e['bytes'])
 path=root/entry['file']
 assert hashlib.sha256(path.read_bytes()).hexdigest()==entry['sha256']
 selected.append({**entry,'path':str(path)})
(out/'inputs.json').write_text(json.dumps(selected,indent=2)+'\n')
(out/'paths.txt').write_text('\n'.join(e['path'] for e in selected)+'\n')
PY
index=0
while IFS= read -r input; do
  directory="$out/case-$index"
  mkdir -p "$directory/gmon"
  for repeat in 1 2 3; do
    GMON_OUT_PREFIX="$directory/gmon/run-$repeat" \
      timeout 120s build-parser-pg/primo_parser_probe typed preload auto compat "$input" \
      > "$directory/run-$repeat.json" 2> "$directory/run-$repeat.stderr"
  done
  gprof --brief --demangle --flat-profile --graph build-parser-pg/primo_parser_probe "$directory"/gmon/run-* > "$directory/gprof.txt"
  index=$((index + 1))
done < "$out/paths.txt"
sha256sum build-parser-pg/primo_parser_probe "${BASH_SOURCE[0]}" > "$out/identity.sha256"
printf '%s\n' "$SLURM_JOB_ID" > "$out/slurm-job.txt"
