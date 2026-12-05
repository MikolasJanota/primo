# Restoring the computed-divisor candidate

The three lines of `revisions.txt` give the upstream base, the v20 documentation
tip above the measured implementation, and the local `smt` tip. Patch 0025 is the change relative to v20.
`series` lists the complete linear history from the upstream base. See the
[responsibility and evidence ledger](../QF_LRA-ledger.md) and
[run log](../../../../docs/run-log.json). Handoff and upstream inclusion of
the new change are unconfirmed.

From this directory, the following verifies the archive, bundle and patch order
without network access. The temporary directory contains the recovered checkout.

```sh
set -eu
queue=$PWD
sha256sum -c SHA256SUMS
restore=$(mktemp -d)
tar xzf recovery.git.tar.gz -C "$restore"
git clone --no-local "$restore/recovery.git" "$restore/um"
cd "$restore/um"
git fsck --full
git bundle verify "$queue/pending.bundle"
test "$(git rev-parse HEAD)" = "$(sed -n '3p' "$queue/revisions.txt")"
test "$(git rev-parse origin/v20)" = "$(sed -n '2p' "$queue/revisions.txt")"
tree=$(git rev-parse 'HEAD^{tree}')
git config user.name "Queue verification"
git config user.email verify@example.invalid
git switch --detach "$(sed -n '1p' "$queue/revisions.txt")"
while IFS= read -r patch; do git am "$queue/$patch"; done < "$queue/series"
test "$(git rev-parse 'HEAD^{tree}')" = "$tree"
```

The archive preserves the upstream shallow boundary. `pending.bundle` alone
requires the first revision in `revisions.txt`. A new committer timestamp on
patch application can change a commit ID; tree equality checks the reapplied
file content. The bundle preserves the original commit IDs.
