# Checking named Alethe resolution chains

Patch 0040 changes the downstream LRA proof elaborator. For a resolution step
with at least three named premises, it assumes the complements of the goal literals and scans
the named clauses in reverse order for unit propagation. When this derives
a conflict, the elaborator can emit one signed RUP proof for the chain.
For each successive named premise it still finds a unique complementary
pivot and checks the residual literals against the written conclusion.
Folded constants and unsupported propagation orders use the existing binary
derivation. The standalone kernel and original challenge builder come from v35.

Patch 0041 adds a regression where the named premises suffice to derive
false but an intervening premise has no complementary pivot. SLURM job 513963 ran
`make check-lra check-lra-encoding check-lra-clauses`. Job 513407 exercised
the source and rule controls. Job 513986 pairs the v36 elaborator with the
original kernel and challenge builder on the frozen Primo proofs from 512937.
The three tool digests, in kernel, elaborator and builder order, are recorded
in `tools.sha256`. The two patches are maintained downstream by Primo.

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
