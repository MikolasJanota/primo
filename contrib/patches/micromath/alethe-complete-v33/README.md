# Ordered Real equality and signed constants in Alethe replay

Patch 0037 obtains both ordered comparisons of a Real equality under any
conditional branches, and transports folded negative constants into the
syntax required by signed LRAT. The proof-ID table and original challenge
binding follow the v32 queue. The [coverage
note](../../../../docs/leads/alethe-certificate-coverage.md#complete-default-qf-lra-kernel-replay)
records qualification and remaining limits.

The bundle requires the upstream base. The recovery archive supplies that
base and the exact downstream history, including the shallow boundary of the
original checkout. To verify the complete package offline, run these commands
in the directory containing this README.

```sh
set -eu
q=$PWD
sha256sum -c SHA256SUMS
r=$(mktemp -d)
tar xzf recovery.git.tar.gz -C "$r"
git clone --no-local "$r/recovery.git" "$r/um"
cd "$r/um"
git fsck --full
test "$(git rev-parse HEAD)" = "$(sed -n '3p' "$q/revisions.txt")"
test "$(git rev-parse origin/previous)" = "$(sed -n '2p' "$q/revisions.txt")"
test "$(git rev-parse origin/upstream-base)" = "$(sed -n '1p' "$q/revisions.txt")"
git bundle verify "$q/pending.bundle"
test "$(git bundle list-heads "$q/pending.bundle" refs/heads/smt | cut -d' ' -f1)" = "$(git rev-parse HEAD)"
tree=$(git rev-parse 'HEAD^{tree}')
git config user.name "Queue verification"
git config user.email verify@example.invalid
git switch --detach origin/upstream-base
while IFS= read -r patch; do git am "$q/$patch"; done < "$q/series"
test "$(git rev-parse 'HEAD^{tree}')" = "$tree"
```
