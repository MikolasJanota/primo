#!/bin/bash
# Run from the Primo repository root on a compute node.
set -eu
: "${SLURM_JOB_ID:?}" "${CARCARA:?}"
src=tests/fixtures/symmetry/specialization.smt2
proof=tests/fixtures/symmetry/specialization.alethe
out=$1
mkdir "$out"
check() {
  timeout 15 "$CARCARA" check --strict-parsing "$1" "$2"
}
check "$proof" "$src" >"$out/positive.log"
grep -Fx valid "$out/positive.log"
reject() {
  local status=0
  check "$2" "$3" >"$out/$1.log" 2>&1 || status=$?
  test "$status" = 1
  grep -Fx invalid "$out/$1.log"
}
# Use a previously declared object of the right sort but change only the
# instantiation argument. The written conclusion still names a.
sed '/^(declare-const a U)/a (declare-const b U)' "$src" >"$out/two.smt2"
check "$proof" "$out/two.smt2" >"$out/two.log"
grep -Fx valid "$out/two.log"
sed 's/:args (a)/:args (b)/' "$proof" >"$out/swap.alethe"
reject swap "$out/swap.alethe" "$out/two.smt2"
sed 's/:premises (local t)/:premises (local h)/' "$proof" >"$out/scope.alethe"
reject scope "$out/scope.alethe" "$src"
sed 's/:premises (j lemma bad)/:premises (j lemma truth)/' "$proof" >"$out/pivot.alethe"
reject pivot "$out/pivot.alethe" "$src"
sed 's/(assert .*/(assert (= (f a) (f a)))/' "$src" >"$out/sat.smt2"
reject challenge "$proof" "$out/sat.smt2"
