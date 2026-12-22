# UF proof sharing (v58)

Base `c8c99628e1133074274bbe82f8b7e52c086bba3a`, tip
`e014502c5e6161b07e6737bfe16ad5a927c074c7`, branch `primo/uf-typed-v58`.
The first 25 patches reproduce v57 at
`2e947d98889f23ad4fc188942565844ea62fdb34`. To remove sharing, restore
that revision and rebuild. New patches 26–28 document the design
(5cb8b07), implement it (3b8a7b2) and add corruption and collision
regressions (e014502). No kernel or challenge changes. This downstream
queue records no upstream handoff or integration.

SLURM jobs 588795 and 588796 checked ordinary and sanitizer builds,
including the shared diamond, quoted prefix collision, broken binding,
changed alias sort and the v57 Boolean cases. The last commit adds tests
and documentation only. Corpus and generated runs used the implementation
tree at 3b8a7b2, built by job 588692. The experimental permutation harness
lives in Primo and uses the same unmodified checker.

From the Primo root, recover the exact history offline and verify it.

```sh
set -eu
q="$PWD/contrib/patches/micromath/uf-typed-v58"
(cd "$q" && sha256sum -c SHA256SUMS)
r=$(mktemp -d)
tar xzf "$q/recovery.git.tar.gz" -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
git -C "$r/um" fsck --full
test "$(git -C "$r/um" rev-parse HEAD)" = "$(tail -1 "$q/revisions.txt")"
test "$(git -C "$r/um" rev-parse HEAD~28)" = "$(head -1 "$q/revisions.txt")"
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
  smt/build-challenge smt/build-typed-challenge smt/translate-typed-uf smt/prove-lrat smt/prove-cnf \
  smt/build-lra-challenge smt/build-lia-challenge smt/prove-typed-lra
(
  cd "$r/um"
  export CADICAL CARCARA Z3 PRIMO AX="$PWD/equality.umd"
  ./build-axioms --fragment equality "$AX"
  python3 tests/test-prepared-uf.py
  python3 tests/test-native-uf.py
  python3 tests/test-boolean-arguments.py
  python3 tests/test-shared-uf.py
)
```

For v58 use `carcara check --expand-let-bindings --apply-function-defs PROOF ORIGINAL`
for both `--complete` and `--complete-source`. This supersedes the older
seeded example in NativeUF.md. Even a seed without definitions can yield
new proof definitions in the resolution suffix.

The native v58 path needs no Python. The regression harness and the
legacy prepared translator exercised by test-prepared-uf.py use Python. For native commands and limits see
`smt/NativeUF.md` in the recovered tree and the independent C reader
section of Primo's `docs/implementation/frontend.md`. See the
`2026-12-22-uf-proof-sharing` record in `docs/run-log.json` for verification.
