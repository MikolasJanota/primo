# Sharing exact products during Alethe replay

Patch 0043 adds a per-calculator table to the LRA Alethe elaborator.
The first 42 patches are unchanged from v37. The qualified challenge
builder and independent checker retain their previous hashes. The table
holds only theorems of concrete fraction multiplication and their result
pairs. It cannot establish an inequality or carry an assumption from
another clause. It never evicts a theorem borrowed by the caller.

The three lines of `revisions.txt` identify the upstream base, the
previous measured revision and the exact downstream tip. The ordered
patches rebuild the source tree. The bundle preserves commit identity
and requires the upstream base. The archive includes the base and
downstream history with the shallow boundary. This is a downstream
Primo experiment. Upstream adoption has not been verified.

## Verification

SLURM build 528794 supplied the elaborator. Job 528823 ran
`make check-rational-calculation check-lra check-lra-encoding check-lra-clauses`.
Job 528822 ran AddressSanitizer controls. Job 528834 rejected the altered
coefficient. The standalone kernel accepted all 1,500 generated UNSAT
proofs in 528821. Jobs 528796, 528808, 528818, 528819 and 528820 preserved
all 637 earlier successes within 600 seconds of elaboration and verified
nine additional blending proofs with the limit raised to 900 seconds.
The single remaining timeout was `vpm2-10`. Job 529031 compared CPU
time at equal checkpoints across versions.

See the [results](../../../../docs/evidence/data/qflra-products-528796.csv)
and [replay scripts](../../../../docs/evidence/data/qflra-products-528796.zip)
for the exact checks. The [coverage report](../../../../docs/leads/alethe-certificate-coverage.md#exact-products-in-downstream-um-v38)
separates the two limits and describes the normalization probe.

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
