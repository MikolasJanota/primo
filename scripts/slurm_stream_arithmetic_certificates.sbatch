#!/usr/bin/env bash
#SBATCH --job-name=primo-arithmetic-stream
#SBATCH --array=0-580%4
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%A-%a.out
#SBATCH --error=logs/%x-%A-%a.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified workspace}"
: "${ARITHMETIC_STREAM_WORKFLOW:?committed workflow snapshot}"
: "${ARITHMETIC_STREAM_GIT:?workflow revision}"
: "${PRIMO_EXPECTED_GIT:?qualified native revision}"
: "${MICROMATH_UPDATE_DIR:?qualified checker checkout}"
: "${MICROMATH_UPDATE_GIT:?checker revision}"
: "${CHECKER_UPDATE_BUILD_REPORT:?qualified checker hashes}"
: "${PRIMO_SAT_SOLVER:?LRAT-capable SAT executable}"
: "${LRA_CORPUS:?QF_LRA corpus}"
: "${LIA_CORPUS:?QF_LIA corpus}"
cd "$PRIMO_WORKDIR"
ledger="$ARITHMETIC_STREAM_WORKFLOW/docs/coverage/full-arithmetic-certificates-20261108.json"
replay="$ARITHMETIC_STREAM_WORKFLOW/docs/coverage/remaining-checker-replay-20261110.json"
logic=$(python3 - "$ARITHMETIC_STREAM_WORKFLOW/scripts" "$ledger" "$replay" "$SLURM_ARRAY_TASK_ID" <<'PY'
import json
import sys
sys.path.insert(0, sys.argv[1])
from stream_arithmetic_certificate import unresolved_cases
cases = unresolved_cases(json.load(open(sys.argv[2])), json.load(open(sys.argv[3])))
print(cases[int(sys.argv[4])]['logic'])
PY
)
case "$logic" in
  QF_LRA) corpus=$LRA_CORPUS ;;
  QF_LIA) corpus=$LIA_CORPUS ;;
  *) exit 2 ;;
esac
(cd "$MICROMATH_UPDATE_DIR" && sha256sum -c "$CHECKER_UPDATE_BUILD_REPORT/binaries.sha256")
python3 "$ARITHMETIC_STREAM_WORKFLOW/scripts/stream_arithmetic_certificate.py" \
  --ledger "$ledger" --previous-replay "$replay" --index "$SLURM_ARRAY_TASK_ID" \
  --corpus "$corpus" --solver "$PRIMO_WORKDIR/build-slurm-rel/primo" \
  --cadical "$PRIMO_SAT_SOLVER" --micromath "$MICROMATH_UPDATE_DIR" \
  --workflow-git "$ARITHMETIC_STREAM_GIT" --native-git "$PRIMO_EXPECTED_GIT" \
  --checker-git "$MICROMATH_UPDATE_GIT" \
  --out "$PRIMO_WORKDIR/results/arithmetic-stream-$SLURM_ARRAY_JOB_ID/case-$SLURM_ARRAY_TASK_ID"
