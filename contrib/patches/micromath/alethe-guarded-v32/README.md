# Guarded replay of default QF_LRA Alethe inferences

Patch 0036 implements rule-specific Boolean gates, clause operations, scoped
assumptions and discharge, and conditional equality derivations. The proof
table indexes visible IDs and stores checked theorems under explicit guards.
Array 500112 closed 320 of 395 frozen proofs. The remaining reader rejections
are recorded by input, digest and step in the v32 ledger. Array 500144
checked 1,000 seeded mixed proofs and their targeted mutations. See the
[coverage note](../../../../docs/leads/alethe-certificate-coverage.md#scoped-boolean-and-equality-inferences).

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
