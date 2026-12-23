#!/bin/bash
set -eu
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
generate "$@"
