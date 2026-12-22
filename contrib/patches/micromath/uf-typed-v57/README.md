# UF Bool arguments in typed Alethe replay

The local uM branch `primo/uf-typed-v57` starts from upstream base
`c8c99628e1133074274bbe82f8b7e52c086bba3a` plus the 21 patches in v56.
The v57 tip is `2e947d98889f23ad4fc188942565844ea62fdb34`.
No handoff or upstream integration has been observed.

## Replacement guide

Find this work in either repository with `git log --grep='UF Bool arguments'`.
In the recovered uM checkout the range is `be883c5..2e947d9`.
See `revisions.txt` for the full hashes in order, starting with the base.

| Patch | uM commit | Responsibility |
| --- | --- | --- |
| 22 | `a7d58e4` | Design and proof obligations in smt/PreparedUF.md |
| 23 | `e006ef9` | Private round terms, SAT gate mapping and theorem connecting rounded equality to equivalence |
| 24 | `1c7ce27` | Native source completion, typed slots, lifting and lemma checks |
| 25 | `2e947d9` | CLI documentation, integration tests, negative control and seeded generator |

Treat 23 and 24 as one implementation. Keep the tests in 25 when replacing
it. To run the earlier code, recover v56 or check out
`be883c5d792875586fa289c983c09d487e807bce` in a separate worktree and
rebuild. That version lacks `--complete-source` and Boolean argument replay.
The fragment signature check in Primo, the challenge, axioms and kernel
are unchanged. The original statement remains the input to both checkers.

## Verification

SLURM 588025 and 588026 tested the normal and sanitized builds. Job 588027
checked 500 SAT and 500 UNSAT cases against Z3. The fixed suite corrupts
an equivalence rule and checks rejection before publication. Jobs 588047
and 588048 ran the 108-case UF/LRA matrix and 597 Python tests.
Job 588049 verified all 29 Boolean-domain originals with Carcara and uM.
The tested source tree differs from the tip only in three Markdown files.
The evidence record identifies the build tree, exact jobs and commands.

From the Primo root, recover the exact history offline and verify it.

```sh
set -eu
q="$PWD/contrib/patches/micromath/uf-typed-v57"
(cd "$q" && sha256sum -c SHA256SUMS)
r=$(mktemp -d)
tar xzf "$q/recovery.git.tar.gz" -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
git -C "$r/um" fsck --full
test "$(git -C "$r/um" rev-parse HEAD)" = "$(tail -1 "$q/revisions.txt")"
test "$(git -C "$r/um" rev-parse HEAD~25)" = "$(head -1 "$q/revisions.txt")"
git -C "$r/um" bundle verify "$q/pending.bundle"
```

Alternatively, apply the patches in `series` order to a fresh checkout
of the base. This reproduces the tip tree. The incremental bundle needs
the base, which is present in the standalone recovery archive.

Use the standalone C reader from Primo
`8aa66f5faaaa8996c35ae1f08ed870592637e1bc`. The matching build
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
)
```

The native v57 path needs no Python. The regression harness and the
legacy prepared translator exercised by test-prepared-uf.py use Python. For native commands and limits see
`smt/NativeUF.md` in the recovered tree and the independent C reader
section of Primo's `docs/implementation/frontend.md`. See the
`2026-12-22-uf-bool-arguments` record in `docs/run-log.json` for verification.
