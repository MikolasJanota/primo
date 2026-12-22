# Optional typed original QF_UF challenge builder

This queue preserves uM commits from base
`c8c99628e1133074274bbe82f8b7e52c086bba3a` through
`0b6b9691090d939a53f7881b52a0c0196ab7704f` on the local
`primo/uf-typed-v49` branch. The first eleven patches match v48.
Patch 12 uses the validated query flag from the shared C reader.
This removes the separate command scan in the optional builder.
The kernel, axiom sources and prover remain unchanged from v48.
No upstream delivery or integration is claimed.

From the Primo root, recover the exact history offline and verify it.

```sh
set -eu
q="$PWD/contrib/patches/micromath/uf-typed-v49"
(cd "$q" && sha256sum -c SHA256SUMS)
r=$(mktemp -d)
tar xzf "$q/recovery.git.tar.gz" -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
git -C "$r/um" fsck --full
test "$(git -C "$r/um" rev-parse HEAD)" = "$(tail -1 "$q/revisions.txt")"
test "$(git -C "$r/um" rev-parse HEAD~12)" = "$(head -1 "$q/revisions.txt")"
git -C "$r/um" bundle verify "$q/pending.bundle"
```

Alternatively, apply the patches in `series` order to a fresh checkout
of the base. This reproduces the tip tree. The incremental bundle needs
the base, which is present in the standalone recovery archive.

The optional build links the C reader in Primo `contrib/smtlibc`,
tested at Primo `169fac5baa79647693486b06ec9cac8e266d2b90`.
Use the recovered checkout on a compute node.

```sh
make -C "$r/um" SMTLIBC_DIR="$PWD/contrib/smtlibc" build-axioms \
  smt/build-challenge smt/build-typed-challenge build/test-typed-snapshot
(cd "$r/um" && python3 tests/test-typed-uf.py)
```

See `smt/TypedUF.md` in the recovered checkout, the independent C reader
section of `docs/implementation/frontend.md`, and Primo run log entry
`2026-12-22-um-typed-v49`. SLURM jobs 577868 (parser), 577869
(release), 577871 (sanitizers), 577872 (two object sorts) and
577876 (paired challenge comparison) cover this revision.
The comparison checks challenge bytes. Only the two focused
examples exercise proof replay.
