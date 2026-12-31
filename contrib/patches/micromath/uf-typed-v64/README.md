# Projected object proofs (v64)

Start at upstream base `c8c99628e1133074274bbe82f8b7e52c086bba3a`.
Patches 1 through 37 preserve v62 at `b0519b1a2d42e388d614eee964ad48377833c996`.
Patch 38 adds projection and object equality replay at the v63 tip
`bc0945a034ba4e3596a820d9ff19132740a548d6`. Patch 39 allows 16 local
assumptions for SEQ015. It preserves the 16-atom resolution bound.
The exact tip of `primo/uf-typed-v64` is `79e6146ad549be084f63dc9258ba8faa95914f96`.
The kernel, axioms and challenge builder are unchanged from v62.
No upstream handoff is recorded.

## Recover the exact checkout

From the Primo root, in Bash, verify the archive and history before building.

```bash
set -eu
q="$PWD/contrib/patches/micromath/uf-typed-v64"
(cd "$q" && sha256sum -c SHA256SUMS)
r=$(mktemp -d)
tar xzf "$q/recovery.git.tar.gz" -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
git -C "$r/um" fsck --full
test "$(git -C "$r/um" rev-parse HEAD)" = "$(tail -1 "$q/revisions.txt")"
test "$(git -C "$r/um" rev-parse HEAD~39)" = "$(head -1 "$q/revisions.txt")"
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
  smt/build-typed-challenge smt/translate-typed-uf smt/prove-uf-lemmas \
  smt/build-lra-challenge smt/prove-lra sat/prove-lrat
export AX="$r/equality.umd"
"$UM/build-axioms" --fragment equality "$AX"
python3 scripts/qualification/uf_swap/check_objects.py "$r/checked"
bash scripts/qualification/uf_swap/check_scopes.sh "$r/scopes"
```

The object and scope scripts check compatibility with earlier proofs.
To check the projected conjunction, export PRIMO, CADICAL and Z3 to absolute
executable paths and export CORPUS to the QF_UF root. Use a Primo build with
the projected source writer. Keep the output path fresh.

```bash
python3 scripts/qualification/uf_swap/check_projected.py "$r/projected" \
  "$CORPUS/SEQ/SEQ032_size2.smt2"
python3 scripts/qualification/uf_swap/check_projected.py "$r/projected015" \
  "$CORPUS/SEQ/SEQ015_size2.smt2"
```

The driver checks the input hash, compares verdicts, verifies the same
Alethe file with Carcara and the translator, calls check-solution and
requires rejection of seven damaged proofs. See the Primo run log entry
`uf-projected-source-v63` for results.
