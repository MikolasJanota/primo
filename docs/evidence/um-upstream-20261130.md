# uM upstream integration, 30 November

Upstream uM revision `e43fd815e257b2405b234774fa4fa02ae89c8d3d` includes the
cumulative handoff and additional work. Commit
[d5bbcde](https://git.olsak.net/mirek/Micromath/src/commit/d5bbcde0a5c24a7bc46b0f814f7e6f82487b1b12)
explicitly ports the storage and UART fixes from the cumulative handoff and
credits the contribution. No downstream patch is reapplied to this checkout.
The saved `3fb6d60` candidate and all earlier delivery artifacts remain intact.

## Incorporated changes

The {download}`integration record <../../contrib/patches/micromath/upstream-status.json>`
compares all 15 handoff files by Git blob identity. Six are byte-identical:
the shared-index implementation/header/design note, the UART normalization
repair, signed LRAT replay, and the cache regression. Nine have further changes,
including the allocator and filter replay. Incorporation is established by the
upstream commit and source comparison; it is separate from runtime qualification.

The prepared cumulative patch should not be applied again to this revision.
The versioned queue records the historical proposal, not a still-pending change.

## Additional upstream work

Relative to our candidate, the update changes 121 files, mostly additions to
the finitary proof library and proof-development tools. The checker-related
changes include:

- [Packed symbol metadata](https://git.olsak.net/mirek/Micromath/src/commit/e43fd815e257b2405b234774fa4fa02ae89c8d3d/prover/core/theory.c):
  old sparse pages use occupancy bits and packed records after collection,
  preserving symbol IDs.
- [Direct filter input APIs](https://git.olsak.net/mirek/Micromath/src/commit/e43fd815e257b2405b234774fa4fa02ae89c8d3d/sat/lrat.h):
  accept exact filter-falsity theorems and planned input orientations. Current
  calls are in the LRAT regression, not the LRA/LIA frontends; this is not yet
  evidence that arithmetic replay avoids its existing source-clause conversion.
- [Filter replay changes](https://git.olsak.net/mirek/Micromath/src/commit/e43fd815e257b2405b234774fa4fa02ae89c8d3d/sat/filter-algebra.c):
  a bounded, non-evicting exchange-law cache and more direct proved elimination
  and mask-lifting operations.
- [Producer checkpoint support](https://git.olsak.net/mirek/Micromath/src/commit/e43fd815e257b2405b234774fa4fa02ae89c8d3d/prover/core/record.h)
  and [inspection/retry tools](https://git.olsak.net/mirek/Micromath/src/commit/e43fd815e257b2405b234774fa4fa02ae89c8d3d/tools/README.md).
  Checkpoint state is producer continuation, not independent proof evidence.

Kernel, axioms and independent-checker source match the saved candidate.

## Focused qualification

The clean upstream revision passes the focused SLURM gates:

- Build **479030** qualifies all eight frontend/checker executables.
- Release **479031** passes SAT/filter/LRA/LIA and theory/cache regressions,
  with no skipped tests and unchanged qualified executable hashes afterwards.
- ASan/UBSan **479032** passes theory, LRAT planner and cache regressions.
- Fresh generated propositional-CNF gate **479033** passes **1,000 cases and
  2,000 independent kernel checks**, seed 20261127, against the qualified
  CaDiCaL reference. Wrong answers, crashes, timeouts, unsupported inputs,
  parser/type errors and reference disagreements are all zero. This is not
  arithmetic formula fuzzing.
- Control array **479034** and NEC jobs **479035–479038** independently verify
  all **eight saved real cases**. Every producer/kernel pair exits zero and
  reports `challenge proven`.

| Saved case | Logic | Exported/generated steps |
| --- | --- | ---: |
| UART | LRA | 39,542,661 |
| FISCHER fairness | LIA | 55,832,558 |
| CIRC bit-adder | LIA | 95,792,310 |
| Clock synchronization | LRA | 57,434,881 |
| NEC `prp-7-48` | LIA | 100,440,816 |
| NEC `prp-12-48` | LIA | 96,120,908 |
| NEC `prp-13-48` | LIA | 96,928,452 |
| NEC `prp-6-48` | LIA | 96,152,712 |

The [ledger](../coverage/um-upstream-20261130.json) records each replay,
input/build identities, historical proof-count context and full fuzz provenance.
The {download}`sanitized receipts <../../benchmarks/checker-regressions/um-upstream-20261130/results-metadata.tar.gz>`
retain suite/sanitizer logs, raw kernel acceptance markers, measured workflow,
compiler/CPU/build receipts and terminal scheduler accounting. The workflow is
the existing qualified build, compaction-test, sanitizer, generated-CNF,
four-control and saved-pair scripts; no native solver is rerun.

Release children use a **5 GiB per-process address limit**, without external
stage deadlines or file caps. Replay tasks request 5 GiB/two CPUs, not a strict
aggregate pipeline cap. The build requests 8 GiB/four CPUs. Sanitizers use a
separate checkout with a 5 GiB task request and no address ceiling because of
shadow mappings; leak detection remains disabled for process-wide state.
The build receipt identifies an x86-64 Intel Xeon E5-2690 v4 at 2.60 GHz.

Single replays and historical proof counts are not a controlled runtime or
matched-memory comparison. No PAR2 applies without a deadline. This is not a
new full sweep, a new source-to-CNF/model-validation result, or comprehensive
qualification of the new finitary library and checkpoint/tooling paths. Native
input counters remain zero in these arithmetic replays, consistent with the
current caller inventory.

The {download}`upstream bundle <../../contrib/patches/micromath/upstream-20261130.bundle>`
preserves all four new upstream commits after `4363cf2`. Offline recovery was
checked using the {download}`committed base-recovery archive <../../contrib/patches/micromath/prover-memory-v1/recovery.git.tar.gz>`
plus this bundle, an integrity
check and independent clone. The ordinary candidate checkout remains preserved;
the update uses a separate worktree.

The subsequent [saved-input coverage retry](um-coverage-20261130.md) compares
the remaining replayable allocation failures and six slow application controls
with the previously measured patched checker.
