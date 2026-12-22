# Native Alethe completion and replay

The local uM branch `primo/uf-typed-v50` runs from base
`c8c99628e1133074274bbe82f8b7e52c086bba3a` through
`ac52c376060ca2bc321394a5f53dec08620b833c`.
The first twelve patches match v49. Patch 13 adds complete original EUF
replay and an optional arithmetic proof reader. Patch 14 adds streaming
and negative tests. Patch 15 adds native fragment completion, optional
refinement and an opt-in larger Boolean search budget. These changes
leave the kernel and axiom sources untouched. No upstream handoff
or integration is claimed.

From the Primo root, recover the exact history offline and verify it.

```sh
set -eu
q="$PWD/contrib/patches/micromath/uf-typed-v50"
(cd "$q" && sha256sum -c SHA256SUMS)
r=$(mktemp -d)
tar xzf "$q/recovery.git.tar.gz" -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
git -C "$r/um" fsck --full
test "$(git -C "$r/um" rev-parse HEAD)" = "$(tail -1 "$q/revisions.txt")"
test "$(git -C "$r/um" rev-parse HEAD~15)" = "$(head -1 "$q/revisions.txt")"
git -C "$r/um" bundle verify "$q/pending.bundle"
```

Alternatively, apply the patches in `series` order to a fresh checkout
of the base. This reproduces the tip tree. The incremental bundle needs
the base, which is present in the standalone recovery archive.

Use the standalone C reader from Primo
`c0aba606ba3ae8d5d6c63d9a94cdda484ae8303b`. The matching build
on a compute node uses the normal uM dependencies and POSIX interfaces.

```sh
make -C "$r/um" SMTLIBC_DIR="$PWD/contrib/smtlibc" build-axioms check-solution \
  smt/build-typed-challenge smt/translate-typed-uf smt/prove-lrat \
  smt/build-lra-challenge smt/prove-typed-lra
(cd "$r/um" && python3 tests/test-native-uf.py)
```

Python runs the test harness only. For native commands and limits see
`smt/NativeUF.md` in the recovered tree and the independent C reader
section of Primo's `docs/implementation/frontend.md`. The qualification
record is `2026-12-22-um-typed-v50` in `docs/run-log.json`. Jobs 578251,
579946 and 579965 exercise the parser, complete source path and large
gate option respectively. Jobs 578528 and 579371 compare both arithmetic
readers on the frozen proof set.
