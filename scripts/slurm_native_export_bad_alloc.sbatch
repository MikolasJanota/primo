#!/usr/bin/env bash
#SBATCH --job-name=primo-export-bad-alloc
#SBATCH --array=0-1%2
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%A-%a.out
#SBATCH --error=logs/%x-%A-%a.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified native workspace}"
: "${PRIMO_EXPECTED_GIT:?qualified native revision}"
: "${PRIMO_NATIVE_SELECTION:?frozen remaining native selection}"
: "${PRIMO_NATIVE_SAVED:?saved source root}"
cd "$PRIMO_WORKDIR"
out="$PWD/results/native-export-bad-alloc-$SLURM_ARRAY_JOB_ID/case-$SLURM_ARRAY_TASK_ID"
mkdir -p "$out"
command -v gdb > "$out/debugger.txt"
gdb --version >> "$out/debugger.txt"
source=$(python3 - "$PRIMO_NATIVE_SELECTION" "$PRIMO_NATIVE_SAVED" "$SLURM_ARRAY_TASK_ID" <<'PY'
import hashlib
import json
import pathlib
import sys
selection, saved, task = sys.argv[1:]
case = json.loads(pathlib.Path(selection).read_text())["cases"][(18, 19)[int(task)]]
assert case["index"] == (3, 488)[int(task)]
root = pathlib.Path(saved).resolve()
source = (root / case["saved_source"]).resolve()
assert source.is_relative_to(root)
assert hashlib.sha256(source.read_bytes()).hexdigest() == case["case"]["input_sha256"]
print(source)
PY
)
build-slurm-rel/primo --version > "$out/native-version.txt"
grep -Fx "git: $PRIMO_EXPECTED_GIT" "$out/native-version.txt"
sha256sum build-slurm-rel/primo "$source" > "$out/identities.sha256"
export DEBUGINFOD_URLS=
# Stop at the allocation exception before cleanup can replace its diagnostic.
# GDB owns the inferior; quitting a stopped batch run kills that inferior.
gdb --quiet --nx --batch \
  -ex 'set pagination off' -ex 'set confirm off' \
  -ex 'set exec-wrapper prlimit --as=5368709120 --cpu=unlimited --fsize=unlimited --' \
  -ex 'catch throw std::bad_alloc' -ex run -ex 'bt 40' \
  -ex 'info proc status' -ex quit \
  --args "$PWD/build-slurm-rel/primo" --quiet --stats \
  --export-cnf-reduction=core --export-cnf /dev/null "$source" \
  > "$out/stack.txt" 2>&1
