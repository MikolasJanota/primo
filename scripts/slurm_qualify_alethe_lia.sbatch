#!/usr/bin/env bash
#SBATCH --job-name=primo-alethe-lia
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=00:28:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -euo pipefail
: "${PRIMO_WORKDIR:?qualified Primo workspace}"
: "${PRIMO_SAT_SOLVER:?LRAT-capable CaDiCaL}"
: "${CARCARA:?independent Alethe checker}"
: "${QF_LIA_ROOT:?qualified QF_LIA corpus}"
: "${PRIMO_CXX_HEADER_MANIFEST:?matching native headers}"
cd "$PRIMO_WORKDIR"
queue="$PWD/contrib/patches/micromath/alethe-real-uf-v12"
out="$PWD/results/alethe-$SLURM_JOB_ID"
mkdir -p "$out"
(cd "$queue" && sha256sum -c SHA256SUMS)
tar xzf "$queue/recovery.git.tar.gz" -C "$out"
git clone -q "$out/recovery.git" "$out/um"
git -C "$out/um" rev-parse HEAD > "$out/um.revision"
c_headers=
while IFS= read -r root; do
  if [[ -f "$root/stdio.h" || -f "$root/bits/libc-header-start.h" || -f "$root/stdarg.h" ]]; then
    c_headers="${c_headers:+$c_headers:}$root"
  fi
done < "$PRIMO_CXX_HEADER_MANIFEST"
export C_INCLUDE_PATH="$c_headers"
make -C "$out/um" -j4 CPPFLAGS="-I. -Isat -I$PWD/contrib/local/include" LDFLAGS="-L$PWD/contrib/local/lib" \
  build-axioms smt/build-lia-challenge smt/prove-lia smt/build-lra-challenge smt/prove-lra smt/build-challenge smt/prove-cnf smt/prove-lrat check-solution > "$out/um.build" 2>&1
python3 scripts/qualify_alethe_lia.py --solver "$PWD/build-slurm-rel/primo" \
  --um "$out/um" --cadical "$PRIMO_SAT_SOLVER" --carcara "$CARCARA" \
  --out "$out/comparison" \
  --medium "$QF_LIA_ROOT/rings/ring_2exp10_4vars_3ite_unsat.smt2" \
  --medium "$QF_LIA_ROOT/rings/ring_2exp14_4vars_3ite_unsat.smt2"
