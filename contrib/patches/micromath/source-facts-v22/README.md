# Restoring the source-fact prover

The cumulative series starts at upstream `e43fd81`. Entries 0001–0025 are
the v21 history. Patch 0026 adds assertion occurrence counts in original
Real challenges and reads a v4 table of preprocessing facts in the uM prover.
The kernel and its axioms have no code changes in this patch.
The [responsibility ledger](../QF_LRA-ledger.md) explains the operation,
Primo-side alternatives and outstanding coverage. The [run log](../../../../docs/run-log.json)
records which inputs were measured at each revision.

The revisions file records the upstream base, the v21 comparison revision,
and the exact local `smt` tip, in that order. The bundle preserves the original
commit IDs and requires the upstream base. The archive contains the full
recovery history up to the pinned shallow boundary, with independent references
for the base, v20 and v21. The following commands verify recovery offline.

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
test "$(git rev-parse origin/v21)" = "$(sed -n '2p' "$q/revisions.txt")"
tree=$(git rev-parse 'HEAD^{tree}')
git config user.name "Queue verification"
git config user.email verify@example.invalid
git switch --detach "$(sed -n '1p' "$q/revisions.txt")"
while IFS= read -r patch; do git am "$q/$patch"; done < "$q/series"
test "$(git rev-parse 'HEAD^{tree}')" = "$tree"
```

The versioned queue is a Primo-side backup. Handoff and upstream inclusion of
the source-fact prover remain unconfirmed.
