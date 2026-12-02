#!/usr/bin/env bash
#SBATCH --job-name=primo-broad-preflight
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=00:15:00
#SBATCH --output=slurm_logs/%x-%j.out
#SBATCH --error=slurm_logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?}"
export PATH="$PWD/contrib/local/bin:$PATH"
export PYTHONPATH="$PWD/tmp/broad-tools:$PWD/scripts"
out=${PRIMO_BROAD_PREFLIGHT_OUT:?}
mkdir -p "$out"
python3 tmp/broad-tools/test_broad_smtlib_census.py > "$out/harness-tests.log" 2>&1
python3 scripts/check_smtlib_versions.py --solver build-slurm-rel/primo \
  --ref contrib/local/bin/z3 --source-commit "${PRIMO_EXPECTED_GIT:?}" \
  --count 1000 --seed 202611301 --timeout 5 --out "$out/versions" > "$out/versions.log" 2>&1
python3 scripts/fuzz_external.py --fuzzer fuzzsmt \
  --solver './build-slurm-rel/primo --quiet --check-model' --refs z3 --logic QF_UF \
  --count 3000 --seed 202611304 --timeout 5 \
  --fuzzer-args '-ms 1 -Ms 4 -mv 1 -Mv 6 -mf 1 -mp 1 -ma 1 -Ma 4' \
  --out "$out/fuzzsmt" > "$out/fuzzsmt.log" 2>&1
python3 - "$out/fuzzsmt/summary.csv" <<'PY'
import csv
import sys
rows = list(csv.DictReader(open(sys.argv[1])))
assert len(rows) == 3000 and all(row['outcome'] == 'PASS' for row in rows)
PY
