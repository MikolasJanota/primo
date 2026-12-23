#!/bin/bash
# Run from the Primo workspace on SLURM. Test candidates stay in the job directory.
set -eu
: "${SLURM_JOB_ID:?}" "${CARCARA:?}" "${Z3:?}"
test_bin=build-slurm-rel/primo_alethe_lrat_tests
out=$1
mkdir "$out"
check_case() {
  local mode=$1 src=$2 expected=$3 applications=$4
  local proof="$out/$(basename "$src" .smt2)-$mode.alethe"
  test "$(timeout 15 "$Z3" "$src")" = "$expected"
  timeout 45 "$test_bin" "--$mode" "$src" >"$proof"
  if test "$expected" = sat; then
    test "$(cat "$proof")" = sat
    mv "$proof" "$proof.verdict"
    return
  fi
  test "$(grep -c ':rule forall_inst ' "$proof")" = "$applications"
  timeout 60 "$CARCARA" check --strict-parsing "$proof" "$src"
  sha256sum "$src" "$proof"
  wc -lc "$proof"
}
fixtures=tests/fixtures/symmetry
sed '/^(assert (not (p z)))/d' "$fixtures/shared.smt2" >"$out/sat.smt2"
for mode in exchange weak; do
  check_case "$mode" "$fixtures/predicate.smt2" unsat 3
  check_case "$mode" "$out/sat.smt2" sat 0
done
check_case weak "$fixtures/shared.smt2" unsat 7
check_case exchange "$fixtures/shared.smt2" unsat 13

# Replacing the second application by the identity must leave its written
# substituted conclusion unjustified. Keep all other bytes unchanged.
proof="$out/shared-exchange.alethe"
python3 - "$proof" "$out/wrong-swap.alethe" <<'PY'
import sys
from pathlib import Path

lines = Path(sys.argv[1]).read_text().splitlines(keepends=True)
indices = [i for i, line in enumerate(lines) if ":rule forall_inst " in line]
a, b = indices[:2]
prefix, old = lines[b].split(":args ")
replacement = lines[a].split(":args ")[1]
if replacement == old:
    raise RuntimeError("the first two instances did not exchange arguments")
lines[b] = prefix + ":args " + replacement
Path(sys.argv[2]).write_text("".join(lines))
PY
reject() {
  local status=0
  timeout 60 "$CARCARA" check --strict-parsing "$1" "$2" >"$3" 2>&1 || status=$?
  test "$status" = 1
  grep -Fx invalid "$3"
}
reject "$out/wrong-swap.alethe" "$fixtures/shared.smt2" "$out/wrong-swap.log"
reject "$proof" "$out/sat.smt2" "$out/wrong-challenge.log"
