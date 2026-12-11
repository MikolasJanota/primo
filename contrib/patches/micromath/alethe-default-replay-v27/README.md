# Replay of the archived 604-byte default Alethe proof

Patch 0031 extends the checked-clause table from v26. It derives the Real
equality disjunction through the rational equality/order bridge, extracts
the written three-literal clause, checks a named arithmetic unit with its
supplied positive weight, and resolves a repeated residual literal.
The proof relies on the original assertion guard and earlier premise IDs.

Carcara checked the default file and the standalone kernel accepted the uM
solution in job 498621. The [coverage page](../../../../docs/leads/alethe-certificate-coverage.md)
and [run log](../../../../docs/run-log.json) identify the frozen inputs,
negative controls, commands and corpus outcomes.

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
