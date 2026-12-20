# Boolean equality, constants and variadic gates

The v44 queue includes v40 through v43. Apply all six patches
in series order to uM smt c8c9962 or recover the documented tip directly.
From the Primo root, verify and recover the exact checkout offline.

```sh
set -eu
q="$PWD/contrib/patches/micromath/uf-boolean-v44"
(cd "$q" && sha256sum -c SHA256SUMS)
r=$(mktemp -d)
tar xzf "$q/recovery.git.tar.gz" -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
um="$r/um"
git -C "$um" fsck --full
test "$(git -C "$um" rev-parse HEAD)" = "$(tail -1 "$q/revisions.txt")"
test "$(git -C "$um" rev-parse HEAD~6)" = "$(head -1 "$q/revisions.txt")"
git -C "$um" bundle verify "$q/pending.bundle"
```

Build build-axioms, smt/build-challenge, smt/prove-lrat and check-solution.
The differential gate also needs smt/prove-cnf. See smt/PreparedUF.md for
the restricted grammar, docs/leads/alethe-certificate-coverage.md for the
commands and Primo run log entry 2026-12-21-uf-boolean-v44 for verification.
