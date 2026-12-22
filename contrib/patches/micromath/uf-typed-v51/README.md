# Native Alethe completion and replay

The local uM branch `primo/uf-typed-v51` runs from base
`c8c99628e1133074274bbe82f8b7e52c086bba3a` through
`7c11c0afc81970c3a2620afb108d054964093943`.
The first fifteen patches match v50. Patch 16 replaces a scan over
previous Boolean gates with an index in the private source reader.
The build commands and proof format remain the same. These changes
leave the kernel and axiom sources untouched. No upstream handoff
or integration is claimed.

From the Primo root, recover the exact history offline and verify it.

```sh
set -eu
q="$PWD/contrib/patches/micromath/uf-typed-v51"
(cd "$q" && sha256sum -c SHA256SUMS)
r=$(mktemp -d)
tar xzf "$q/recovery.git.tar.gz" -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
git -C "$r/um" fsck --full
test "$(git -C "$r/um" rev-parse HEAD)" = "$(tail -1 "$q/revisions.txt")"
test "$(git -C "$r/um" rev-parse HEAD~16)" = "$(head -1 "$q/revisions.txt")"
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
record is `2026-12-22-um-typed-v50` in `docs/run-log.json`, including
the indexed follow-up. SLURM jobs 580249, 580259, 580275 and 580606
cover the indexed build, large replays, generated differential cases
and the gate table under ASan and UBSan. Run the focused test from
the recovered uM directory on a compute node.

```sh
cc -I. -std=c11 -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all \
  tests/test-gate-index.c -o test-gate-index
./test-gate-index
```
