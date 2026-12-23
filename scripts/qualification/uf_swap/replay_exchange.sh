#!/bin/bash
# Run on SLURM from Primo after both positive Carcara checks. UM and AX are
# the absolute paths to the private typed build and the equality axioms.
set -eu
: "${SLURM_JOB_ID:?}" "${UM:?}" "${AX:?}"
fixtures=$PWD/tests/fixtures/symmetry
exchange=$(realpath "$1")
pigeon=$(realpath "$2")
mkdir "$3"
dest=$(realpath "$3")
cd "$UM"
failed=0
for case_id in predicate shared 2-3 3-4 4-5; do
  case "$case_id" in
    *-*) src="$pigeon/$case_id.smt2"; prefix="$pigeon/$case_id"; ext="" ;;
    *) src="$fixtures/$case_id.smt2"; prefix="$exchange/$case_id"; ext=".alethe" ;;
  esac
  challenge="$dest/$case_id.umd"
  smt/build-typed-challenge "$AX" "$src" "$challenge" --typed-source
  sha256sum "$src" "$challenge"
  for mode in weak exchange; do
    name=$case_id-$mode
    proof=$prefix-$mode$ext
    cert=$dest/$name.ump
    sha256sum "$proof"
    status=0
    timeout 45 smt/translate-typed-uf --bool-lemmas "$src" "$proof" "$challenge" "$cert" \
      >"$dest/$name.log" 2>&1 || status=$?
    if test "$status" != 0; then
      test ! -e "$cert"
      echo "$name translation=$status kernel=not-run"
      head -n1 "$dest/$name.log"
      failed=1
      continue
    fi
    timeout 45 ./check-solution "$challenge" "$cert" >"$dest/$name.kernel" 2>&1 || status=$?
    echo "$name translation=0 kernel=$status"
    if test "$status" != 0 || ! grep -Fxq 'challenge proven' "$dest/$name.kernel"; then
      failed=1
    fi
  done
done
exit "$failed"
