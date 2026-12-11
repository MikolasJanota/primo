# Alethe constants and disjunction operands

Patch 0035 derives the constant clauses, preserves their literal polarity in
signed resolution, and opens a named disjunction at its written arity.
SLURM 500075 checked the three focused proofs with Carcara and standalone
uM and rejected each targeted mutation at its named inference.
The [coverage note](../../../../docs/leads/alethe-certificate-coverage.md#written-shapes-in-the-default-qf-lra-corpus)
links the fixtures and written-command inventory.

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
