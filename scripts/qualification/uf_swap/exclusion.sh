#!/bin/bash
set -eu
: "${SLURM_JOB_ID:?}" "${Z3:?}"
test "$("$Z3" exclusion.smt2)" = unsat
test "$("$Z3" coincident.smt2)" = sat
: "${PRIMO:?}" "${CARCARA:?}"
sha256sum "$PRIMO" "$CARCARA" ./check-solution
check_count() {
  local source=$1 answer=$2 count=$3
  shift 3
  "$PRIMO" --quiet --stats --uf-symmetry-breaking --preprocessing-mode=basic "$@" "$source" >stats 2>&1
  grep -Fx "$answer" stats
  grep -Fx ":preprocessing.uf-symmetry.constraints $count" stats
}
check_count exclusion.smt2 unsat 1
check_count exclusion.smt2 unsat 1 --no-finite-domain-value-precedence
check_count coincident.smt2 sat 0
smt/build-typed-challenge ax.umd exclusion.smt2 ex.umd --typed-source
smt/build-typed-challenge ax.umd coincident.smt2 co.umd --typed-source
sha256sum exclusion.smt2 coincident.smt2 ex.umd co.umd >ex.sha256
./swap ex.umd ex.ump --exclusion
test "$(./check-solution ex.umd ex.ump)" = "challenge proven"
wc -c ex.ump
sha256sum ex.ump
reject() {
  local status=0
  "$@" >negative.log 2>&1 || status=$?
  tail -2 negative.log
  test "$status" = 1
}
reject ./swap ex.umd bad-swap.ump --exclusion --wrong-swap
grep -Fq "implication premise mismatch" negative.log
test ! -e bad-swap.ump
reject ./swap co.umd missing.ump --exclusion
grep -Fq "assertion count" negative.log
test ! -e missing.ump
reject ./check-solution co.umd ex.ump
test "$("$CARCARA" check --strict-parsing exclusion.alethe exclusion.smt2)" = valid
sed '/^(step i1 /s/:args ((= b t) (= a t))/:args ((= a t) (= b t))/' exclusion.alethe >bad.alethe
reject "$CARCARA" check bad.alethe exclusion.smt2
grep -Fq "checking failed on step i1 with rule forall_inst" negative.log
reject "$CARCARA" check exclusion.alethe coincident.smt2
sha256sum -c ex.sha256
cat ex.sha256
echo 'Two-value checks passed'
