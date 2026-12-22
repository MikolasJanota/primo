# Predicate congruence over object arguments

Local uM branch `primo/uf-typed-v56` has base
`c8c99628e1133074274bbe82f8b7e52c086bba3a` and tip
`be883c5d792875586fa289c983c09d487e807bce`. Patches 1–20 match v55.
Patch 21 extends typed Alethe replay, the private source reader and
the congruence prover to predicates over objects. In particular the
refinement query preserves applications of predicates. Boolean argument
sorts remain unsupported. The kernel, axioms and challenge builders
are unchanged. No handoff or upstream integration is recorded.

SLURM 587609 ran prepared, typed and native UF tests. Job 587631
ran the prepared and native tests under ASan and UBSan, including
a predicate conflict and six invalid variants. Job 587610 used
`scripts/qualify_multisort_alethe.py --predicates` with Z3 and
checked proofs with Carcara and uM in both Off and Auto modes.

From the Primo root, recover the exact history offline and verify it.

```sh
set -eu
q="$PWD/contrib/patches/micromath/uf-typed-v56"
(cd "$q" && sha256sum -c SHA256SUMS)
r=$(mktemp -d)
tar xzf "$q/recovery.git.tar.gz" -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
git -C "$r/um" fsck --full
test "$(git -C "$r/um" rev-parse HEAD)" = "$(tail -1 "$q/revisions.txt")"
test "$(git -C "$r/um" rev-parse HEAD~21)" = "$(head -1 "$q/revisions.txt")"
git -C "$r/um" bundle verify "$q/pending.bundle"
```

Alternatively, apply the patches in `series` order to a fresh checkout
of the base. This reproduces the tip tree. The incremental bundle needs
the base, which is present in the standalone recovery archive.

Use the standalone C reader from Primo
`8aa66f5faaaa8996c35ae1f08ed870592637e1bc`. The matching build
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
`2026-12-22-uf-predicates` record in `docs/run-log.json` for verification.
