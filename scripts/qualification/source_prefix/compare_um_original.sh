#!/usr/bin/env bash
# Reproduce the two same-file comparisons and the changed-statement controls.
set -eu
if [[ $# != 8 ]]; then
    echo "Usage: $0 UM CARCARA Z3 AXIOMS ORIGINAL SHORT DEFAULT NEW_OUTPUT_DIR" >&2
    exit 2
fi
um=$(realpath "$1")
car=$(realpath "$2")
z3=$(realpath "$3")
axioms=$(realpath "$4")
src=$(realpath "$5")
short=$(realpath "$6")
default=$(realpath "$7")
mkdir "$8"
cd "$8"
check() {
    local expected=$1 rc=0
    shift
    printf '%q ' "$@"
    echo
    timeout 60 "$@" || rc=$?
    echo "exit=$rc"
    [[ $rc == "$expected" ]]
}
sha256sum "$um"/{smt/build-lra-challenge,smt/prove-lra,check-solution} "$car" "$z3"
check 0 "$um/smt/build-lra-challenge" "$axioms" "$src" original.umd
sha256sum -c <<HASHES
17430e37dea77fb88617cfed18525daca8d0e771e796cf7ccb1b19757befdb96  $src
191f86b4f9ea4c0d9d746ab757011c06d2e5d36d51369db5cbd7c2482fe74e63  original.umd
bd888f7bb6f9a38110a68a0e6754bdd2dba0b672a245d3daeb4fe3fdaf439954  $short
70eaf1a932672fe9eaca6b8e12ddf7a56e9e7677264f0ff6c828bc0889da5725  $default
HASHES
sed -e 's/(assert (not (= x x)))/(assert (= x x))/' -e 's/:status unsat/:status sat/' "$src" > changed.smt2
[[ $("$z3" changed.smt2) == sat ]]
check 0 "$um/smt/build-lra-challenge" "$axioms" changed.smt2 changed.umd
for name in short default; do
    file=$short
    if [[ $name == default ]]; then file=$default; fi
    check 0 "$car" check --allow-int-real-subtyping --expand-let-bindings "$file" "$src"
    check 0 "$um/smt/prove-lra" original.umd "$file" "$name.ump" --alethe --cadical /nonexistent
    check 0 "$um/check-solution" original.umd "$name.ump"
    sed '$d' "$file" > "$name.incomplete"
    check 1 "$um/smt/prove-lra" original.umd "$name.incomplete" incomplete.ump --alethe --cadical /nonexistent
    check 1 "$um/smt/prove-lra" changed.umd "$file" changed.ump --alethe --cadical /nonexistent
    check 1 "$um/check-solution" changed.umd "$name.ump"
done
sha256sum original.umd changed.smt2 changed.umd short.ump default.ump
