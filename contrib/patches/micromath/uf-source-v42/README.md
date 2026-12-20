# Original EUF conjunctions

The v42 queue includes the v40 and v41 changes. Apply all three patches
in series order to uM smt c8c9962 or recover the tested tip directly.
From the Primo root, verify and recover the exact checkout offline.

```sh
set -eu
q="$PWD/contrib/patches/micromath/uf-source-v42"
(cd "$q" && sha256sum -c SHA256SUMS)
r=$(mktemp -d)
tar xzf "$q/recovery.git.tar.gz" -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
um="$r/um"
git -C "$um" fsck --full
test "$(git -C "$um" rev-parse HEAD)" = "$(tail -1 "$q/revisions.txt")"
test "$(git -C "$um" rev-parse HEAD~3)" = "$(head -1 "$q/revisions.txt")"
git -C "$um" bundle verify "$q/pending.bundle"
```

Build build-axioms, smt/build-challenge, smt/prove-lrat and check-solution.
The differential gate also needs smt/prove-cnf. See smt/PreparedUF.md for
the restricted grammar, docs/leads/alethe-certificate-coverage.md for the
commands and Primo run log entry 2026-12-20-uf-source-v42 for verification.
