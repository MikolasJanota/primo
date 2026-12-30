# Scoped Boolean guards (v62)

Start at upstream base `c8c99628e1133074274bbe82f8b7e52c086bba3a`.
Patches 1 through 36 preserve v61 at `36761ad7882511671f9079b3ec62d9cf37bbceb5`.
Patch 37 adds a guard scope to the Boolean theorem reader and records
its invariants in `smt/NestedLemmas.md`. The exact tip of `primo/uf-typed-v62`
is `b0519b1a2d42e388d614eee964ad48377833c996`. The kernel, axioms and
challenge builder are unchanged from v61. No upstream handoff is recorded.

## Recover the exact checkout

From the Primo root, in Bash, verify the archive and history before building.

```bash
set -eu
q="$PWD/contrib/patches/micromath/uf-typed-v62"
(cd "$q" && sha256sum -c SHA256SUMS)
r=$(mktemp -d)
tar xzf "$q/recovery.git.tar.gz" -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
git -C "$r/um" fsck --full
test "$(git -C "$r/um" rev-parse HEAD)" = "$(tail -1 "$q/revisions.txt")"
test "$(git -C "$r/um" rev-parse HEAD~37)" = "$(head -1 "$q/revisions.txt")"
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

The object tests should report `Accepted 10 rejected 9`. The scope tests
should report `Scoped checks passed`. They replay both explicit and scoped
proofs, compare the resulting certificates and require rejection of six
malformed inputs. Jobs 679215 and 679218 recovered and built the archive.
Jobs 679226 and 679227 ran the scope tests with the release and ASan/UBSan
builds respectively. Leak detection was disabled for the sanitized C tests.

To check live exports, set PRIMO, CADICAL and Z3 to absolute executable
paths. Run the following in the same SLURM allocation.

```bash
suite="$PWD/scripts/qualification/uf_swap"
(cd "$UM" && bash "$suite/check_nested.sh" "$r/nested")
```

See the Primo run log entry `uf-boolean-scopes-v62` for the measured
revisions and archived comparison.
