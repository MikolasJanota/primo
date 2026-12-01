#!/usr/bin/env bash
#SBATCH --job-name=um-seven
#SBATCH --array=0-6
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=0
#SBATCH --output=logs/%x-%A-%a.out
#SBATCH --error=logs/%x-%A-%a.err
set -euo pipefail
indices=(427 1139 1163 1489 1513 1586 1609)
i=${indices[$SLURM_ARRAY_TASK_ID]}
out=$PWD/results/um-seven-$SLURM_ARRAY_JOB_ID/$i
mkdir -p "$out"
s=$PWD/results/um-reader-workflow-20261201/scripts
sel=$PWD/results/um-upstream-full-workflow-20261130/benchmarks/checker-regressions/checker-upstream-full-20261130/selection
orig=$PWD/results/checker-upstream-full-479346/case-$i
python3 "$s/capture_um_logic_inputs.py" --selection "$sel/selection.json" --fallback "$sel/fallback.json" --saved "$HOME/primo-lia-export-20261105/results/full-arithmetic-certificates-365550" --original "$orig/summary.json" --index "$i" --solver "$PWD/build-slurm-rel/primo" --out "$out/capture"
args=(--challenge "$orig/challenge.umd" --certificate "$out/capture/um-certificate.sexp" --cadical "$HOME/primo-micromath-20261103/cadical/build/cadical" --logic lia)
python3 "$s/replay_um_saved_pair.py" "${args[@]}" --checker "$HOME/um-reader-fix-0f8f99a" --checker-git 0f8f99ad3dc06cb29d5a8b65e4326f75f117af1b --build-report "$PWD/results/um-reader-fix-481382" --out "$out/patched"
if ! grep -Fq 'out of memory reading input line' "$out/patched/producer.err"; then
  python3 "$s/replay_um_saved_pair.py" "${args[@]}" --checker "$HOME/um-reader-probe-20261201" --checker-git e43fd815e257b2405b234774fa4fa02ae89c8d3d --build-report "$PWD/results/um-reader-probe-build-481302" --out "$out/observer"
fi
