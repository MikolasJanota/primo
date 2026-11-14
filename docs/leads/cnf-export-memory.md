# Bounded clause storage for certificate export

Status: implemented; cluster qualification pending. The checklist below was
written before implementation. This is an original
storage/interface change, not a new CORE or MUS algorithm. The selector oracle
and progression mechanism in [the reduction note](theory-lemma-reduction.md)
are unchanged.

## Representation and invariant

Replace the collector's input/theory `sat::Cnf` vectors with private binary
clause files. Keep candidate indices in collection order. Arithmetic witness
reconstruction still reads only selected candidates. The SAT layer receives
only numeric clauses through a replayable source; it never sees files, terms,
SMT-LIB objects or theory proofs.

{exportmemorysource}`sat::ClauseSource <src/sat/clause_subset.hpp>` owns a count and a synchronous reader returning one owned
`Clause`. Its function borrows backing spool/CNF storage, whose owner must
outlive synchronous subset selection. That owner guarantees stable contents
across two increasing-index
passes: validation/maximum-variable discovery, then backend loading. No clause
borrow escapes a read. The compatibility vector API delegates to the same
selector implementation. Empty clauses and empty candidate sets remain distinct.
The entry point is {exportmemorysource}`select_unsat_subset_streamed <src/sat/clause_subset.cpp>`;
the existing `select_unsat_subset` vector interface wraps it. Candidate clauses
are neither reordered nor deduplicated by the source adapter.

{exportmemorysource}`NumericClauseSpool <src/smt/numeric_clause_spool.cpp>` owns the file and optional offsets. Add explicit rewind
for repeatable sequential input passes. Input clauses need no offset array;
selected theory clauses retain one offset per candidate when reduction is on.
At most one source clause and one guarded clause are materialized while loading
the SAT backend. Storage still includes the backend, selectors, indices, terms
and per-lemma arithmetic reconstruction; this is not a constant-memory solver.
{exportmemorysource}`CnfConflictCollector <src/smt/cnf_export.hpp>` owns the input spool and, for
arithmetic or reduction, the numeric candidate spool. QF_UF still writes its
formatted conflict records for selected-range publication. With `none`, binding
closes the input numeric file after formatting. No reduction/witness operation
creates terms. The `rewind` operation cannot reopen a spool for appending:
reading is a permanent state transition, independent of the current cursor.

Expected file work is linear in literal count for each pass. Memory removed is
the retained vector-per-clause and literal payload, independently of expanded
certificate text. No claim that this caused the historical allocation errors
is justified without phase evidence.

## Diagnostics and obligations

Preserve the query outcome/statistics across outer export exceptions. Record
phase IDs for parsing, main solving/collection, CORE/MUS, reconstruction,
publication and completion. Capture Linux current resident/virtual KiB at phase
boundaries and process peak resident KiB; distinguish these from allocation
failure and scheduler OOM. A failed-phase marker must survive an exception
after main UNSAT or completed reduction. Sampling must not retain parser/term
borrows and must use bounded buffers.

{exportmemorysource}`ExportDiagnostics <src/smt/cnf_export.cpp>`, private to the exporter, stores fixed-size phase
snapshots. `:export.failed-phase` is zero unless an exception or incomplete
reconstruction marks failure; IDs are 1 parse, 2 main solve/collection, 3 CORE/MUS,
4 arithmetic reconstruction, 5 publication, 6 completion. Memory keys are
`:export.memory.PHASE.rss-kib`, `.virtual-kib` and `.peak-rss-kib`, where PHASE
is `parse`, `solve`, `core`, `reconstruct`, `publish`, `complete` or `failure`.
Ordinary snapshots measure entry to that phase. The failure snapshot follows
stack unwinding for an outer exception and can therefore be below resident
memory use before unwinding. Peak RSS is the observed process-wide resident-memory
high-water mark; it does not measure a rejected allocation or establish its
virtual-memory cause. `/proc/self/status`
provides Linux current-memory samples, and `getrusage` supplies process peak
RSS. Unvisited phase keys are absent; unavailable fields within a captured
sample are zero. These diagnostics do not intercept native aborts,
OS kills, or exceptions before the export entry point. Phase-statistic recording
itself is best effort under address-space exhaustion.

The outer exception path preserves the current `CheckSatOutcome` rather than
constructing an empty statistics object. A publication error thus retains main
UNSAT and completed reduction. Error result/exit behavior is unchanged. The CLI
also {exportmemorysource}`moves its accumulated input buffer <src/main.cpp>` into one owned string instead of keeping
both the string-stream payload and a full `.str()` copy during solving.

Test replayable versus vector sources, empty/duplicate/tautological clauses,
SAT/UNSAT, MUS minimality, invalid literals, interruption and repeated spool
passes. Existing export bytes/grammar and original candidate indices must remain
unchanged. Qualify native, ASan and a fresh reference/certificate fuzz gate in
SLURM before accepting the change. Compare a small set of native allocation
failures under the same 5 GiB limits and retain phase evidence even if they
remain failures. Do not rerun checker-only failures for this change.

The {exportmemorysource}`new source tests <tests/unit/clause_subset_tests.cpp>` independently replay the returned subset, compare vector
and streamed results, assert the two-pass order, and generate 10,000 candidate
clauses without an owning candidate CNF. {exportmemorysource}`Spool tests <tests/unit/lra_certificate_tests.cpp>` repeat reads after rewind
and reject append even after rewind. The {exportmemorysource}`CLI publication-error regression <tests/cnf_export_cli.py>` checks
that main UNSAT, completed CORE, failed-phase and memory statistics survive.
Qualification results will be recorded separately from these implemented tests.

The [native failure selection](../../benchmarks/certificate-regressions/native-export-memory-20261114/selection.json)
contains the fastest historical allocation failure from each of three NEC
families and the one native SAT-adapter API-state crash. The paired replay
workflow runs baseline and candidate sequentially per case under the same 5 GiB
address-space limit and a 5 GiB SLURM allocation, with no external time/file cap.
It writes certificates to `/dev/null` and starts no checker. A successful native
export is therefore distinct from a kernel-verified artifact. Binary identities,
phase statistics, exits and Linux `wait4` per-child peak RSS remain in per-variant logs.
The harness checks exit status before accepting a printed answer.
