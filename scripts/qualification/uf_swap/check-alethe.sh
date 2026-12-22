#!/bin/bash
# Run from the directory containing the two fixtures on a compute node.
set -eu
: "${SLURM_JOB_ID:?}" "${CARCARA:?}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
sha256sum "$CARCARA" swap.alethe original.smt2
test "$("$CARCARA" check --strict-parsing swap.alethe original.smt2)" = valid
"$CARCARA" elaborate swap.alethe original.smt2 >"$work/log"
test "$(head -1 "$work/log")" = valid
tail -n +2 "$work/log" >"$work/expanded"
test "$("$CARCARA" check --check-granularity elaborated "$work/expanded" original.smt2)" = valid
wc -lc "$work/expanded"
reject() {
  local code=0
  "$CARCARA" check "$work/bad" original.smt2 >"$work/out" 2>&1 || code=$?
  test "$code" = 1
  grep -F "checking failed on step $1 with rule $2" "$work/out"
}
sed '/^(step i1 /s/:args ((= y one) (= x one))/:args ((= x one) (= y one))/' swap.alethe >"$work/bad"
reject i1 forall_inst
sed '/^(step s5 /s/s3 s4/s3/' swap.alethe >"$work/bad"
reject s5 resolution
echo 'Both checks passed and both mutations were rejected'
