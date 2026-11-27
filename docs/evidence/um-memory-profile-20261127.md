# Where uM retains memory during a failing replay

Standard heaptrack and Valgrind Massif recordings identify retained SAT proof
metadata as the largest memory target in one NEC QF_LIA failure. This is the
saved `nec-smt/large/getoption_directories/prp-6-48.smt2`, inventory row 3190,
previously diagnosed as theorem-storage exhaustion reported as `signed SAT
SUB2`. **No memory optimization is implemented or claimed here.**

## Input, tools and acceptance boundary

The native certificate already has a CORE reduction: **43 theory lemmas**.
It still describes 2,891,826 native CNF clauses. uM's Boolean encoding declares
2,980,028 source/gate clauses plus the 43 conflict clauses. Reducing the theory
lemmas therefore does not remove the dominant Boolean input on this example.

The producer is the qualified patched uM revision
`35d18f040b58fab5a2f42be9efe7b9224b895e8d`, based on upstream
`4363cf2a8501bbaab3e2e48f303b7bc019b245f9`; `smt/prove-lia` SHA-256 is
`719c930e30e99e4b231a8565a2af586829baf8c91b80c5594c4171a2d74a67be`.
No checker source was changed for profiling. The unchanged saved challenge is
365,647,718 bytes. Its matching 11,359,675-byte witness envelope omits only the
duplicate CNF ignored by the uM parser, retaining the signature and integer
witnesses. The [earlier diagnosis](checker-update-20261124.md#four-logic-labels-reclassified-as-allocation-failures)
explains that adapter and its validation boundary. It is not a standalone
native certificate for the omitted CNF.

SLURM array **473935** runs heaptrack 1.4.0 and Valgrind 3.22.0 Massif on this
same saved pair. Peak-only heaptrack analysis is job **473940**; the GDB
failure snapshot is **473939**. Producer stdout is discarded: these runs
produce **zero newly kernel-verified proofs**, rerun no native solving, and
make no claim about the entire failure population.

Both producer invocations use `--raw`, a 5 GiB inherited address-space limit,
two requested CPUs and `--mem=5G`, with no external deadline or file-size cap.
Profiler/helper overhead affects execution: SLURM batch MaxRSS is 5,593,456 KiB
for heaptrack and 6,180,604 KiB for Massif, above the requested task allocation.
These receipts do **not** establish a strict 5 GiB aggregate cgroup ceiling or
native RSS. The child address limit remains 5 GiB. Timings and abort locations
are diagnostic observations, not uninstrumented performance comparisons.

## Simultaneous heap budget

Heaptrack records **4,863,684,100 bytes (4.53 GiB)** of live requested heap at
its global peak. The table groups disjoint entries from
`heaptrack_print --flamegraph-cost-type=peak`; it does not add independent
per-function maxima. MiB means 1,048,576 bytes.

| Retained allocation owner | MiB at the same peak |
| --- | ---: |
| LRAT addition records, `plan_dependencies` | 915.3 |
| Declared input records, `sat_lrat_declare` | 636.6 |
| Theorem-slot bookkeeping, `grow_slots` | 656.0 |
| Kernel theorem array, `_set_thm` | 492.9 |
| Theory node pages, `node_create` | 442.4 |
| Definition hash index, `collect_definitions` | 256.0 |
| Boolean encoding clause records and literal buffers | 260.6 |
| Signed clause nodes | 166.3 |
| LRAT clause-ID hash table | 128.0 |
| Other allocations | 684.3 |

There are 72,632,010 allocation calls in the recording. Heaptrack's final
“leaked” total is memory still live when the failed producer exits; it does
not establish a leak. Massif's separate page-based recording already accounts
for 1,500,995,584 mapped bytes at snapshot 3 during initial state import,
before SAT proof replay. Its largest recorded total is 5,246,877,696 bytes
(4.887 GiB). Mapped pages include
more than requested heap; Valgrind also reports a `brk segment overflow`
warning. Subtracting these two different instrumented processes' totals would
not measure fragmentation.

## Representation and likely savings

The [LRAT session's `Clause` type](https://git.olsak.net/mirek/Micromath/src/commit/4363cf2a8501bbaab3e2e48f303b7bc019b245f9/sat/lrat-internal.h#L21)
combines an ID, activity/dependency marks and hint offsets with signed proof
nodes, theorem handles, filter state, use counters and optional goal data.
The session owns stable records through its linked list and clause-ID index.
[Input declaration](https://git.olsak.net/mirek/Micromath/src/commit/4363cf2a8501bbaab3e2e48f303b7bc019b245f9/sat/lrat.c#L72)
and the [dependency pass](https://git.olsak.net/mirek/Micromath/src/commit/4363cf2a8501bbaab3e2e48f303b7bc019b245f9/sat/lrat-plan.c#L67)
allocate the same full record. The measured allocation size is **224 bytes**.
All 4,284,540 addition records and 2,980,071 declared records survive at the
measured peak: together **1,627,272,864 bytes (1.52 GiB)**.

`--raw` disables proof-export analysis; it does not bypass this LRAT dependency
pass. The pass validates active, earlier clause references, stores offsets into
the seekable LRAT file, and walks dependencies backwards from its roots. It
frees each row's temporary literals and hints, but retains full clause records.
[Preparation and replay](https://git.olsak.net/mirek/Micromath/src/commit/4363cf2a8501bbaab3e2e48f303b7bc019b245f9/smt/prove-lra.c#L181)
then construct signed proofs for selected inputs. Piping the eventual proof
output cannot release these session-owned records by itself.

The first proposed change is to separate compact ID/planning records from
optional signed/filter proof payload. The representation must preserve stable
lookup, deletion/activity validation, rejection of forward/self references,
unit/empty roots, goal/use information and replay lifetimes. A smaller
allocation of the existing struct would be unsafe; this needs an actual type
and ownership change. Saving even 64 bytes per record would remove about
443 MiB for this record count, but **that is an illustrative layout estimate,
not an achieved or validated saving**.

The second target is
[dense theorem-slot metadata](https://git.olsak.net/mirek/Micromath/src/commit/4363cf2a8501bbaab3e2e48f303b7bc019b245f9/prover/core/theory.c#L120).
GDB observes a capacity of 16,777,216 slots. Each has 24 bytes of `FreeRun`,
8 bytes of references, 8 bytes of definition ownership and one byte of state:
384 + 128 + 128 + 16 = **656 MiB**, separate from kernel theorem bodies.
Sparse boundary metadata or a split representation deserves investigation.
However, `FreeRun.length` also tracks live scratch-frame ownership, so the
fields cannot simply be deleted from allocated slots without preserving that
invariant.

At the failure, GDB reports 16,151,212 reserved slots and 29 live scratch slots,
against a kernel capacity of 16,151,241 theorem bodies. The kernel array is
almost entirely live. It is not principally an unused-capacity problem.
There are also 14,437,885 live node definitions and a 33,554,432-entry
definition index (256 MiB). Dropping referenced definitions would invalidate
proof construction; reducing that footprint requires a separate lifetime or
representation analysis. Compact LRAT records are the better first target
from this profile.

## Reproduction and retained evidence

The {ummemorysource}`profiling runner <scripts/profile_um_memory.py>` verifies
the clean pinned checkout, six qualified executable hashes and the SAT binary
before hashing the two input files. The
{ummemorysource}`SLURM array <scripts/slurm_profile_um_memory.sbatch>` profiles
the producer; the
{ummemorysource}`offline analysis job <scripts/slurm_analyze_um_heaptrack.sbatch>`
can repeat peak attribution without rerunning it. The
{ummemorysource}`debugger batch <scripts/slurm_um_memory_snapshot.sbatch>` uses
{ummemorysource}`revision-specific commands <scripts/um_memory_snapshot.gdb>`
to read allocator counters at the failure. No profiler changes kernel rules.

Stage these workflows and their imported Python modules using
{source}`scripts/slurm_stage_manifest_files.py`. Supply the qualified workspace,
checker revision, build receipt, input pair, SAT executable and private tool
prefix through the variables required by the batch files. Validate the scripts
and run the workspace preflight immediately before `sbatch` as described in
the {ummemorysource}`benchmark procedure <skills/benchmarking/references/execution.md>`.
Disable online debug-symbol
lookups with `DEBUGINFOD_URLS=`. The exact sanitized commands, six executable
hashes, package checksums and scheduler accounting are in the
[machine-readable ledger](../coverage/um-memory-profile-20261127.json) and
{download}`metadata archive <../../benchmarks/checker-regressions/um-memory-profile-20261127/results-metadata.tar.gz>`.
The archive includes peak call stacks, complete Massif snapshots, GDB counters
and the actual measured workflow variants. The 250 MB raw heaptrack recording
and 9.8 MB interpreted trace remain in the cluster result directory named by
the ledger.

The measured runner enabled verbose per-clause slot statistics. The committed
runner disables that flag and compresses stderr after completion, avoiding
gigabytes of diagnostic text; this cleanup was syntax/lint checked, not
remeasured. Initial heaptrack analysis failed for a missing compute-node Boost
library; private dependency installation and job 473940 recovered the complete
recording. A stalled symbol lookup, an invalid initial GDB invocation and a
cancelled full-timeline conversion are recorded separately and excluded from
the measurements. None is classified as a checker regression.

## Sources and implementation status

The allocation interpretation follows the
[heaptrack documentation](https://github.com/KDE/heaptrack) and
[Massif manual](https://valgrind.org/docs/manual/ms-manual.html).
The ownership explanation comes from the pinned uM source linked above;
the UART normalization patch does not change these allocation sites.
The two representation changes are proposals derived from this profile.
Neither is an implementation of a new proof algorithm, and neither has yet
been tested for memory improvement or proof preservation.

The subsequent [compaction experiment](um-memory-compaction-20261127.md)
implements these two representation changes in an isolated uM candidate and
records the measured saving and independent replay result. The profile above
remains the historical pre-change measurement.
