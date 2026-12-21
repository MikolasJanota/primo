# Optional typed original QF_UF challenge builder

This queue preserves uM commits from base
`c8c99628e1133074274bbe82f8b7e52c086bba3a` through
`e59b16c219c3cd509832b55fd807c5bbe97b63ac` on the local
`primo/uf-typed-v48` branch. The first nine patches match v47.
Patch 10 adds the independent reader adapter. Patch 11 uses the
existing Boolean rounding definition for predicates and arguments.
The kernel, axiom sources and prover remain unchanged from v47.
No upstream delivery or integration is claimed.

From the Primo root, recover the exact history offline and verify it.

```sh
set -eu
q="$PWD/contrib/patches/micromath/uf-typed-v48"
(cd "$q" && sha256sum -c SHA256SUMS)
r=$(mktemp -d)
tar xzf "$q/recovery.git.tar.gz" -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
git -C "$r/um" fsck --full
test "$(git -C "$r/um" rev-parse HEAD)" = "$(tail -1 "$q/revisions.txt")"
test "$(git -C "$r/um" rev-parse HEAD~11)" = "$(head -1 "$q/revisions.txt")"
git -C "$r/um" bundle verify "$q/pending.bundle"
```

Alternatively, apply the patches in `series` order to a fresh checkout
of the base. This reproduces the tip tree. The incremental bundle needs
the base, which is present in the standalone recovery archive.

The optional build links the C reader in Primo `contrib/smtlibc`,
tested at Primo `3c933b2b5edc86c0398b4a70ac64e5577e9f2920`.
Use the recovered checkout on a compute node.

```sh
make -C "$r/um" SMTLIBC_DIR="$PWD/contrib/smtlibc" build-axioms \
  smt/build-challenge smt/build-typed-challenge build/test-typed-snapshot
(cd "$r/um" && python3 tests/test-typed-uf.py)
```

See `smt/TypedUF.md` in the recovered checkout, the independent C reader
section of `docs/implementation/frontend.md`, and Primo run log entry
`2026-12-22-um-typed-v48`. Qualification includes SLURM 577460
(release), 577505 (sanitizers), 577501 (challenge comparison) and
577506 (two object sorts). The comparison tests challenge construction.
It does not certify the entire corpus. The next consumer is the proof
reader, which still requires its existing input language.
