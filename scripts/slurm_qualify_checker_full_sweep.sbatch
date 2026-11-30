#!/usr/bin/env bash
#SBATCH --job-name=primo-checker-full-qualification
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=00:05:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
: "${CHECKER_FULL_WORKFLOW:?staged candidate workflow}"
: "${CHECKER_FULL_ARTIFACTS:?saved arithmetic outputs}"
: "${PRIMO_WORKDIR:?qualified workspace}"
out="$PRIMO_WORKDIR/results/checker-full-qualification-$SLURM_JOB_ID"
mkdir "$out"
python3 -m unittest discover -s "$CHECKER_FULL_WORKFLOW/tests/python" \
  -p 'test_checker*.py' > "$out/tests.out" 2> "$out/tests.err"
python3 - "$CHECKER_FULL_WORKFLOW" "$CHECKER_FULL_ARTIFACTS" \
  "${CHECKER_FULL_SELECTION:-$CHECKER_FULL_WORKFLOW/benchmarks/checker-regressions/checker-full-20261126}" \
  "${CHECKER_FULL_WORKSPACE_ARTIFACTS:-}" > "$out/inputs.json" <<'PY'
import json,sys
from pathlib import Path
workflow,saved,root=map(Path,sys.argv[1:4])
workspace=Path(sys.argv[4]) if sys.argv[4] else None
selection=json.loads((root/'selection.json').read_text())
fallback=json.loads((root/'fallback.json').read_text())['rows']
plan=json.loads((root/'plan.json').read_text())['workers']
assert sorted(i for shard in plan for i in shard)==list(range(len(selection['cases'])))
for case in selection['cases']:
    if case['mode']=='proof':
        artifacts=saved
        if case.get('artifact_set','saved')=='workspace-results':
            assert workspace is not None,'missing workspace artifact root'
            artifacts=workspace
        else:
            assert case.get('artifact_set','saved')=='saved','unknown artifact set'
        for kind in ('native','statement'):
            record=case[kind]; path=(artifacts/record['path']).resolve()
            assert path.is_relative_to(artifacts.resolve()),case['name']
            assert path.is_file() and path.stat().st_size==record['bytes'],case['name']
    else:
        row=fallback[case['fallback_index']]
        path=saved/'full-arithmetic-certificates-365550'/row['logic']/f"shard-{row['shard']}"/'run'/f"{row['index']:03d}"/'input.smt2'
        assert path.is_file(),case['name']
print(json.dumps({'cases':len(selection['cases']),'workers':len(plan),**selection['counts']}))
PY
printf '%s\n' "$SLURM_JOB_ID" > "$out/FINISHED"
