# SMT-LIB source identifiers

The local uM branch `primo/uf-typed-v54` runs from
`c8c99628e1133074274bbe82f8b7e52c086bba3a` through
`761cd5bb64a3f5a51a041db2a9a786caef2c9656`. Patches 1–18 match v53.
Patch 19 checks reserved words and theory names in the original UF and
arithmetic readers and checks declarations in prepared UF. The typed UF
reader already enforced these rules. The kernel and axioms are unchanged.
This queue records no upstream handoff or integration.

SLURM 586627 ran the four challenge builders, the prepared and typed UF
tests and native completion controls. Job 586727 repeated the new name
tests under ASan and UBSan. See the run log for the proof checks.

From the Primo root, recover the exact history offline and verify it.

```sh
set -eu
q="$PWD/contrib/patches/micromath/uf-typed-v54"
(cd "$q" && sha256sum -c SHA256SUMS)
r=$(mktemp -d)
tar xzf "$q/recovery.git.tar.gz" -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
git -C "$r/um" fsck --full
test "$(git -C "$r/um" rev-parse HEAD)" = "$(tail -1 "$q/revisions.txt")"
test "$(git -C "$r/um" rev-parse HEAD~19)" = "$(head -1 "$q/revisions.txt")"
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
  smt/build-challenge smt/build-typed-challenge smt/translate-typed-uf smt/prove-lrat \
  smt/build-lra-challenge smt/build-lia-challenge smt/prove-typed-lra
(cd "$r/um" && python3 tests/test-source-names.py && python3 tests/test-native-uf.py)
```

Python runs the test harness only. For native commands and limits see
`smt/NativeUF.md` in the recovered tree and the independent C reader
section of Primo's `docs/implementation/frontend.md`. See the
`2026-12-22-source-names` record in `docs/run-log.json` for verification.
