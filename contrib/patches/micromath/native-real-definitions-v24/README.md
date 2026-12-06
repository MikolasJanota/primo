# Original-CNF Real ITE definitions

Patch 0028 adds an optional definition input to the downstream Alethe
prover. It uses the existing checked Real ITE binding operation on the
original challenge. It touches the prover CLI, its documentation and tests.
The first 27 patches are byte-identical to v23. The three lines in
`revisions.txt` pin the upstream base, the v23 comparison and the downstream
tip. SLURM 492704 built the exact source archive and passed the reader and
proof suites, including the independent-kernel fixture and changed-source
rejections. The [responsibility ledger](../QF_LRA-ledger.md) records the
corpus comparison and upstream-review status.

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
test "$(git rev-parse origin/v23)" = "$(sed -n '2p' "$q/revisions.txt")"
test "$(git rev-parse origin/upstream-base)" = "$(sed -n '1p' "$q/revisions.txt")"
tree=$(git rev-parse 'HEAD^{tree}')
git config user.name "Queue verification"
git config user.email verify@example.invalid
git switch --detach "$(sed -n '1p' "$q/revisions.txt")"
while IFS= read -r patch; do git am "$q/$patch"; done < "$q/series"
test "$(git rev-parse 'HEAD^{tree}')" = "$tree"
```
