#!/usr/bin/env bash
#SBATCH --job-name=primo-checker-patched-full
#SBATCH --array=0-63%64
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%A-%a.out
#SBATCH --error=logs/%x-%A-%a.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified native workspace}"
: "${CHECKER_FULL_WORKFLOW:?frozen scripts and selection}"
: "${CHECKER_FULL_GIT:?workflow source revision}"
: "${CHECKER_FULL_ARTIFACTS:?saved arithmetic results root}"
: "${MICROMATH_UPDATE_DIR:?isolated patched checker checkout}"
: "${MICROMATH_UPDATE_GIT:?patched checker source revision}"
: "${CHECKER_UPDATE_BUILD_REPORT:?qualified checker build receipt}"
: "${PRIMO_EXPECTED_GIT:?qualified native revision}"
: "${PRIMO_EXPECTED_SHA256:?qualified native executable hash}"
: "${PRIMO_SAT_SOLVER:?pinned LRAT-capable CaDiCaL}"
cd "$PRIMO_WORKDIR"
printf '%s  %s\n' "$PRIMO_EXPECTED_SHA256" build-slurm-rel/primo | sha256sum -c -
python3 - "$CHECKER_FULL_WORKFLOW/scripts" "$MICROMATH_UPDATE_DIR" \
  "$CHECKER_UPDATE_BUILD_REPORT" "$MICROMATH_UPDATE_GIT" "$PRIMO_SAT_SOLVER" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from replay_checker_update import build_hashes
from replay_checker_handoff import CADICAL_SHA256
from micromath_stress import digest
build_hashes(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4])
if digest(Path(sys.argv[5]))!=CADICAL_SHA256:
    raise ValueError('SAT executable differs from qualified replay')
PY
selection=${CHECKER_FULL_SELECTION:-$CHECKER_FULL_WORKFLOW/benchmarks/checker-regressions/checker-full-20261126}
out="$PRIMO_WORKDIR/results/${CHECKER_FULL_RUN_NAME:-checker-full}-$SLURM_ARRAY_JOB_ID"
mkdir -p "$out"
python3 - "$out/worker-$SLURM_ARRAY_TASK_ID.machine.json" <<'PY'
import json,os,platform,sys
from pathlib import Path
models=sorted({line.split(':',1)[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines()
               if line.startswith('model name')})
Path(sys.argv[1]).write_text(json.dumps({'host':platform.node(),'architecture':platform.machine(),
    'cpu_models':models,'cpus_per_task':os.environ['SLURM_CPUS_PER_TASK'],
    'slurm_memory_mib':os.environ.get('SLURM_MEM_PER_NODE')},indent=2)+'\n')
PY
plan="$out/worker-$SLURM_ARRAY_TASK_ID.tsv"
python3 - "$selection" "$SLURM_ARRAY_TASK_ID" > "$plan" <<'PY'
import json,sys
from pathlib import Path
root=Path(sys.argv[1])
cases=json.loads((root/'selection.json').read_text())['cases']
workers=json.loads((root/'plan.json').read_text())['workers']
for index in workers[int(sys.argv[2])]:
    case=cases[index]
    artifact_set=case.get('artifact_set','saved')
    assert artifact_set in ('saved','workspace-results')
    print(index,case['mode'],case.get('fallback_index',index),artifact_set,sep='\t')
PY
while IFS=$'\t' read -r index mode fallback artifact_set; do
  case_out="$out/case-$index"
  set +e
  if [[ "$mode" == proof ]]; then
    artifacts=$CHECKER_FULL_ARTIFACTS
    if [[ "$artifact_set" == workspace-results ]]; then
      artifacts=${CHECKER_FULL_WORKSPACE_ARTIFACTS:?qualified workspace results root}
    fi
    python3 "$CHECKER_FULL_WORKFLOW/scripts/replay_checker_update.py" \
      --selection "$selection/selection.json" --index "$index" \
      --artifacts "$artifacts" \
      --micromath "$MICROMATH_UPDATE_DIR" --checker-git "$MICROMATH_UPDATE_GIT" \
      --build-report "$CHECKER_UPDATE_BUILD_REPORT" --cadical "$PRIMO_SAT_SOLVER" \
      --profile new --out "$case_out"
  else
    python3 "$CHECKER_FULL_WORKFLOW/scripts/stream_arithmetic_certificate.py" \
      --ledger "$selection/fallback.json" --previous-replay "$selection/empty-replay.json" \
      --index "$fallback" \
      --saved-sweep "$CHECKER_FULL_ARTIFACTS/full-arithmetic-certificates-365550" \
      --solver "$PRIMO_WORKDIR/build-slurm-rel/primo" --cadical "$PRIMO_SAT_SOLVER" \
      --micromath "$MICROMATH_UPDATE_DIR" --workflow-git "$CHECKER_FULL_GIT" \
      --native-git "$PRIMO_EXPECTED_GIT" --checker-git "$MICROMATH_UPDATE_GIT" \
      --out "$case_out"
  fi
  code=$?
  set -e
  printf '%s\t%s\n' "$index" "$code" >> "$out/worker-$SLURM_ARRAY_TASK_ID.completed.tsv"
  test -f "$case_out/summary.json"
done < "$plan"
printf '%s\n' "$SLURM_JOB_ID" > "$out/worker-$SLURM_ARRAY_TASK_ID.FINISHED"
