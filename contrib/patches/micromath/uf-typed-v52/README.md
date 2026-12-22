# Native Alethe completion and replay

The local uM branch `primo/uf-typed-v52` runs from base
`c8c99628e1133074274bbe82f8b7e52c086bba3a` through
`e3b2a189a3bfa16a257f16771411e4fb36c11cc9`.
The first sixteen patches match v51. Patch 17 checks n-ary elimination
steps and transports source assertions through proved equivalences.
The build commands and proof format remain the same. These changes
leave the kernel and axiom sources untouched. No upstream handoff
or integration is claimed.

From the Primo root, recover the exact history offline and verify it.

```sh
set -eu
q="$PWD/contrib/patches/micromath/uf-typed-v52"
(cd "$q" && sha256sum -c SHA256SUMS)
r=$(mktemp -d)
tar xzf "$q/recovery.git.tar.gz" -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
git -C "$r/um" fsck --full
test "$(git -C "$r/um" rev-parse HEAD)" = "$(tail -1 "$q/revisions.txt")"
test "$(git -C "$r/um" rev-parse HEAD~17)" = "$(head -1 "$q/revisions.txt")"
git -C "$r/um" bundle verify "$q/pending.bundle"
```

Alternatively, apply the patches in `series` order to a fresh checkout
of the base. This reproduces the tip tree. The incremental bundle needs
the base, which is present in the standalone recovery archive.

Use the standalone C reader from Primo
`3b12249c26c2dee34af8a8cae99408dc5b21a44a`. The matching build
on a compute node uses the normal uM dependencies and POSIX interfaces.

```sh
make -C "$r/um" SMTLIBC_DIR="$PWD/contrib/smtlibc" build-axioms check-solution \
  smt/build-typed-challenge smt/translate-typed-uf smt/prove-lrat \
  smt/build-lra-challenge smt/prove-typed-lra
(cd "$r/um" && python3 tests/test-native-uf.py)
```

Python runs the test harness only. For native commands and limits see
`smt/NativeUF.md` in the recovered tree and the independent C reader
section of Primo's `docs/implementation/frontend.md`. See the
`2026-12-22-nary` record in `docs/run-log.json` for verification,
including the unsupported Carcara cases in job 585493.
