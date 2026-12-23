# Restricted Alethe Boolean lemmas (v59)

Base `c8c99628e1133074274bbe82f8b7e52c086bba3a`, tip
`6976119f012f23a5633f88ec4ba8e438d3c2d17c`, branch `primo/uf-typed-v59`.
Restore v58 at `e014502c5e6161b07e6737bfe16ad5a927c074c7` to remove
patches 29–31 together. They specify scoped reconstruction (94b6c35),
add the opt-in translator (f662c95) and test it (6976119).
No changes to the kernel, axioms or challenge builder in these patches.
No upstream handoff or integration recorded.

SLURM jobs 598521 and 598522 checked the same tree in ordinary and
ASan/UBSan builds with leak detection disabled for the latter.
Both checked four proofs and rejected 18 corruptions or mismatches.
See smt/BooleanLemmas.md for the restricted grammar and limits.

From the Primo root, recover the exact history offline and verify it.

```sh
set -eu
q="$PWD/contrib/patches/micromath/uf-typed-v59"
(cd "$q" && sha256sum -c SHA256SUMS)
r=$(mktemp -d)
tar xzf "$q/recovery.git.tar.gz" -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
git -C "$r/um" fsck --full
test "$(git -C "$r/um" rev-parse HEAD)" = "$(tail -1 "$q/revisions.txt")"
test "$(git -C "$r/um" rev-parse HEAD~31)" = "$(head -1 "$q/revisions.txt")"
git -C "$r/um" bundle verify "$q/pending.bundle"
```

Alternatively, apply the patches in `series` order to a fresh checkout
of the base. This reproduces the tip tree. The incremental bundle needs
the base, which is present in the standalone recovery archive.

Use the standalone C reader from Primo
`0e12d04dd06c2f159dac0846e8cf9933a081f1ec`. The matching build
on a compute node uses the normal uM dependencies and POSIX interfaces.
Set CADICAL, CARCARA, Z3 and PRIMO to absolute executable paths first.

```sh
make -C "$r/um" SMTLIBC_DIR="$PWD/contrib/smtlibc" build-axioms check-solution \
  smt/build-challenge smt/build-typed-challenge smt/translate-typed-uf smt/prove-uf-lemmas smt/prove-lrat smt/prove-cnf \
  smt/build-lra-challenge smt/build-lia-challenge smt/prove-typed-lra
(
  fixtures="$PWD/scripts/qualification/uf_swap"
  cd "$r/um"
  export CADICAL CARCARA Z3 PRIMO AX="$PWD/equality.umd"
  ./build-axioms --fragment equality "$AX"
  python3 tests/test-prepared-uf.py
  python3 tests/test-native-uf.py
  python3 tests/test-boolean-arguments.py
  python3 tests/test-shared-uf.py
  python3 tests/test-uf-lemmas.py "$fixtures" "$r/checked"
)
```

For v59 use `carcara check --expand-let-bindings --apply-function-defs PROOF ORIGINAL`
for both `--complete` and `--complete-source`. This supersedes the older
seeded example in NativeUF.md. Even a seed without definitions can yield
new proof definitions in the resolution suffix.

The native v59 path needs no Python. The regression harness and the
legacy prepared translator exercised by test-prepared-uf.py use Python. For native commands and limits see
`smt/NativeUF.md` in the recovered tree and the independent C reader
section of Primo's `docs/implementation/frontend.md`. See the
`2026-12-23-uf-boolean-lemmas` record in `docs/run-log.json` for verification.
