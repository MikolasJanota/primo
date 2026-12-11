# Original assumptions and complementary units

Patch 0030 checks a top-level assumption by its compiled Boolean symbol.
Under the original challenge guard it projects the first matching assertion
from the count-delimited balanced tree. A compound assertion occupies one
position. Each checked ID stores its clause arity, body and guarded theorem.
A reflexive equality and its asserted negation can close the proof through
two-premise resolution. Whole-proof mode requires a derived empty clause.

After definitions, empty input and the reserved initial arithmetic step
`la_generic` named `lemma.0` or `lemma.0.sum` select the sidecar reader.

In job 498618 Carcara accepted the [113-byte Alethe file](../../../../docs/examples/alethe/frozen-e2e/0000.alethe)
with SHA-256 `bd888f7bb6f9a38110a68a0e6754bdd2dba0b672a245d3daeb4fe3fdaf439954`.
`prove-lra` read the same bytes. The standalone `check-solution` accepted
the resulting uM proof against the original challenge with `challenge proven`.
Job 498619 exercised aliases, compound and duplicate assertions, invalid IDs,
incomplete proofs, anchors and a changed satisfiable challenge.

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
