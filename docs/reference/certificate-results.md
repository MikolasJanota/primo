# What has been certified?

Start with the statement the checker read. A complete proof of the original
query, a proof of an exported clause set and a checked SAT model answer
different questions. The experiments below use different input sets and
revisions. Their counts overlap.

## Real arithmetic on original files

The first [500 frozen inputs](../evidence/alethe-frozen.md#qualification-of-all-500-frozen-original-inputs)
gave a complete accounting. Carcara checked **395 UNSAT proofs** and
Dolmen checked **105 SAT models**. The {ref}`independent replay <frozen-real-kernel>`
also closed all 395 UNSAT challenges. Use the
{download}`proof index <../evidence/data/qflra-alethe-originals.csv>`
to locate an archived proof by input.

The {ref}`larger run <cert-default-local-replay-for-qf-lra>`
tested 1,753 inputs with automatic local SAT replay. Here the exceptions
are as important as the successes.

| Outcome | Inputs | Evidence |
|---|---:|---|
| Published UNSAT proof | 661 | Carcara accepted each proof. For 660, the bytes matched a prior kernel receipt. One required a fresh kernel check. |
| SAT | 991 | Dolmen accepted all models in a separate replay. |
| Query alarm | 101 | The 90-second query limit stopped export. These inputs have no verdict from that run. |

The query limit does not bound the whole export. One successful export
took more than 90 seconds end to end. Separately, seven of 350 mutations
failed during proof construction because a propositional obligation
remained satisfiable. The exporter withheld the proof. Those cases illustrate
why a solver verdict alone cannot measure proof coverage.

## Uninterpreted functions on original files

The {ref}`v45 source audit <cert-original-source-coverage-on-smt-lib-qf-uf-v45>`
obtained both checker verdicts for **21 of 4,252 UNSAT attempts**.
The denominator excludes 109 solving timeouts. The producer and challenge
builder received files stripped of metadata and a final `exit`. Carcara
also checked against the unmodified files. Later work added support for
more source forms. This historical audit is the context for those changes.

The [symmetry exporter](certificate-symmetry.md#which-writer-should-i-run)
has three checked input forms. Carcara and uM accepted the single-pair
example, every size from 2 through 16 independent pairs, and the
projected conjunctions SEQ032 and SEQ015. The last two are individual
SMT-LIB results. SEQ050 failed the original assertion check and Primo
published no proof.

A separate test program handles flat clauses with shared domains.
The {ref}`v61 object replay <uf-object-replay>`
checked all ten archived proofs and rejected nine corrupted or mismatched
cases. On 3,000 generated inputs the test driver agreed with Z3. Both
checkers accepted all 1,500 UNSAT cases, including 754 with a function
between object sorts. The other 1,500 cases were SAT controls. These
inputs use two to four values and one to three fixed terms. They give
no coverage estimate for the broader SMT-LIB corpus.

## Arithmetic on exported clauses

An [upstream checker sweep](../evidence/checker-upstream-full-20261130.md)
replayed 3,739 saved arithmetic inputs that had reached the checker.
At that revision 605 of 605 Real cases and 2,829 of 3,134 integer cases
verified. Another 110 native failures never reached this stage. Keep
both the 305 checker failures and the 110 earlier failures visible when
assessing the full workflow.

The [integer fragment comparison](../evidence/alethe-arithmetic.md#integrated-qualification)
used six paired examples. Both the native cut records and the Alethe
fragments led to kernel proofs of the prepared statements. For a new
integer input, begin with the [version 3 format](qf-lia-certificates.md)
and its reconstruction limits. The public complete Alethe command does
not cover QF_LIA.

## Where to investigate a failure

| Last successful step | Next question |
|---|---|
| Solver returned UNSAT | Can the producer reconstruct the [integer cuts](../leads/lia-split-elimination.md) or [Real coefficients](../leads/lra-conflict-certificates.md)? |
| Theory clauses checked | Do the [SAT input IDs](../evidence/alethe-format.md) refer to the same ordered clauses? |
| Prepared problem refuted | Can the [source reconstruction](../evidence/alethe-preprocessing.md) justify every used clause? |
| Carcara accepted | Can the translator match the [written assumptions](../evidence/alethe-syntax.md) to the challenge and replay each step? |
| Translation exhausted memory | Inspect the [checker profiles](../evidence/um-memory-profile-20261127.md) and [storage experiments](../evidence/um-memory-compaction-20261127.md) for that revision. |

The following reference chapters specify the three conflict formats.
For a deeper account of how each proof route developed, use the
[chapter index](../leads/alethe-certificate-coverage.md). For exact commands and limits, consult the
{download}`run ledger <../run-log.json>`. The
{download}`execution index <../evidence/data/certificate-runs.csv>`
maps historical measurements to the sections that report them.
