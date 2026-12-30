#!/bin/bash
# Paired serialization and replay measurements, one sample per size.
# Use the same v62 build and challenge for the old and new exporters.
set -eu
: "${SLURM_JOB_ID:?}" "${BASELINE:?}" "${PRIMO:?}" "${UM:?}" "${AX:?}" "${CARCARA:?}" "${CADICAL:?}"
suite=$(cd "$(dirname "$0")" && pwd)
mkdir "$1"
cd "$1"
echo 'pairs,writer,phase,seconds,peak_kib' >resources.csv
measure() {
  python3 - "$n,$writer,$1" "${@:2}" <<'PYTHON'
import resource
import subprocess
import sys
import time

start = time.monotonic()
subprocess.run(sys.argv[2:], check=True, timeout=90)
elapsed = time.monotonic() - start
peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
with open("resources.csv", "a") as out:
    print(sys.argv[1], f"{elapsed:.6f}", peak, sep=",", file=out)
PYTHON
}
echo 'pairs,writer,steps,applications,and_pos,guard_projections,proof_bytes,certificate_bytes' >sizes.csv
for n in 2 3 4 8 16; do
  bash "$suite/generate_nested.sh" "$n" unsat >"$n.smt2"
  "$UM/smt/build-typed-challenge" "$AX" "$n.smt2" "$n.umd" --typed-source
  for writer in old new; do
    exe=$BASELINE
    if test "$writer" = new; then exe=$PRIMO; fi
    file=$n-$writer
    measure export "$exe" --uf-symmetry-breaking --export-alethe "$file.alethe" "$n.smt2"
    measure carcara "$CARCARA" check --strict-parsing "$file.alethe" "$n.smt2"
    measure translate "$UM/smt/translate-typed-uf" --bool-lemmas "$n.smt2" "$file.alethe" \
      "$n.umd" "$file.ump"
    measure kernel "$UM/check-solution" "$n.umd" "$file.ump"
    awk -v prefix="$n,$writer" -v bytes="$(wc -c <"$file.alethe")" -v cert="$(wc -c <"$file.ump")" '
      /^\(step / {steps++} /:rule forall_inst / {apps++}
      /:rule and_pos / {pos++} /:rule and :premises \(guard/ {proj++}
      END {print prefix "," steps "," apps "," pos+0 "," proj+0 "," bytes "," cert}
    ' "$file.alethe" >>sizes.csv
  done
  cmp "$n-old.ump" "$n-new.ump"
  test "$(wc -c <"$n-new.alethe")" -lt "$(wc -c <"$n-old.alethe")"
done
sha256sum *.smt2 *.alethe *.ump *.umd >SHA256SUMS
cat sizes.csv
