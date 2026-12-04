# uM v16 · consequences proved by cases

The upstream base is `e43fd815e257b2405b234774fa4fa02ae89c8d3d`.
The [previous measured checker](../source-prefix-v15/README.md) is
`c768efc368c6b0abb153fad464b418a05bdec447`. This queue restores
`8f810f0ea7e1ad318b9f4982077fb4a1917296a9` on
`primo/gasburner-prefix-v16`. Patches 0001–0016 are identical to v15.

## What patch 0017 added

| uM file | Change from v15 |
|---|---|
| `smt/source-cases.inc` | New bounded proof search. It normalizes signed source formulas, projects conjuncts, splits disjunctions and discharges both arms. To prove `a ≤ c` in an arm it can compose two existing order facts with the same intermediate endpoint. It may add one separately proved, signed Boolean unit occurring in the selected conjunct. |
| `smt/source-prefix.inc` | Calls the new search after existing methods fail for an ordinary clause selected by the LRAT trace. Attaches the derived theorem under the original source guard. |
| `smt/lra-boolean.c`, `smt/lra-boolean.h` | Extracts the existing proof that equality of two Boolean propositions is equivalent to their biconditional. The existing gate checker and the new normalizer share this function. |
| `Makefile` | Rebuilds the Real prover when any of its four source-prefix implementation includes change. |
| `smt/LRA.md` | Describes the rule, search limits, and early refutation paths. |

The gasburner change is confined to the prover, its build dependencies and
its guide. The kernel, axiom declarations, LRAT replay and prefix file
formats are byte-identical to v15. Older patches 0002 and 0005 did change
kernel files for allocation reporting and retry. The [path inventory](inventory.tsv)
lists every path touched since upstream, all touching patch numbers, and
the Git mode and blob ID at upstream, v15 and v16. A dash denotes absence.

## Verify and recover

Run the following from this directory. The archive supplies the upstream
objects needed by the incremental bundle.

```sh
sha256sum -c SHA256SUMS
tar xzf recovery.git.tar.gz
git clone --no-local recovery.git um
git -C um fsck --full
git -C um rev-parse HEAD origin/upstream-base
git -C um bundle verify "$PWD/candidate.bundle"
python3 ../../../../scripts/micromath_change_inventory.py um origin/upstream-base c768efc HEAD | cmp - inventory.tsv
git -C um switch --detach origin/upstream-base
while IFS= read -r patch; do git -C um am "$PWD/$patch" || exit 1; done < series
test "$(git -C um rev-parse 'HEAD^{tree}')" = "$(git -C um rev-parse '8f810f0^{tree}')"
```

SLURM job 489423 checked the eight gasburner exports with fixed DIMACS and LRAT,
a two-arm order example and its weakened controls, and the previous fixture
suite. Pilot 489431 exposed a further composition when Primo substitutes an
equality learned from a disjunction into a different assertion. The eight
gasburner proofs use the scope above. The package is a downstream Primo
backup; upstream incorporation and handoff are unconfirmed.
