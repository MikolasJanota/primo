# Indexed Boolean proofs for UF and LRA

The local uM branch `primo/uf-typed-v55` runs from
`c8c99628e1133074274bbe82f8b7e52c086bba3a` through
`9ef72626e171ebbc07db7a3c905dfb13eeb1b3cc`. Patches 1–19 match v54.
Patch 20 shares the LRA proof of indexed conjunction and disjunction
clauses with UF. See `smt/PreparedUF.md` in the recovered tree for
the two split conventions and remaining Boolean search. The kernel,
axioms and challenge builders are unchanged. No upstream handoff or
integration is recorded here.

SLURM 587002 ran the prepared, typed and native UF tests, including
97-operand clauses at the ordinary Boolean proof budget. Job 587184
repeated the prepared tests with ASan and UBSan. Jobs 587091, 587077
and 587036 checked the parser, n-ary matrix and generated proof cases.

From the Primo root, recover the exact history offline and verify it.

```sh
set -eu
q="$PWD/contrib/patches/micromath/uf-typed-v55"
(cd "$q" && sha256sum -c SHA256SUMS)
r=$(mktemp -d)
tar xzf "$q/recovery.git.tar.gz" -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
git -C "$r/um" fsck --full
test "$(git -C "$r/um" rev-parse HEAD)" = "$(tail -1 "$q/revisions.txt")"
test "$(git -C "$r/um" rev-parse HEAD~20)" = "$(head -1 "$q/revisions.txt")"
git -C "$r/um" bundle verify "$q/pending.bundle"
```

Alternatively, apply the patches in `series` order to a fresh checkout
of the base. This reproduces the tip tree. The incremental bundle needs
the base, which is present in the standalone recovery archive.

Use the standalone C reader from Primo
`fdd7182674f573ae9a162321c4d7e940b55a5910`. The matching build
on a compute node uses the normal uM dependencies and POSIX interfaces.

```sh
make -C "$r/um" SMTLIBC_DIR="$PWD/contrib/smtlibc" build-axioms check-solution \
  smt/build-challenge smt/build-typed-challenge smt/translate-typed-uf smt/prove-lrat smt/prove-cnf \
  smt/build-lra-challenge smt/build-lia-challenge smt/prove-typed-lra
(cd "$r/um" && python3 tests/test-prepared-uf.py && python3 tests/test-native-uf.py)
```

Python runs the test harness only. For native commands and limits see
`smt/NativeUF.md` in the recovered tree and the independent C reader
section of Primo's `docs/implementation/frontend.md`. See the
`2026-12-22-uf-indexed` record in `docs/run-log.json` for verification.
