#!/usr/bin/env bash
#SBATCH --job-name=primo-um-heaptrack-analysis
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
: "${UM_PROFILE_RESULTS:?completed standard profiler results}"
: "${UM_PROFILE_TOOLS:?private profiler tools}"
export DEBUGINFOD_URLS=
export LD_LIBRARY_PATH="$UM_PROFILE_TOOLS/usr/lib64${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
out="$UM_PROFILE_RESULTS/heaptrack"
ldd "$UM_PROFILE_TOOLS/usr/bin/heaptrack_print" > "$out/analysis-libraries.txt"
prlimit --as=5368709120 --cpu=unlimited --fsize=unlimited -- \
  "$UM_PROFILE_TOOLS/usr/bin/heaptrack_print" --file "$out/interpreted.gz" \
  --merge-backtraces=0 --peak-limit=50 --print-leaks=0 \
  --print-allocators=0 --print-temporary=0 \
  --flamegraph-cost-type=peak --print-flamegraph "$out/peak.stacks" \
  > "$out/report-peaks.txt" 2> "$out/analysis-peaks.err"
for mode in heaptrack massif-pages; do
  if [[ ( "$mode" == heaptrack || -f "$UM_PROFILE_RESULTS/$mode/FINISHED" ) && \
        -f "$UM_PROFILE_RESULTS/$mode/producer.err" ]]; then
    gzip -n "$UM_PROFILE_RESULTS/$mode/producer.err"
  fi
done
printf '%s\n' "$SLURM_JOB_ID" > "$out/ANALYSIS_FINISHED"
