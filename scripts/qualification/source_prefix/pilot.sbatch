#!/usr/bin/env bash
#SBATCH --job-name=prefix-pilot
#SBATCH --cpus-per-task=1
#SBATCH --mem=5G
#SBATCH --time=00:07:00
#SBATCH --array=0-2
#SBATCH --output=logs/%x-%A-%a.log
set -euo pipefail

cd "${PRIMO_WORKDIR:?}"
mapfile -t inputs < benchmarks/qf-lra-source-prefix-pilot.txt
input=${PRIMO_CORPUS:?}/${inputs[SLURM_ARRAY_TASK_ID]}
out=$PWD/results/source-prefix-pilot-$SLURM_ARRAY_JOB_ID/$SLURM_ARRAY_TASK_ID
mkdir -p "$out"
printf '%s\n' "${inputs[SLURM_ARRAY_TASK_ID]}" > "$out/source"
cp -- "$input" "$out/input.smt2"
cd "$out"
um=${PRIMO_PREFIX_UM:?}
solver=$PRIMO_WORKDIR/build-slurm-rel/primo
sha256sum input.smt2 "$solver" "$um/smt/prove-lra" "$um/smt/build-lra-challenge" \
    "$um/check-solution" "$um/build-axioms" "${PRIMO_SPLIT_REFERENCE:?}" "${PRIMO_SAT_SOLVER:?}" > hashes
stage() {
    local name=$1 rc
    shift
    if timeout -k 2 60 "$@" > "$name.log" 2>&1; then
        return 0
    else
        rc=$?
        printf '%s exit %s\n' "$name" "$rc" > result
        exit "$rc"
    fi
}
require_line() {
    if ! grep -Fxq "$2" "$1.log"; then
        printf '%s missing verdict %s\n' "$1" "$2" > result
        exit 1
    fi
}
stage reference "$PRIMO_SPLIT_REFERENCE" -smt2 input.smt2
require_line reference unsat
stage export "$solver" --quiet --export-source-prefix obligations input.smt2
require_line export unsat
stage axioms "$um/build-axioms" --fragment finitary base
stage challenge "$um/smt/build-lra-challenge" base input.smt2 challenge
stage prove "$um/smt/prove-lra" challenge obligations proof --source-prefix --cadical "$PRIMO_SAT_SOLVER"
stage kernel "$um/check-solution" challenge proof
if ! grep -Fq 'challenge proven' kernel.log; then
    echo 'kernel missing verdict' > result
    exit 1
fi
echo verified > result
