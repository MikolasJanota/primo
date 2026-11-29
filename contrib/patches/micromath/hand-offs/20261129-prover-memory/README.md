# One cumulative uM patch for Mirek

This package replaces the earlier separate patches. **The previous unmerged
patch is already included.** Apply the single `uM-prover-memory.patch` once;
there is no need to apply the old patch or six-patch series first.

The cumulative patch contains all six commits after upstream
`4363cf2a8501bbaab3e2e48f303b7bc019b245f9`. Its resulting source tree is exactly
the saved candidate `3fb6d6018cbda7a74ccedfea92f1bb2f1ab53609`. Code measurements
refer to `05cda8633283fc2fd82a47807817a5e2979d60c2`; the last original commit
changes only the design note. The new cumulative commit is a packaging commit,
not a newly measured implementation.

## Apply one patch

Extract the outer archive. In a uM checkout containing the pinned upstream base:

```sh
git switch -c review/primo-memory 4363cf2a8501bbaab3e2e48f303b7bc019b245f9
git am /absolute/path/to/20261129-prover-memory/uM-prover-memory.patch
git rev-parse HEAD^{tree}
```

The tree must be `c05ea59e79f5cfd93ed6a576d3edcbc51ab3068a`. Commit IDs can differ
because `git am` assigns a new committer timestamp. The supplied manifest records
the cumulative commit and all six original commits. If upstream has advanced,
review this branch at the pinned base before porting the changes. The package
does not claim that the pinned base is the server's current head.

`commits.bundle` is an alternative import route preserving exact commit IDs.
It contains both the cumulative branch and the original six-commit branch,
and requires the same base:

```sh
git bundle verify /absolute/path/to/20261129-prover-memory/commits.bundle
git fetch /absolute/path/to/20261129-prover-memory/commits.bundle refs/heads/primo/combined-handoff-20261129:refs/heads/review/primo-memory-exact
git switch review/primo-memory-exact
```

Choose patch application or bundle import for the review branch. The complete
offline base/history backup remains in Primo's `prover-memory-v1` queue; this
smaller delivery package assumes an existing uM checkout with the base.

## Changes and measured results

- Fix the UART shuffle-alias failure by preserving the parent's output when
  both children reference the same sum.
- Split LRAT clause headers from optional proof payloads: about 716 MiB less
  RSS at the matched NEC checkpoint, with near-neutral selected-control runtime.
- Store theorem free-list links in sparse pages: a further 255 MiB less virtual
  address space and 24 MiB less RSS at that checkpoint. This adds 4.1–8.3%
  runtime over the clause-only variant on the selected controls.
- Store only handles in the immutable shared-theorem index: 8-byte cells rather
  than 40-byte body/handle cells. All four targeted NEC cases then verify,
  including the remaining allocation failure. The 24-run control comparison
  against the prior combined candidate is neutral on average (ratio 0.99997).
- Add or strengthen allocator, cache, ownership and storage-growth regressions.

Kernel rules, axioms and the independent checker are unchanged. Proof-step
counts agree across each paired control. The index saving is not an 80%
whole-process memory reduction. The sparse-metadata runtime cost is a separate
tradeoff; the handle-only comparison does not claim to eliminate it.

Existing validation includes SAT/filter/LRA/LIA/cache tests, ASan/UBSan, four
saved NEC replays and 1,000 generated propositional-CNF cases with 2,000 kernel
checks. Generated-CNF fuzzing is not arithmetic fuzzing. Release replay uses a
5 GiB virtual-address limit per process, not a strict aggregate pipeline cap.
These are the recorded November 26–27 results, not a new full-corpus evaluation.
Only Git application/recovery checks were rerun for this delivery.

## Contents and replay material

`MESSAGE.txt` is a prepared cover note. `manifest.json` identifies the source,
original changes and payload hashes; `SHA256SUMS` also covers the manifest.
Verify the extracted package with `sha256sum -c SHA256SUMS`.

The `evidence/` directory contains the existing sanitized result ledgers and
latest raw-replay metadata archive. `uart-regression.tar.gz` contains the small
saved UART statement/certificate and its replay script. Its original README
describes the historical failure; it is not a report of a new run. After
extracting that nested archive, its script accepts a built uM checkout, an
LRAT-capable CaDiCaL executable and a fresh output directory. No large NEC
inputs, raw generated proofs, binaries or private SSH information are included.

This package is prepared for sending; the workflow has not sent it or modified
Mirek's repository.
