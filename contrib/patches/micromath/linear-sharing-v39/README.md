# Experimental sharing of linear proof trees

Patch 0044 adds two opt-in tables to the v38 real normalizer.
`MICROMATH_LINEAR_SHARE=normalize` reuses normalization results,
`extract` reuses minimum-variable extraction, and `both` enables
both tables. Leaving the variable unset keeps them disabled. The
normalizer owns copied trees and retains the theorems needed to
reuse their equalities and applications across scratch resets.
No guard or clause assumption enters a key or a stored proof.
See `smt/LinearSharing.md` in the recovered tree for invariants and
space limits. These tables are experimental. The challenge builder
and standalone kernel are unchanged.

The three lines of `revisions.txt` identify the upstream base, the
previous measured revision and the exact downstream tip. The ordered
patches rebuild the source tree. The bundle preserves commit identity
and requires the upstream base. The archive supplies that base with the
shallow boundary. This is a downstream experiment in Primo. Upstream
adoption has not been verified.

## Verification

SLURM build 529697 supplied the elaborator. Job 529706 ran
`make check-lra-normalize check-lra check-lra-encoding check-lra-clauses`.
Job 529703 checked repeated normalization, clauses and the `uart-15`
proof under AddressSanitizer. Job 529704 rejected the altered
coefficient at the expected step. The standalone kernel accepted
all 1,500 generated UNSAT proofs in 529705 with both tables enabled.
The [same-node checkpoints](../../../../docs/evidence/data/qflra-vpm-529686.csv)
come from job 529699. These partial runs do not establish end-to-end
improvement. The [investigation](../../../../docs/leads/alethe-certificate-coverage.md#investigating-the-last-kernel-timeout-on-vpm2-10)
and [SLURM scripts and receipts](../../../../docs/evidence/data/qflra-vpm-529686.zip)
give the long runs and their limits.

## Offline recovery

To verify offline, run these commands from this directory.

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
