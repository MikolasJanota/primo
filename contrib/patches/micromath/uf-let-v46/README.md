# Shared let scopes in original EUF assertions

The v46 queue includes v40 through v45. Apply all eight patches
in series order to uM smt c8c9962 or recover the documented tip directly.
From the Primo root, verify and recover the exact checkout offline.

```sh
set -eu
q="$PWD/contrib/patches/micromath/uf-let-v46"
(cd "$q" && sha256sum -c SHA256SUMS)
r=$(mktemp -d)
tar xzf "$q/recovery.git.tar.gz" -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
um="$r/um"
git -C "$um" fsck --full
test "$(git -C "$um" rev-parse HEAD)" = "$(tail -1 "$q/revisions.txt")"
test "$(git -C "$um" rev-parse HEAD~8)" = "$(head -1 "$q/revisions.txt")"
git -C "$um" bundle verify "$q/pending.bundle"
```

Build build-axioms, smt/build-challenge, smt/prove-lrat and check-solution.
The differential gate also needs smt/prove-cnf. See smt/PreparedUF.md for
the restricted grammar, docs/leads/alethe-certificate-coverage.md for the
commands and Primo run log entry 2026-12-21-uf-let-v46 for verification.

The v46 release checks include tests/test-prepared-uf.py and
tests/smt/test-lra-encoding.py (also build print-dump and smt/build-lra-challenge).
For original assertions with let, pass --uf-reader "$um/smt/build-challenge"
to Primo's complete_uf_alethe.py. The normalizer emits assertions only.
Both native readers still consume the original source independently.
See docs/evidence/data/uf-let-v46.json for the qualification receipts.
