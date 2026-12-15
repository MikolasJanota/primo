# Preserving written Alethe resolution pivots

Patch 0042 wraps the existing signed RUP derivations with checks of written
literal identity. Comparisons such as `(< x y)` and `(> y x)` can compile to
one symbol while remaining different Alethe pivots. The elaborator checks the
premise order and the residual after resolving each written pivot. The final
clause retains its named theorem. Temporary views of the literals expire
within the step. The regression checks both a single chain and a split proof
that exposes its intermediate clause. Repeating the wrong unit or substituting
the wrong residual must fail even when the translated formulas coincide.

SLURM build 514624 produced the downstream elaborator. Job 514625 ran
`make check-lra check-lra-encoding check-lra-clauses` and 515204 ran the rule
controls. Job 514626 replayed the 577 frozen proofs from 512937 with the
original v35 challenge builder and standalone kernel. All 562 previous
successes and the six previously rejected chains passed. Nine elaborations
timed out. See `tools.sha256` for the binary digests and the
[paired receipts](../../../../docs/evidence/data/qflra-written-resolution-514626.csv.gz)
for the comparison with v36. This is a downstream Primo queue.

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
