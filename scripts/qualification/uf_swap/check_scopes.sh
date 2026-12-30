#!/bin/bash
# Exercise the historical v61 failure cases and the lifetime of local labels.
# Run on SLURM from the Primo root, with a fresh output path.
set -eu
: "${SLURM_JOB_ID:?}" "${CARCARA:?}" "${UM:?}" "${AX:?}"
mkdir "$1"
tar xzf docs/evidence/data/uf-boolean-scopes.tar.gz -C "$1"
cd "$1"
for src in pairs sixteen; do
  "$UM/smt/build-typed-challenge" "$AX" "$src.smt2" "$src.umd" --typed-source
  if test "$src" = pairs; then alt=scoped; else alt=project; fi
  for proof in "$src" "$alt"; do
    "$CARCARA" check --strict-parsing "$proof.alethe" "$src.smt2"
    "$UM/smt/translate-typed-uf" --bool-lemmas "$src.smt2" "$proof.alethe" \
      "$src.umd" "$proof.ump"
    "$UM/check-solution" "$src.umd" "$proof.ump"
  done
  cmp "$src.ump" "$alt.ump"
done

# The exact two-pair fixture has a guard named shared and closing step s20.
# Insert an otherwise correct projection after discharge to test visibility.
sed '/^[(]step s20 /a (step escaped (cl (or primo!2x0 primo!2x1)) :rule and :premises (shared) :args (0))' scoped.alethe >escape
sed 's/:discharge (shared)/:discharge (s2)/' scoped.alethe >wrong
sed '/^[(]step s20 /s/(and primo!2x2 primo!2x5)/(and primo!2x5 primo!2x2)/' scoped.alethe >goal
sed '/^[(]assume shared /d' scoped.alethe >missing
sed '/^[(]assume shared /a (assume extra true)' scoped.alethe >extra
sed '/^[(]step s2 /s/:args (0)/:args (1)/' scoped.alethe >index
for file in escape wrong goal missing extra index; do
  if cmp -s "$file" scoped.alethe; then exit 1; fi
  status=0
  "$UM/smt/translate-typed-uf" --bool-lemmas pairs.smt2 "$file" pairs.umd bad.ump \
    >"$file.log" 2>&1 || status=$?
  test "$status" = 1
  test ! -e bad.ump
  if grep -Eq 'Sanitizer|runtime error:' "$file.log"; then exit 1; fi
  grep 'Boolean lemma byte' "$file.log"
done
grep -q 'out-of-scope premise' escape.log
grep -q 'invalid guard discharge' wrong.log
grep -q 'incorrect guard conclusion' goal.log
echo "Scoped checks passed"
