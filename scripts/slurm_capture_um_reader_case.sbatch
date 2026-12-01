#!/usr/bin/env bash
#SBATCH --job-name=primo-um-reader-case-capture
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified native workspace}"
: "${UM_READER_WORKFLOW:?frozen capture workflow}"
: "${UM_READER_SELECTION:?full-sweep selection directory}"
: "${UM_READER_SAVED:?original saved arithmetic root}"
: "${UM_READER_ORIGINAL:?original failing result}"
out="$PRIMO_WORKDIR/results/um-reader-case-capture-$SLURM_JOB_ID"
python3 "$UM_READER_WORKFLOW/scripts/capture_um_logic_inputs.py" \
  --selection "$UM_READER_SELECTION/selection.json" \
  --fallback "$UM_READER_SELECTION/fallback.json" \
  --saved "$UM_READER_SAVED/full-arithmetic-certificates-365550" \
  --original "$UM_READER_ORIGINAL/summary.json" --index 1394 \
  --solver "$PRIMO_WORKDIR/build-slurm-rel/primo" --out "$out"
printf '%s\n' "$SLURM_JOB_ID" > "$out/FINISHED"
