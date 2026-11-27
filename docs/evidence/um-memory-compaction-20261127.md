# uM memory compaction: checked NEC replay

The isolated uM storage candidate gets the previously failing NEC
`getoption_directories/prp-6-48.smt2` through independent kernel verification
at the unchanged **5 GiB per-process address-space limit**. The
[earlier profile](um-memory-profile-20261127.md) supplied the allocation targets.
No Primo solver, certificate syntax, kernel rule or axiom was changed.

This is a tested candidate for author review, not an integrated upstream change
or a new full-corpus result. Source-to-CNF correctness remains outside this
checker boundary.

## Representation and invariants

The two-patch
{download}`uM series <../../benchmarks/checker-regressions/um-memory-compaction-20261127/um-memory-compaction.mbox.gz>`
starts from `35d18f040b58fab5a2f42be9efe7b9224b895e8d` (the qualified UART fix
on upstream `4363cf2a8501bbaab3e2e48f303b7bc019b245f9`). The first candidate is
`18eea53e5b30c0d0c8b26d57231cabb84a29483e`; the combined candidate is
`2c9e59b6688466e1399509a5997a5a26195db59c`. The series includes the original
design checklist in `sat/Memory-layout.md` and targeted regression tests.

**Clause headers and optional proof data.** The
{umcompactsource}`layout patch hunk <benchmarks/checker-regressions/um-memory-compaction-20261127/um-memory-compaction.mbox#L431>`
defines the split. The LRAT session still owns stable
`Clause` addresses until teardown, indexed by ID and linked through the session.
The header now occupies **112 bytes**, versus 224 previously. It keeps literal
lists, activity, needed marks, hint offsets and goal/use planning information.
A nullable `ClauseProof` pointer owns another 112 bytes only when signed import
or replay requires proof data: theorem handles, signed nodes, filter data,
deferred recipes and dependency pins. Dependency/goal planning allocates no
proof payloads. It still checks references and deletions even for skipped rows.

Deletion releases an unpinned payload after its dependent filter/theorem
resources in the
{umcompactsource}`release patch hunk <benchmarks/checker-regressions/um-memory-compaction-20261127/um-memory-compaction.mbox#L776>`.
Pinned deleted clauses survive until the last deferred recipe
releases them; headers remain for validation. Teardown removes remaining recipe
pins before freeing payloads and headers. The new regression asserts that
planning leaves every payload absent, including seekable and nonseekable paths.
The existing replay/rejection tests exercise missing proofs, self/forward/deleted
references, skipped rows, repeated sessions and both proof backends. The
`MICROMATH_FILTER_PROFILE=1` diagnostic reports header size and peak live payload
count, making the mechanism observable.

**Sparse free-list links.** The
{umcompactsource}`slot-storage patch hunk <benchmarks/checker-regressions/um-memory-compaction-20261127/um-memory-compaction.mbox#L913>`
in `prover/core/theory.c` replaces the dense 24-byte
`FreeRun` with an 8-byte-per-slot `slot_aux` array and optional link pages.
The dense array preserves free-range boundary lengths and exact live scratch
frame ownership. Previous/next links exist only in allocated 128-slot pages
containing linked free-range heads. Removing the last head detaches the page;
at most one empty spare is retained to avoid allocation churn during import.
The {umcompactsource}`link/unlink patch hunk <benchmarks/checker-regressions/um-memory-compaction-20261127/um-memory-compaction.mbox#L978>`
shows the page ownership operations.
The allocator keeps its bins, fit selection, coalescing, scratch-return semantics
and full-width indices. The regression preserves adjacent reserved theorems
across link-page boundaries while growing metadata and reusing scratch storage.
The existing reference-model test also checks 4,096 allocator operations.

These are representation changes based on the local design note, not a claimed
implementation of a new paper algorithm. Stable headers remain linear in all
trace IDs; payloads track proof-bearing clauses. Highly fragmented slot storage
can still occupy every link page, so the sparse saving is workload-dependent.
The series touches no `kernel.*`, `implementations/` or axiom files.

## Memory at the same checkpoint

SLURM array **473995** stops each producer at entry to `sat_lrat_replay`, after
input preparation and before replay. The
{umcompactsource}`GDB commands <scripts/um_compaction_checkpoint.gdb>` read the
inferior's `/proc/PID/status`; these are producer address-space/resident figures,
not aggregate scheduler maxima or debugger memory.

All three snapshots have exactly 7,264,611 clause headers, kernel capacity
16,151,241, 12,516,158 reserved theorems and five live scratch theorems. The two
candidates have 330,617 live proof payloads. This holds execution progress
constant for the memory comparison.

| Variant | Virtual memory (GiB) | Resident memory (GiB) |
| --- | ---: | ---: |
| Qualified baseline | 4.73 | 4.19 |
| Clause split only | 4.03 | 3.49 |
| Clause split and sparse links | **3.78** | **3.47** |

The combined virtual-memory saving is **994,212 KiB (970.9 MiB)**; resident
saving is 739.7 MiB at this checkpoint. Sparse links reduce reserved address
space more than resident pages here because much of the old dense link array
was not resident. The combined snapshot has three live link pages, a historical
peak of 277, and a 131,072-pointer page index. None of these snapshots is an
entire-run peak or a verified proof by itself.

## Complete replays and correctness gates

The matched representative replays use the same saved challenge and validated
duplicate-CNF-omitted witness envelope as the original diagnosis. Both files
are hashed before replay. No native solver is rerun. The
{umcompactsource}`saved-pair runner <scripts/replay_um_saved_pair.py>` verifies
the clean pinned checkout, qualified executable hashes and SAT binary, then
pipes `--raw` producer output directly to the independent kernel. Acceptance
requires both exits zero, `challenge proven`, and no inconsistency marker.

| Variant on `prp-6-48` | Outcome | SLURM job |
| --- | --- | ---: |
| Baseline | Allocation failure reported as `signed SAT SUB2` | 473985 |
| Clause split only | Gets further; fails growing slot ownership arrays | 473986 |
| Combined | **Independently verified** | 473989 |

The combined run exports and independently checks **96,446,457 proof steps**.
Its producer completes in 103.9 seconds with peak RSS 4,811,744 KiB; the kernel
exits zero with peak RSS 757,648 KiB. The failures stop earlier, so their runtimes
and peak RSS are not a speed or peak-memory comparison against the completed
run. At completion the session reports a peak of 731,215 proof payloads,
compared with 7,264,611 retained headers.

Both candidates pass the existing `check-sat`, `check-sat-filters`, `check-lra`,
`check-lia` suites and `build/tests/test-theory` on SLURM (**474005**, **474006**).
The initial targets (**473984**, **473987**) had silently skipped the LRA/LIA
end-to-end scripts because CaDiCaL was absent from their discovery path. A
symlink to the qualified executable at `sat/cadical/build/cadical` enables those
scripts and the optional SAT pigeonhole controls in the successful reruns.
The original partial receipts are retained, not counted as full-suite coverage.
The combined allocator/planner tests pass ASan and UBSan (**473993**).
Leak detection is disabled for process-lifetime library storage; this is not
a leak-free claim. ASan's shadow mapping uses a separate build without the
5 GiB virtual-address restriction, retaining the requested 5 GiB SLURM task
allocation. The initial sanitizer link failed for missing compute-node runtime
libraries (**473988**); privately provisioned, signature-checked Rocky Linux
runtime packages fixed the environment before the successful rerun.

The fresh
{umcompactsource}`randomized gate <scripts/fuzz_um_clause_storage.py>`
(**473991**, seed 20261127) checks **1,000 generated UNSAT CNFs** with pinned
CaDiCaL and both signed/filter backends: **2,000 independently verified proofs**,
zero failures, crashes, timeouts, parser/type errors, unsupported cases or
reference disagreements. The generator blocks every assignment on 2–5 selected
variables, then adds redundant clauses and permutations. It is a focused
storage/replay gate, not broad arithmetic fuzzing or SAT-model validation.

Four saved application controls also independently verify in array **473998**:
UART and clock synchronization (LRA), FISCHER fairness and CIRC bit-adder (LIA).
These are selected regressions, not a rerun of the full sweep.

The other three previously allocation-failing NEC inputs are also replayed
with the combined candidate:

| Inventory row / NEC file | Outcome | SLURM job |
| --- | --- | ---: |
| 96 / `prp-12-48.smt2` | Independently verified | 474002 |
| 3165 / `prp-13-48.smt2` | Independently verified | 474003 |
| 121 / `prp-7-48.smt2` | Still fails: `shared theorem allocation` | 474004 |

Together with row 3190, **three of the four NEC failures recover**. The remaining
row is rejected by the downstream kernel after the producer's allocation
failure leaves an incomplete stream; it is not counted as verified or as a
new semantic rejection. Its producer peak RSS is 4,847,688 KiB. The two storage
changes do not eliminate all 5 GiB failures. Further proof-sharing memory work
and reducing the Boolean encoding are separate investigations, not implemented
in this candidate.

Every release replay retains the 5 GiB address limit per child, requests
`--mem=5G`, and has no external stage deadline or file-size cap. Scheduler batch
MaxRSS can exceed the requested allocation: for the combined representative it
reports 5,920,480 KiB across the task. The evidence therefore establishes the
per-process address limit, **not a strict 5 GiB aggregate pipeline ceiling**.

## Reproduction and evidence

The patch mailbox is gzip-compressed to preserve literal patch context bytes.
On a separate uM checkout at the stated base:

```sh
gzip -dc um-memory-compaction.mbox.gz | git am
```

Build with the existing qualified workflow, then use the
{umcompactsource}`suite wrapper <scripts/slurm_test_um_compaction.sbatch>`,
{umcompactsource}`sanitizer wrapper <scripts/slurm_asan_um_compaction.sbatch>`,
{umcompactsource}`fuzz job <scripts/slurm_fuzz_um_clause_storage.sbatch>` and
{umcompactsource}`saved-pair job <scripts/slurm_replay_um_saved_pair.sbatch>`.
Supply private workspace/checker/input paths through their required variables.
Validate every batch file and run the workspace preflight immediately before
submission. Kernel proofs are piped rather than retained as large files.

The [ledger](../coverage/um-memory-compaction-20261127.json) and
{download}`sanitized receipts <../../benchmarks/checker-regressions/um-memory-compaction-20261127/results-metadata.tar.gz>`
record exact input/executable hashes, commands, revisions, scheduler states,
test/fuzz output, debugger snapshots, actual measured workflow variants and
runtime-package checksums. Final wrapper cleanup only adds explicit
`subprocess.run(check=False)` and exception reporting; measured source variants
remain archived. Author integration and a new full-corpus evaluation are
outside this selected candidate result.

## Code-review fixes: qualification and deterministic boundaries

The follow-up review identified three validation gaps. The corrected workflows
are pinned in Primo commit `753160b3`; they preserve the historical measurements
above and make future gates enforce the evidence they claim.

The {umreviewsource}`suite qualification helper <scripts/qualify_um_tests.py>`
checks the clean candidate and build receipt, verifies the qualified CaDiCaL
hash, and provisions the expected test-discovery symlink when absent. An
existing wrong or dangling target is rejected. After the suite, skipped-test
messages or either missing LRA/LIA success marker cause failure. The
{umreviewsource}`batch wrapper <scripts/slurm_test_um_compaction.sbatch>` writes
`FINISHED` only after these checks, the allocator test, and a final binary-hash
check pass. Thus the earlier partial-suite outcome cannot silently recur.

The {umreviewsource}`build qualifier <scripts/replay_checker_update.py>` now
requires the first line of `revision.txt` to equal the requested clean Git
revision. It rejects duplicate or unexpected executable inventories and changed
files. Historical six-executable arithmetic receipts remain supported; new
builds qualify eight executables, including `sat/build-challenge` and
`sat/prove-lrat`. The
{umreviewsource}`fuzz runner <scripts/fuzz_um_clause_storage.py>` requires
`--checker-git` and `--build-report`, verifies those SAT executables as well as
the axioms builder and independent checker, and records the executable hashes
and its own script hash. Source HEAD alone no longer qualifies a fuzz run.

The {download}`boundary regression follow-up <../../benchmarks/checker-regressions/um-memory-compaction-20261127/um-review-boundary.mbox.gz>`
applies on the two-patch candidate `2c9e59b` and yields uM
`03cac15475870041772e942d03bca21d19626653`. The test computes actual 128-slot
boundaries from absolute theorem IDs and asserts that the reserved adjacent
pairs straddle them. A read-only `theory_slot_capacity()` query lets it request
the entire old capacity while reservations remain live, forcing and asserting
metadata growth. The query exposes no mutable storage and performs no proof
operation. The follow-up includes an updated design note; it changes no kernel,
axiom, clause representation or allocator algorithm.

SLURM job **474028** passes ten targeted Python regressions, including rejection
of stale receipts, replaced SAT executables, wrong solver discovery, skipped
tests and missing success markers. The complete SAT/filter/LRA/LIA suites and
the forced-growth allocator regression pass **474029**, with no skipped tests;
ASan/UBSan pass **474032**. The freshly qualified fuzz gate **474030** passes
1,000 generated cases and 2,000 independent kernel checks at seed 20261127.
The release build receipt is **474027** and includes all eight executable
hashes. These are validation results, not a new memory or speed comparison.
The saved row-3190 NEC replay also independently verifies in **474031**, with
both producer and kernel exits zero, under the release 5 GiB address limit.

The [review-fix ledger](../coverage/um-review-fixes-20261127.json) and
{download}`review-fix receipts <../../benchmarks/checker-regressions/um-memory-compaction-20261127/review-fix-results-metadata.tar.gz>`
retain measured workflow source, qualification JSON, regression output, build
hashes and scheduler accounting. The source-to-CNF and aggregate-memory limits
described above still apply. This follow-up does not address the remaining
shared-theorem allocation failure or establish new full-corpus coverage.

The subsequent [efficiency review](um-efficiency-review-20261127.md) measures
the throughput tradeoff separately: the clause split is nearly neutral on four
controls, while the combined variant takes 4.2–9.3% more producer time than
baseline in an interleaved comparison. It preserves the memory-bound
verification results above.
