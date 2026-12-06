# Conjunction projection queue

Patch 0027 adds a supplied path through a Boolean conjunction to the downstream
source-prefix prover. The first 26 patches are byte-identical to the v22
series. The [responsibility ledger](../QF_LRA-ledger.md) records the
implementation boundary and review status. The three lines in `revisions.txt`
pin the upstream base, the v22 comparison and the exact downstream tip.

From this directory, verify the artifacts and reconstruct the change offline.

```sh
set -eu
q=$PWD
sha256sum -c SHA256SUMS
r=$(mktemp -d)
tar xzf recovery.git.tar.gz -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
cd "$r/um"
git fsck --full
git bundle verify "$q/pending.bundle"
test "$(git rev-parse HEAD)" = "$(sed -n '3p' "$q/revisions.txt")"
test "$(git rev-parse origin/v22)" = "$(sed -n '2p' "$q/revisions.txt")"
test "$(git rev-parse origin/upstream-base)" = "$(sed -n '1p' "$q/revisions.txt")"
tree=$(git rev-parse 'HEAD^{tree}')
git config user.name "Queue verification"
git config user.email verify@example.invalid
git switch --detach "$(sed -n '1p' "$q/revisions.txt")"
while IFS= read -r patch; do git am "$q/$patch"; done < "$q/series"
test "$(git rev-parse 'HEAD^{tree}')" = "$tree"
```
