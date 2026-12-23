#!/bin/bash
# Run from a private v59 build with swap.mk, on a SLURM compute node.
set -eu
: "${SLURM_JOB_ID:?}" "${Z3:?}" "${PRIMO:?}"
./build-axioms --fragment equality nested.umd
generate() {
  local i rows="" goals="" p q r arrow
  echo '(set-logic QF_UF)'
  echo '(declare-sort U 0)'
  for ((i=1;i<=$1;i++));do
    for name in a second t u;do echo "(declare-const $name$i U)";done
    p="(= a$i t$i)" q="(= second$i t$i)" r="(= t$i u$i)"
    arrow="(=> $q $r)"
    if [[ $2 == sat && $i == 1 ]];then arrow="(=> $p $r)";fi
    rows+=" (and (and (or $p $q) (and (=> $p $r) $arrow)) (not (= a$i second$i)))"
    goals+=" $r"
  done
  if (( $1 > 1 )); then rows="(and$rows)"; goals="(and$goals)";fi
  echo "(assert (and $rows (not $goals)))"
  echo '(check-sat)'
}
reject() {
  local reason=$1 status=0
  shift
  "$@" >negative.log 2>&1 || status=$?
  test "$status" = 1
  grep -F "$reason" negative.log
  test ! -e bad.ump
}
if (( $# == 0 )); then set -- 1 2 3 4 8 16 32 64; fi
for n in "$@"; do
  [[ $n =~ ^[1-9][0-9]?$ ]] && (( n <= 64 )) || exit 2
  echo "testing=$n"
  generate "$n" unsat >"n$n.smt2"
  test "$(timeout 30 "$Z3" "n$n.smt2")" = unsat
  "$PRIMO" --quiet --stats --uf-symmetry-breaking --preprocessing-mode=basic "n$n.smt2" >stats 2>&1
  grep -Fx unsat stats
  # With a single row Basic reports no symmetry. Keep this case as
  # a substitution control, separate from the multi-group detector tests.
  expected=$n
  if (( n == 1 )); then expected=0; fi
  grep -Fx ":preprocessing.uf-symmetry.constraints $expected" stats
  grep -Fx ":preprocessing.uf-symmetry.accepted-sets $expected" stats
  smt/build-typed-challenge nested.umd "n$n.smt2" "n$n.umd" --typed-source
  sha256sum "n$n.smt2" "n$n.umd" >inputs.sha256
  MICROMATH_EXPORT_PROFILE=1 ./swap "n$n.umd" "n$n.ump" --nested
  test "$(./check-solution "n$n.umd" "n$n.ump")" = "challenge proven"
  echo "verified=$n"
  wc -c "n$n.ump"
  sha256sum "n$n.ump"
  reject "swapped refutation mismatch" ./swap "n$n.umd" bad.ump --nested --wrong-swap
  sha256sum -c inputs.sha256
  generate "$n" sat >"s$n.smt2"
  test "$(timeout 30 "$Z3" "s$n.smt2")" = sat
  test "$("$PRIMO" --quiet --uf-symmetry-breaking --preprocessing-mode=basic "s$n.smt2")" = sat
  smt/build-typed-challenge nested.umd "s$n.smt2" "s$n.umd" --typed-source
  reject "invalid solution" ./check-solution "s$n.umd" "n$n.ump"
done
echo 'Nested substitutions passed'
