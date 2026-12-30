#!/bin/bash
# Run from a private uM v62 build on SLURM. Keep the unchanged inputs
# and all three artifacts for independent replay.
set -eu
: "${SLURM_JOB_ID:?}" "${CADICAL:?}" "${CARCARA:?}" "${PRIMO:?}" "${Z3:?}" "${AX:?}"
suite=$(dirname "$0")
out=$1
mkdir "$out"
export REAL_CADICAL=$CADICAL CALLS="$out/calls"
cat >"$out/count" <<'SH'
#!/bin/bash
echo solve >>"$CALLS"
exec "$REAL_CADICAL" "$@"
SH
chmod +x "$out/count"
for n in 2 3 4 8 16;do
  src="$out/$n.smt2" proof="$out/$n.alethe" ch="$out/$n.umd" cert="$out/$n.ump"
  bash "$suite/generate_nested.sh" "$n" unsat >"$src"
  test "$("$Z3" "$src")" = unsat
  : >"$CALLS"
  CADICAL="$out/count" "$PRIMO" --uf-symmetry-breaking --export-alethe "$proof" "$src"
  test "$(wc -l <"$CALLS")" = 1
  test "$(grep -c '^(anchor ' "$proof")" = "$((2*(n+1)))"
  test "$(grep -c ':rule subproof ' "$proof")" = "$((n+1))"
  test "$(grep -c ':rule and :premises (guard' "$proof")" = "$((3*n*(n+1)))"
  if grep -q ':rule and_pos ' "$proof"; then exit 1; fi
  test "$(grep -c ':rule forall_inst ' "$proof")" = "$((2*n+1))"
  "$CARCARA" check --strict-parsing "$proof" "$src"
  smt/build-typed-challenge "$AX" "$src" "$ch" --typed-source
  smt/translate-typed-uf --bool-lemmas "$src" "$proof" "$ch" "$cert"
  ./check-solution "$ch" "$cert"
  wc -lc "$proof" "$cert"
  sha256sum "$proof" "$cert"
done

reject() {
  local status=0
  "$@" >"$out/error" 2>&1 || status=$?
  tail -3 "$out/error"
  test "$status" = 1
  test ! -e "$out/bad"
  if grep -Eq 'Sanitizer|runtime error:' "$out/error"; then exit 1; fi
}
src="$out/2.smt2" proof="$out/2.alethe" ch="$out/2.umd"
# Damage the actual branch trace, then the substitution inside an anchor.
sed '0,/:premises (s3 s7)/s//:premises (s3 s14)/' "$proof" >"$out/pivot"
sed '0,/:rule forall_inst /s/\(:rule forall_inst :args .*\)false/\1true/' "$proof" >"$out/substitution"
for file in "$out/pivot" "$out/substitution";do
  if cmp -s "$file" "$proof";then exit 1;fi
  reject "$CARCARA" check --strict-parsing "$file" "$src"
  reject smt/translate-typed-uf --bool-lemmas "$src" "$file" "$ch" "$out/bad"
done
bash "$suite/generate_nested.sh" 2 sat >"$out/sat.smt2"
test "$("$Z3" "$out/sat.smt2")" = sat
smt/build-typed-challenge "$AX" "$out/sat.smt2" "$out/sat.umd" --typed-source
reject ./check-solution "$out/sat.umd" "$out/2.ump"
reject smt/translate-typed-uf --bool-lemmas "$src" "$proof" "$out/sat.umd" "$out/bad"
bash "$suite/generate_nested.sh" 17 unsat >"$out/large.smt2"
reject "$PRIMO" --uf-symmetry-breaking --export-alethe "$out/bad" "$out/large.smt2"
reject env CADICAL=/bin/false "$PRIMO" --uf-symmetry-breaking --export-alethe "$out/bad" "$src"
echo "Nested checks passed"
