#!/bin/bash
# Each original statement is a conjunction of flat clauses. No proof assumptions
# or restrictions are added to the statement given to the independent checkers.
set -eu
: "${SLURM_JOB_ID:?}" "${Z3:?}" "${CARCARA:?}"
out=$1
mkdir "$out"
for d in 2 3 4; do
  for n in "$d" "$((d+1))"; do
    src="$out/$d-$n.smt2"
    python3 - "$d" "$n" >"$src" <<'PY'
import itertools
import sys

d, n = map(int, sys.argv[1:])
print("(set-logic QF_UF)\n(declare-sort U 0)")
for prefix, size in (("v", d), ("x", n)):
    for i in range(size):
        print(f"(declare-const {prefix}{i} U)")
    for i, j in itertools.combinations(range(size), 2):
        print(f"(assert (not (= {prefix}{i} {prefix}{j})))")
for i in range(n):
    print("(assert (or", *(f"(= x{i} v{j})" for j in range(d)), "))")
print("(check-sat)")
PY
    expected=sat
    if test "$n" -gt "$d"; then expected=unsat; fi
    test "$(timeout 20 "$Z3" "$src")" = "$expected"
    for mode in weak exchange; do
      echo "width=$d terms=$n mode=$mode expected=$expected"
      file="$out/$d-$n-$mode"
      timeout 45 build-slurm-rel/primo_alethe_lrat_tests "--$mode" "$src" >"$file"
      if test "$expected" = sat; then
        test "$(cat "$file")" = sat
        continue
      fi
      timeout 45 "$CARCARA" check --strict-parsing "$file" "$src"
      wc -lc "$file"
    done
  done
done
