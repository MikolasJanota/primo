#!/bin/bash
#SBATCH --cpus-per-task=1
#SBATCH --time=02:00:00
#SBATCH --mem=9G
set -euo pipefail
ulimit -c 0
ulimit -v 8388608
export PYTHONPATH="$PWD:$PWD/../scripts"
root=${UF_ROOT:?}
solver=$PWD/../build-slurm-rel/primo
case "$1" in
 index)
    source "${UF_TOOLS:?}"
    sha256sum "$solver" "${UF_UM:-../uf45/final}"/{check-solution,build-axioms,smt/*} "$DOLMEN" "$CARCARA" "$CADICAL"
    "$DOLMEN" --version
    python3.11 uf_source_solve.py "$root"
    sha256sum inputs.txt
    ;;
 solve) python3.11 uf_source_solve.py "$root" "$solver" ;;
 signatures) python3.11 uf_source_signatures.py "$root" ;;
 probe)
    source "${UF_TOOLS:?}"
    python3.11 uf_source_probe.py "$root" "$solver"
    ;;
 models|proof)
    source "${UF_TOOLS:?}"
    python3.11 uf_source_audit.py "$1" "$root" "$solver" "${UF_PARENT:?}"
    ;;
 *) exit 2 ;;
esac
