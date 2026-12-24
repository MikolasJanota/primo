# Typed object theorem replay (v61)

This downstream queue starts at upstream base
`c8c99628e1133074274bbe82f8b7e52c086bba3a`. Patches 1 through 34 preserve
v60. Patch 35 specifies the object theorem design. Patch 36 implements
it at `36761ad7882511671f9079b3ec62d9cf37bbceb5` on
`primo/uf-typed-v61`. The kernel, equality axioms and challenge builder
are unchanged from v60. No upstream handoff is recorded.

## Recover the exact checkout

From the Primo root, in Bash, verify the archive and history before building.

```bash
set -eu
q="$PWD/contrib/patches/micromath/uf-typed-v61"
(cd "$q" && sha256sum -c SHA256SUMS)
r=$(mktemp -d)
tar xzf "$q/recovery.git.tar.gz" -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
git -C "$r/um" fsck --full
test "$(git -C "$r/um" rev-parse HEAD)" = "$(tail -1 "$q/revisions.txt")"
test "$(git -C "$r/um" rev-parse HEAD~36)" = "$(head -1 "$q/revisions.txt")"
git -C "$r/um" bundle verify "$q/pending.bundle"
export UM="$r/um"
```

The bundle requires the base object. The archive supplies the full history.
Applying the patches in `series` order to the base reproduces the tip tree.

## Build and check

Use the Primo checkout containing this queue and its test harness.
The tested reader in `contrib/smtlibc` is unchanged since `410bf5f4`.
Use the ordinary uM C build dependencies on Linux. On a SLURM compute node, export `CARCARA` as the absolute path to
Carcara (tested at `819f309`). Continue in the same shell from the Primo root.

```bash
make -C "$UM" SMTLIBC_DIR="$PWD/contrib/smtlibc" build-axioms check-solution \
  smt/build-typed-challenge smt/translate-typed-uf smt/prove-uf-lemmas
export AX="$r/equality.umd"
"$UM/build-axioms" --fragment equality "$AX"
python3 scripts/qualification/uf_swap/check_objects.py "$r/checked"
```

The final line should read `Accepted 10 rejected 9`. SLURM jobs 605012 and
605041 checked release and ASan/UBSan builds respectively. Sanitizer leak
detection was off. Both also passed the previous Boolean and nested suites.
See Primo's run log entry `uf-object-replay-v61` and
`docs/leads/uf-symmetry-composition.md` for bounds, generated tests and
the remaining coverage limits. The Python harness invokes the C translator
and the independent checker. It makes no proof inferences.
