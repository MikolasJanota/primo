#!/usr/bin/env bash
#SBATCH --job-name=primo-um-memory-profile
#SBATCH --array=0-1%2
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%A-%a.out
#SBATCH --error=logs/%x-%A-%a.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified workspace}"
: "${UM_PROFILE_WORKFLOW:?frozen profiling workflow}"
: "${UM_PROFILE_CHECKER:?qualified uM checkout}"
: "${UM_PROFILE_CHECKER_GIT:?pinned uM revision}"
: "${UM_PROFILE_BUILD_REPORT:?qualified checker build}"
: "${UM_PROFILE_CHALLENGE:?saved matching challenge}"
: "${UM_PROFILE_CERTIFICATE:?validated witness envelope}"
: "${UM_PROFILE_TOOLS:?private standard profiler installation}"
: "${PRIMO_SAT_SOLVER:?qualified SAT executable}"
export DEBUGINFOD_URLS=
export LD_LIBRARY_PATH="$UM_PROFILE_TOOLS/usr/lib64${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
modes=(heaptrack massif-pages)
mode=${modes[$SLURM_ARRAY_TASK_ID]}
out="$PRIMO_WORKDIR/results/um-memory-profile-$SLURM_ARRAY_JOB_ID/$mode"
python3 "$UM_PROFILE_WORKFLOW/scripts/profile_um_memory.py" --mode "$mode" \
  --checker "$UM_PROFILE_CHECKER" --checker-git "$UM_PROFILE_CHECKER_GIT" \
  --build-report "$UM_PROFILE_BUILD_REPORT" --challenge "$UM_PROFILE_CHALLENGE" \
  --certificate "$UM_PROFILE_CERTIFICATE" --cadical "$PRIMO_SAT_SOLVER" \
  --tools "$UM_PROFILE_TOOLS" --out "$out"
if [[ "$mode" == heaptrack ]]; then
  "$UM_PROFILE_TOOLS/usr/bin/heaptrack" --version > "$out/tool-version.txt"
  raw=("$out"/heaptrack.raw.*)
  test "${#raw[@]}" -eq 1
  if [[ "${raw[0]}" == *.zst ]]; then
    decompress=(zstd -dc)
  else
    decompress=(gzip -dc)
  fi
  "${decompress[@]}" "${raw[0]}" |
    prlimit --as=5368709120 --cpu=unlimited --fsize=unlimited -- \
    "$UM_PROFILE_TOOLS/usr/lib64/heaptrack/libexec/heaptrack_interpret" \
    2> "$out/interpret.err" | gzip -c > "$out/interpreted.gz"
  prlimit --as=5368709120 --cpu=unlimited --fsize=unlimited -- \
    "$UM_PROFILE_TOOLS/usr/bin/heaptrack_print" --file "$out/interpreted.gz" \
    --merge-backtraces=0 --peak-limit=50 --print-leaks=0 \
    --print-allocators=0 --print-temporary=0 \
    --flamegraph-cost-type=peak --print-flamegraph "$out/peak.stacks" \
    > "$out/report.txt" 2> "$out/analysis.err"
else
  valgrind --version > "$out/tool-version.txt"
  ms_print "$out/massif.out" > "$out/report.txt"
fi
gzip -n "$out/producer.err"
printf '%s\n' "$SLURM_JOB_ID" > "$out/FINISHED"
