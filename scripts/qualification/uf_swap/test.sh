#!/bin/bash
# Run in a fresh v58 build directory on a SLURM compute node.
set -eu
: "${SLURM_JOB_ID:?}" "${Z3:?}"
test "$("$Z3" original.smt2)" = unsat
test "$("$Z3" control.smt2)" = sat
./build-axioms --fragment equality ax.umd
smt/build-typed-challenge ax.umd original.smt2 ch.umd --typed-source
smt/build-typed-challenge ax.umd control.smt2 sat.umd --typed-source
sha256sum original.smt2 control.smt2 ch.umd sat.umd >inputs.sha256
./swap ch.umd good.ump
test "$(./check-solution ch.umd good.ump)" = "challenge proven"
wc -c good.ump
sha256sum good.ump ./check-solution
reject() {
  local status=0
  "$@" >negative.log 2>&1 || status=$?
  tail -3 negative.log
  test "$status" = 1
}
reject ./swap ch.umd wrong.ump --wrong-swap
grep -Fxq "Logic failure: transitivity requires matching equalities" negative.log
test ! -e wrong.ump
reject ./swap sat.umd sat.ump
grep -Fxq "Logic failure: transitivity requires matching equalities" negative.log
test ! -e sat.ump
reject ./check-solution sat.umd good.ump
grep -Fxq 'invalid solution' negative.log
sha256sum -c inputs.sha256
sha256sum "$Z3"
cat inputs.sha256
echo "original proven, three controls rejected"
