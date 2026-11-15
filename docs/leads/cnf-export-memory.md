# Bounded clause storage for certificate export

Status: clause storage and single-query CLI failure handling qualified. The checklist below was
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
Qualification results follow below, separately from the implemented test contract.

The [native failure selection](../../benchmarks/certificate-regressions/native-export-memory-20261114/selection.json)
contains the fastest historical allocation failure from each of three NEC
families and the one native SAT-adapter API-state crash. The paired replay
workflow runs baseline and candidate sequentially per case under the same 5 GiB
address-space limit and a 5 GiB SLURM allocation, with no external time/file cap.
It writes certificates to `/dev/null` and starts no checker. A successful native
export is therefore distinct from a kernel-verified artifact. Binary identities,
phase statistics, exits and Linux `wait4` per-child peak RSS remain in per-variant logs.
The harness checks exit status before accepting a printed answer.

## Qualification on 14 November 2026

Native revision `11211ba3` was built in SLURM job `392077`. Job `392078`
passed `make check` (50 CTest checks; 411 Python unit tests, two skipped) and all 50
ASan tests. Fresh export gates passed 1,000 UF cases (job `392084_0`), 1,000
generated LRA cases plus eight focused cases (`392084_1`), and 1,000 LIA cases
(`392079_0..3`). There were no wrong answers, crashes, invalid artifacts,
timeouts or reference disagreements. UF/LRA exercise `none`, `core` and `mus`;
LIA uses CORE and independently checks its 591 UNSAT certificates, with 409
SAT agreements. The reference is Z3; arithmetic replay additionally uses the
independent numeric certificate checker and CaDiCaL.

Paired job `392094` reproduced all four historical native errors in baseline
`a5123159`; the candidate completed main UNSAT, CORE and native export for all
four under the same 5 GiB address-space and task-memory limits:

| NEC input suffix | Baseline | Candidate | Candidate peak RSS (GiB) |
| --- | --- | --- | ---: |
| `getoption_group/prp-44-46.smt2` | `std::bad_alloc` | exported | 4.46 |
| `checkpass/prp-7-49.smt2` | `std::bad_alloc` | exported | 3.70 |
| `checkpass_pwd/prp-61-49.smt2` | `std::bad_alloc` | exported | 4.40 |
| `checkpass_pwd/prp-52-45.smt2` | SAT-adapter API-state error | exported | 3.91 |

This establishes native export completion for the selected cases. Their output
was discarded; no saved certificate or Micromath result is claimed. Earlier
baseline failures still have no reliable phase statistics, and disappearance
of this API-state error is not a general fix for exception safety in callbacks.
Peak RSS is not uniformly lower: successful runs do more work before exiting,
and the address-space limit controls virtual allocations. Successful exports
took 85–109 seconds; comparison with baselines that failed earlier is not a
speed comparison. Process RSS is still several GiB at publication while
frontend/query state remains live; this measurement does not attribute the
retained memory to a particular owner. Releasing that state before publishing
is outside this storage change.

Whole-tree clang-tidy and advisory include cleaning covered 145 translation
units each, with no missing/changed inputs and no unused-include blockers.
Existing baseline diagnostics remain. The new phase enum size advisory and
the include-cleaner complaint about POSIX `rusage` are nonblocking: the enum
has fixed cardinality and the public `<sys/resource.h>` header is included.
This is not a claim that the complete static baseline is clean.

The [qualification ledger](../coverage/native-export-memory-20261114.json)
records pairs, phase snapshots, source/binary identities, seeds, commands,
limits and artifact paths. Preliminary job `392083` never launched Primo
because compute nodes lack `/usr/bin/time`; the replay switched to standard
library `wait4` accounting and was rerun. That launch failure is not solver
evidence. Source-to-CNF correctness remains outside the certificate boundary.

## Full native-error cohort at `11211ba3`

The [remaining-error replay](../coverage/native-export-remaining-20261114.json)
(job `392100`) ran the other 43 historical native allocation failures with the
candidate only: 30 completed export and 13 failed. Combined with the four paired
cases, **34 of 47** historical native errors now complete native export. Output
was discarded, so these are not independently verified certificate recoveries.

Eight remaining failures report `std::bad_alloc` with phase 2: the main
preparation/solving/collection call had not returned to the export wrapper.
Five abort in `disconnect_external_propagator` during cleanup and cannot return
normal outcome statistics. Two instrumented allocation probes (job `392147`)
locate representative failures more precisely:

- Original case 3 stops while growing CaDiCaL watch storage during original
  clause insertion from `BooleanClausifier::encode`.
- Original case 488 stops while growing CaDiCaL compact-binary storage during
  SAT preprocessing/gate extraction inside `solve`. This supports interpreting
  its later API-state error as a secondary cleanup symptom.

These are allocation sites in the native SAT path. They do not measure which
owners account for the total resident footprint. The two stacks do not establish
the exact allocation site of every other failure, and instrumented timings are
not speed measurements. The 97 separate arithmetic-reconstruction failures were
not rerun by this native allocation campaign.

## SAT allocation failure boundary

Implemented and qualified at `0b00c309`. The checklist was written before this
failure-policy implementation. The 43-case expansion found
further allocation failures inside main CaDiCaL, including one while inserting
clause watches and one while extracting gates in SAT preprocessing. The latter
can unwind out of `solve` while its API state remains `SOLVING`; later ordinary
disconnect calls then abort and obscure the original exception.

The basis is the pinned
[CaDiCaL 3.0.0 public API state contract](https://raw.githubusercontent.com/arminbiere/cadical/7b99c07/src/cadical.hpp),
especially its states/transitions and `solve` pre/postconditions. Destruction
requires a valid state, and asynchronous termination is not used as a guessed
recovery operation after C++ unwinding. No SAT algorithm is changed here.

For the single-query CLI exporter, install a thread-local, nonreturning
allocation-failure handler around the query. {exportfailuresource}`CadicalBackend::solve <src/sat/cadical_backend.cpp>` catches
only `std::bad_alloc`, calls the installed handler while caller-owned views
are still alive, and does not pretend to return SAT/UNSAT/unknown. The CLI
handler writes a failure marker and at most 256 message bytes, flushes stderr and uses
`_Exit(2)` so invalid-state destructors are never called. The OS releases the
process's memory and anonymous spools. Successful calls restore the previous
handler; library calls without this policy keep their existing behavior.
This is process failure handling, not in-process backend recovery. Embedded
library recovery from an allocation exception inside CaDiCaL remains unsupported
by this change; no failure handler is installed for other CLI modes.

{exportfailuresource}`sat::SolveAllocationFailureHandler <src/sat/cadical_backend.hpp>` is a nonthrowing function pointer, not an
owner of solver data. `exchange_solve_allocation_failure_handler` returns the
previous thread-local value. The {exportfailuresource}`CLI's ExportSolveFailureScope <src/main.cpp>` owns that saved
pointer for one export call; `end_failed_export_solve` writes
`:sat.solve-allocation-failure 1` before the truncated exception message. A
registered handler returning instead of terminating violates the contract and
calls `std::terminate`. The allocation path returns no solver result.

An optional nonthrowing numeric phase observer in {exportfailuresource}`CheckSatOptions <src/smt/check_sat.hpp>` lets the
CLI write `:export.current-phase` on phase entry when `--stats` is active.
It observes no terms or solver objects. Thus the last phase survives a fatal
SAT allocation error even though normal outcome statistics cannot be returned.
The output format and ordinary solver options are unchanged.

{exportfailuresource}`Test the fatal hook in a forked unit process <tests/unit/sat_backend_tests.cpp>` with a deterministic throwing
external model callback: the parent must observe the chosen failure exit,
not a SAT result or an API-state abort. Repeat native/ASan and fresh generated
export gates before accepting the policy. Rerun the full 47-error native
cohort with the updated binary; distinguish successful native export from
resource-error reporting and independent certificate verification.
The {exportfailuresource}`CLI publication-error regression <tests/cnf_export_cli.py>` also requires a durable phase breadcrumb.

### Failure-boundary qualification

The [failure-boundary ledger](../coverage/native-sat-allocation-boundary-20261114.json)
records the clean build (`392151`), native/Python and ASan verification (`392152`),
fresh LIA and UF/LRA export gates (`392153`, `392154`) and all 47 native-error
replays (`392159`). All 50 CTest checks, 414 Python unit tests (two skipped),
50 ASan CTest checks, and 3,000 generated cases plus eight focused LRA cases
passed. Static and advisory include scans covered 145 translation units each
with no missing/changed inputs and no unused-include blockers; existing baseline
findings remain.

The same 34 inputs complete native export as at `11211ba3`. The remaining 13
all exit with status 2 and `std::bad_alloc`; every one retains phase 2, before
CORE extraction. Exactly the five prior teardown-abort cases now emit
`:sat.solve-allocation-failure 1`. There are no SAT-adapter API-state aborts
in this rerun. The eight ordinary allocation exceptions still use the outer
exception-reporting path. This qualification establishes clean failure reporting
for the cohort, not an ability to solve those 13 within 5 GiB or recover inside
the embedded SAT library. Native outputs are discarded, so no real-case kernel
verification count is increased.

## Recorded checker allocation failures: metadata inspection

The [15 November inspection](../coverage/checker-allocation-inspection-20261115.json)
examines all 303 recorded checker allocation diagnostics from the original
streaming jobs `385542` and `385545`, with 72 verified NEC cases from those jobs
as controls. These are historical native `a5123159` / checker `62353d2d`
results, not replays of the current native build. The inspection reads saved
summaries, native statistics, diagnostic logs and file sizes; it executes no
solver or checker and changes no verification counts.

| Recorded allocation diagnostic | Cases | Smallest saved CNF | Smallest saved challenge |
| --- | ---: | ---: | ---: |
| Challenge builder: term index | 71 | 907 MB | absent |
| Producer: challenge loading | 126 | 458 MB | 567 MB |
| Producer: Boolean selection | 32 | 680 MB | 841 MB |
| Producer: other proof structures | 74 | 229 MB | 321 MB |

Sizes are decimal MB, rounded to the nearest MB. The two minima in a row
need not belong to the same instance. The last row comprises free-list (29),
SAT (29), shared-theorem (8), SMT-root (6), node-page (1) and Boolean-memo (1)
allocation diagnostics. All 232 launched producers use the
[raw proof pipeline](../evidence/checker-replay-20261110.md): executed proof
steps stream to the kernel, and these allocation failures still occur in that
mode.

All 303 cases are NEC benchmarks. Their source files are 94–431 KB, but their
exported CNF statements contain 2.68–16.48 million clauses and occupy
229–1,404 MB. The median expansion in file bytes is about 4,090 times. Among
the 298 cases with native statistics, the median binary-clause fraction is
97.5%. These measurements make the size of our Boolean encoding a useful
investigation target; they do not yet establish unnecessary duplication or
identify a faulty transformation.

CORE reduction has completed in the 298 cases with statistics. Their median
retained theory-lemma count is five; 45 retain none. For example,
`nec-smt/large/checkpass/prp-37-46.smt2` retains zero lemmas but exports
8,113,615 clauses, a 680 MB statement and an 841 MB challenge before the producer
reports Boolean-selection allocation failure. Arithmetic coefficient proofs
from retained theory lemmas cannot explain those 45 failures. Arithmetic source
terms, Boolean conversion and SAT proof work still remain.

There is also no universal failure threshold based only on file size. The
smallest failing statement, `large/getoption_directories/prp-7-46.smt2`
under `nec-smt/`, is 229 MB with a 336 MB challenge and 27 retained lemmas;
the producer reports free-list allocation failure. Conversely,
`nec-smt/med/checkpass_pwd/prp-28-31.smt2` verifies with a 304 MB statement,
a 382 MB challenge and 11 retained lemmas. Instance-dependent live structures
and proof work can matter as well as input size.

For all 72 verified NEC controls, the producer reports proving only
1.29–4.66% of source clauses for the chosen LRAT proof (median 3.00%). In the
last example, it reports 58,714 of 3,653,969 source clauses. The full challenge
is nevertheless supplied to the producer and kernel. This motivates studying
source-clause reduction in addition to theory-lemma reduction; it does not
predict the memory savings or establish a smallest necessary clause set.

The {arithmeticstreamsource}`streaming adapter <scripts/stream_arithmetic_certificate.py>`
sets 5 GiB address space per child, with no external stage timeout or file-size
cap; the {arithmeticstreamsource}`SLURM wrapper <scripts/slurm_stream_arithmetic_certificates.sbatch>`
requests 5 GiB for the whole task. Allocation messages
do not prove scheduler OOM or identify the failed allocation size. Native exits
zero in 298 cases; five have exit `-9`, which may reflect workflow cleanup.
Concurrent stages and wait timestamps do not establish memory overlap at the
failure instant. No peak-memory or checker-internal attribution is claimed.
