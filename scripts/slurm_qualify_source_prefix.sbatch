#!/usr/bin/env bash
#SBATCH --job-name=primo-prefix
#SBATCH --cpus-per-task=4
#SBATCH --mem=6G
#SBATCH --time=00:20:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
cd "${PRIMO_WORKDIR:?qualified Primo workspace}"
queue=$PWD/contrib/patches/micromath/source-prefix-v13
out=$PWD/results/source-prefix-$SLURM_JOB_ID
mkdir -p "$out"
(cd "$queue" && sha256sum -c SHA256SUMS)
tar xzf "$queue/recovery.git.tar.gz" -C "$out"
git clone -q --no-local "$out/recovery.git" "$out/um"
git -C "$out/um" rev-parse HEAD > "$out/um.revision"
headers=
while IFS= read -r h; do
  if [[ -f "$h/stdio.h" || -f "$h/bits/libc-header-start.h" || -f "$h/stdarg.h" ]]; then
    headers="${headers:+$headers:}$h"
  fi
done < "${PRIMO_CXX_HEADER_MANIFEST:?matching headers}"
export C_INCLUDE_PATH="$headers"
make -C "$out/um" -j4 CPPFLAGS="-I. -Isat -I$PWD/contrib/local/include" LDFLAGS="-L$PWD/contrib/local/lib" \
  build-axioms smt/prove-lra smt/build-lra-challenge check-solution > "$out/build.log" 2>&1
python3 scripts/qualify_source_prefix.py --solver "$PWD/build-slurm-rel/primo" --um "$out/um" \
  --cadical "${PRIMO_SAT_SOLVER:?LRAT-capable CaDiCaL}" --out "$out/fixtures"
