# Prepared EUF replay without a version-1 file

This queue builds on uM smt revision c8c9962 with the restored kernel.
The single patch adds the prepared reader and direct replay option.
See smt/PreparedUF.md in the recovered tree for the format and commands.
The base includes the earlier v39 work. Do not apply those patches again.

From the Primo root, verify and recover the exact checkout offline.

```sh
set -eu
q="$PWD/contrib/patches/micromath/uf-alethe-v40"
(cd "$q" && sha256sum -c SHA256SUMS)
r=$(mktemp -d)
tar xzf "$q/recovery.git.tar.gz" -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
um="$r/um"
git -C "$um" fsck --full
test "$(git -C "$um" rev-parse HEAD)" = "$(sed -n '2p' "$q/revisions.txt")"
test "$(git -C "$um" rev-parse HEAD^)" = "$(head -1 "$q/revisions.txt")"
git -C "$um" bundle verify "$q/pending.bundle"
```

Build targets are build-axioms, smt/build-challenge, smt/prove-cnf,
smt/prove-lrat and check-solution. Run tests/test-prepared-uf.py with
CADICAL set to the external solver path. The Primo qualification driver
scripts/qualify_alethe_fragments.py accepts --logic uf --direct-uf to
compare against the legacy driver. See docs/run-log.json entry
2026-12-20-uf-prepared-v40 for the jobs and limits.
