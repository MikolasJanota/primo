#!/usr/bin/env bash
#SBATCH --job-name=lia-links
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=00:20:00
#SBATCH --output=slurm_logs/%x-%A-%a.out
#SBATCH --error=slurm_logs/%x-%A-%a.err
set -euo pipefail
export PATH="$PWD/.venv-build/bin:$PWD/contrib/local/bin:$PATH"
solver=build-slurm-rel/primo
"$solver" --version | grep -Fx "git: ${PRIMO_EXPECTED_GIT:?}"
case "$1" in
  examples) python3.11 scripts/check_doc_examples.py --solver "$solver" ;;
  fuzz|fuzz-cutoff)
    flags="--quiet --check-model --lia-bound-lemmas"
    if [[ $1 == fuzz-cutoff ]]; then
      flags+=" --lia-bound-lemma-cutoff=1"
    fi
    python3.11 scripts/fuzz_external.py --fuzzer fuzzsmt --logic QF_LIA \
      --solver "$solver $flags" --refs z3 --count 1000 \
      --seed 20261219 --timeout 5 --out "results/lia-links-$SLURM_JOB_ID" \
      --fuzzer-args '-ms 1 -Ms 4 -mv 1 -Mv 6 -mf 1 -mp 1 -ma 1 -Ma 4'
    ;;
  replay)
    python3.11 - "$solver" "$2" <<'PYTHON'
import csv
import subprocess
import sys
from pathlib import Path

solver, parent = sys.argv[1:]
with (Path("results") / f"lia-links-{parent}" / "summary.csv").open() as stream:
    cases = [row for row in csv.DictReader(stream) if row["outcome"] != "PASS"]
for case in cases:
    path = case["file"]
    try:
        proc = subprocess.run([solver, "--quiet", "--check-model", path],
                              text=True, capture_output=True, timeout=5, check=True)
        status = proc.stdout.strip()
    except subprocess.TimeoutExpired:
        status = "TIMEOUT"
    print(path, case["ours"], case["refs"], status, flush=True)
    if status in {"sat","unsat"} and case["refs"] in {"sat","unsat"} and status != case["refs"]:
        raise ValueError(path)
PYTHON
    ;;
  time|validate)
    python3.11 "${PRIMO_BOUND_DRIVER:-scripts/qualification/lia_bound_lemmas}/paired.py" "$@"
    ;;
  *) exit 2 ;;
esac
