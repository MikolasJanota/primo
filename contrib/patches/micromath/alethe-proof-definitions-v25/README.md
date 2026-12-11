# Proof-local Alethe definitions for original QF_LRA challenges

Patch 0029 adds the two nullary definition forms written by Primo to the
downstream uM Alethe prover. The first 28 patches are byte-identical to v24.
The three commits in `revisions.txt` are the upstream base, the measured v24
tip and the v25 tip. The [responsibility ledger](../QF_LRA-ledger.md) records
what the prover and independent kernel checked and what remains for Mirek.

SLURM job 498534 built and tested this exact tip. Job 498535 and repeat
498566 checked header consumption on the 395 archived proofs. Job 498536
and repeat 498567 checked 100 generated arithmetic witnesses with the
standalone kernel and changed-weight controls. The [run log](../../../../docs/run-log.json)
records the commands, binary hashes and resource limits.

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
test "$(git rev-parse origin/v24)" = "$(sed -n '2p' "$q/revisions.txt")"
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
