# Cached rational spelling proofs for Alethe assumptions

Patch 0032 adds two operations to the bounded prover theorem cache. The first
stores the equation between a source or proof-local term and its normalized
spelling. The second stores the equation between the complete source and
proof-local formulas. Each assumption still needs its own original assertion
projection. The cache belongs to the current challenge's proof session.

On frozen input 1 the unchanged file passes its line-11 assumption and stops
at the two-residual resolution on line 16. Changing the decimal to 1.1 fails
at line 11. SLURM jobs 499027 and 499028 exercised these paths. The
[coverage note](../../../../docs/leads/alethe-certificate-coverage.md#caching-rational-spelling-justifications)
describes the matching rules, ownership and qualification.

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
