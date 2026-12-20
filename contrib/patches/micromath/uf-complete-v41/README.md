# Complete prepared EUF proofs

The v41 queue is based on uM smt c8c9962. Its two patches include v40.
Replay uses the same native binaries as v40 with the updated Python reader.
The original kernel is unchanged.

From the Primo root, verify and recover the exact checkout offline.

```sh
set -eu
q="$PWD/contrib/patches/micromath/uf-complete-v41"
(cd "$q" && sha256sum -c SHA256SUMS)
r=$(mktemp -d)
tar xzf "$q/recovery.git.tar.gz" -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
um="$r/um"
git -C "$um" fsck --full
test "$(git -C "$um" rev-parse HEAD)" = "$(tail -1 "$q/revisions.txt")"
test "$(git -C "$um" rev-parse HEAD~2)" = "$(head -1 "$q/revisions.txt")"
git -C "$um" bundle verify "$q/pending.bundle"
```

Build build-axioms, smt/build-challenge, smt/prove-lrat and check-solution.
The comparison gate also needs smt/prove-cnf for the v1 and v40 baselines.
See smt/PreparedUF.md for the reader contract and the Primo run log entry
2026-12-20-uf-complete-v41 for validation.
