# uM shared-theorem index without duplicate bodies

The candidate removes the duplicate theorem body from the shared index. Each
bucket now stores an 8-byte theorem handle instead of a 40-byte body/handle
pair on the measured 64-bit platform. Exact equality still compares all four
fields (`out`, `f`, `x`, `y`) of the statement `out = f(x,y)`, read from the
kernel through that handle.

This follows the [storage efficiency review](um-efficiency-review-20261127.md).
It changes the prover cache, not the kernel, axioms, arithmetic witnesses,
statement translation or Primo's solver. The existing clause and sparse-slot
changes remain in the candidate.

## Representation and lifetime

The measured and qualified code is uM
`05cda8633283fc2fd82a47807817a5e2979d60c2`, based on
`03cac15475870041772e942d03bca21d19626653`. A documentation-only child,
`3fb6d6018cbda7a74ccedfea92f1bb2f1ab53609`, corrects the design note's
complexity and kernel-query terminology. Its C, headers and tests are
byte-identical to the qualified code. The
{download}`patch and local design note <../../benchmarks/checker-regressions/um-sharing-handles-20261127/um-sharing-handles.mbox.gz>`
include both commits. The browsable pinned patch locates the
{umsharesource}`handle table and cache operations <benchmarks/checker-regressions/um-sharing-handles-20261127/um-sharing-handles.mbox#L69>`,
the {umsharesource}`read-only accounting API <benchmarks/checker-regressions/um-sharing-handles-20261127/um-sharing-handles.mbox#L143>`
and the {umsharesource}`growth/lifetime regression <benchmarks/checker-regressions/um-sharing-handles-20261127/um-sharing-handles.mbox#L160>`.
The unchanged upstream [handle/body types](https://git.olsak.net/mirek/Micromath/src/commit/4363cf2a8501bbaab3e2e48f303b7bc019b245f9/kernel.h#L6)
and [adoption/release implementation](https://git.olsak.net/mirek/Micromath/src/commit/4363cf2a8501bbaab3e2e48f303b7bc019b245f9/prover/core/theory.c#L312)
define the ownership contract used below.

The cache owns a zero-initialized array of `Theorem` handles; zero denotes an
empty bucket. Admission still adopts only scratch results through
`theory_cache_adopt`. The scope keeps every admitted theorem alive until
teardown. Callers borrow read-only results: scratch resets and borrower
releases cannot reclaim the cache's owner, while `theory_keep` and
`theory_retain` let a result survive scope end. These ownership operations do
not change its body. No entry is evicted or overwritten.

`shared_find` reads the kernel body only for an immediate exact comparison.
Rehash copies each old key by value before inserting its handle into the new
table. Neither operation creates a kernel theorem or retains a body pointer
across an allocating call. Thus kernel theorem-storage growth cannot leave
stale pointers in the index. Teardown releases every indexed theorem once,
then frees the array. The separate instantiation-key table is unchanged.

Hashing, linear probing, admission limits and half-full doubling are unchanged.
Expected lookup/insertion remains constant time and growth is expected linear;
teardown scans the table. Collision-heavy lookup remains linear and rehash can
be quadratic. The new lookup adds a kernel
handle dereference, so its runtime needs measurement alongside the memory win.

`proof_share_stats()` reports entries, capacity, current table bytes and peak
simultaneous table bytes. The peak includes old and new arrays during growth.
It excludes kernel theorem storage, the instance table and allocator overhead.
Growth still retains the old table while allocating the doubled table; this
patch reduces the size of both arrays rather than removing that transient.
Unbounded scopes remain unbounded.

## Verification and performance

The targeted memory fix is accepted as a checker-author candidate. All four
saved NEC cases independently verify, including the remaining `prp-7-48`
shared-table allocation failure. The four-control runtime comparison is
effectively neutral on average; it does not undo or remeasure the earlier
sparse-slot change against the original checker.

| NEC case | Inventory row | SLURM job | Producer seconds | Producer peak RSS |
| --- | ---: | ---: | ---: | ---: |
| `prp-7-48` | 121 | 474047 | 115.2 | 4.63 GiB |
| `prp-12-48` | 96 | 474050 | 108.1 | 4.55 GiB |
| `prp-13-48` | 3165 | 474051 | 108.1 | 4.54 GiB |
| `prp-6-48` | 3190 | 474052 | 111.0 | 4.57 GiB |

Each producer/kernel pair exits zero and reports `challenge proven`. The newly
recovered case exports 100,797,930 steps. Its failed baseline and completed
candidate reach different proof positions: their peaks are not a matched
memory comparison. Recovery under the address limit, rather than a claimed
whole-process peak saving, is the application-level result.

The deterministic cache probe records 1,024 owned statements across repeated
growths: a 2,048-cell table takes **16,384 bytes**, with **24,576 bytes** live
during the last old-plus-new rehash. The old 40-byte cells would require
81,920 and 122,880 bytes at those capacities: an **80% table-storage reduction**.
Both release and sanitizer regressions exercise kernel theorem-storage growth,
scratch resets, duplicate admission, exact-key misses, retained/kept results,
borrower release and fresh-scope cleanup. The existing bounded-scope tests also
run. The raw cache proof is replayed through the kernel rules.

Build **474042** qualifies all eight frontends/checker executables. Release
suite **474044** passes SAT, filters, LRA, LIA, theory and cache tests without
skipping solver-dependent checks; executable hashes still match afterwards.
ASan/UBSan **474045** passes theory, LRAT planner and cache regressions.
Python workflow tests **474043** pass all 16 cases, including the six new
complete-matrix/input/proof-work checks. Fresh generated propositional-CNF
fuzz gate **474046** passes
**1,000 cases and 2,000 independent kernel checks**, seed 20261127, against the
qualified CaDiCaL reference, with zero failures, wrong answers, crashes,
timeouts, parser/type errors, unsupported cases or reference disagreements.

## Interleaved control comparison

Array **474048** compares qualified baseline `03cac154` with candidate
`05cda863`: one allocation per saved control, alternating two variants over
three repetitions. All **24 replays independently verify**. Within each case,
input, exported statement, native certificate and SAT executable identities
agree, as do generated/exported proof-step counts. The table uses median
producer elapsed seconds:

| Application | Prior combined candidate | Handle-only index | Change |
| --- | ---: | ---: | ---: |
| UART (LRA) | 22.74 | 22.49 | −1.1% |
| FISCHER fairness (LIA) | 47.12 | 46.18 | −2.0% |
| CIRC bit-adder (LIA) | 40.30 | 41.28 | +2.4% |
| Clock synchronization (LRA) | 28.80 | 29.00 | +0.7% |

The geometric mean of the four median ratios is **0.99997**, effectively
neutral. These selected controls and three trials do not establish a general
speedup, a confidence interval or full-corpus performance. All control runs
identify one compute host; the build receipt records an x86-64 Intel Xeon
E5-2690 v4 at 2.60 GHz. The NEC replays run concurrently with part of this
comparison. Interleaving limits order bias but does not remove all machine
variation; do not compare these absolute times with the older timing matrix.

Release children retain a **5 GiB per-process virtual address limit**, with no
external deadline or file cap. Replay tasks request 5 GiB and two CPUs; this
is not a strict aggregate pipeline cap. NEC batch accounting reaches 6,385,640
KiB MaxRSS across the job, a different quantity from an individual producer
peak. The build requests 8 GiB/four CPUs. ASan uses a separate checkout, a 5 GiB
task request and no address-space ceiling because of its shadow mappings;
leak detection is disabled for existing process-wide state. No native solving
or new SAT-model validation occurs, and no PAR2 applies without a deadline.

## Reproduction and evidence

The {umsharesource}`comparison batch <scripts/slurm_compare_um_sharing.sbatch>`
uses the same saved four-case selection as the earlier efficiency review.
Supply the qualified workspace, frozen workflow, saved inputs, both pinned
checkouts/build receipts and qualified SAT executable. Run batch validation
and the workspace preflight immediately before submission. The
{umsharesource}`release/sanitizer workflows <scripts/slurm_test_um_compaction.sbatch>`
now include the cache regression; the corresponding
{umsharesource}`sanitizer batch <scripts/slurm_asan_um_compaction.sbatch>`
uses its own checkout. Saved NEC pairs use the existing raw producer/kernel
pipe rather than regenerating native certificates.

The {umsharesource}`analyzer <scripts/summarize_um_efficiency.py>` rejects
missing, duplicate or unverified receipts and differing inputs/proof counts:

```sh
python3 scripts/summarize_um_efficiency.py --metadata-tar results-metadata.tar.gz --variants baseline handles --out summary.json
```

The [ledger](../coverage/um-sharing-handles-20261127.json) and
{download}`sanitized receipts <../../benchmarks/checker-regressions/um-sharing-handles-20261127/results-metadata.tar.gz>`
retain individual times, CPU/RSS, build/input hashes, cache probe output,
sanitizer/suite/fuzz reports, measured workflow and terminal scheduler
accounting. The public patch contains the checked implementation plus the
documentation-only clarification; measurements remain attributed to the
actual qualified revision.

## Durable source and author handoff

The consolidated queue preserves all six downstream commits after upstream
`4363cf2`, including the earlier UART and storage changes. Its
{download}`manifest <../../contrib/patches/micromath/prover-memory-v1/manifest.json>`
records exact revisions, dependency order, evidence and payload checksums.
The {download}`handoff instructions <../../contrib/patches/micromath/prover-memory-v1/README.md>`
describe numbered email patches and an exact-commit bundle for Mirek; neither
requires a pull request on his server.

The {download}`standalone Git recovery archive <../../contrib/patches/micromath/prover-memory-v1/recovery.git.tar.gz>`
contains the pinned base source and all six commits. Its shallow boundary omits
older upstream ancestry. An offline extraction, integrity check and independent
clone recover the exact candidate tip. Required source therefore survives loss
of the scratch checkout or access to the upstream server. The queue payload was
committed and pushed to the owner's Primo fork in `1c13f893`; preparation and
backup do not mean the series was sent to or integrated by Mirek. This is a
packaging change, with no new solver or checker measurement.

The {download}`29 November package <../../contrib/patches/micromath/hand-offs/20261129-prover-memory.tar.gz>`
and its {download}`delivery guide <../../contrib/patches/micromath/hand-offs/20261129-prover-memory/README.md>`
provide one cumulative patch that includes the previous unmerged patch and all
six saved changes. Applying it at the pinned upstream base reconstructs the
same source tree. It replaces the earlier separate patches for that review
branch; this is a new handoff package, not new performance evidence.

## Sources and implementation status

The implementation basis is the original local checklist in the attached
`prover/core/Sharing.md`, the existing sharing ownership contract, and the
[measured allocation failure](um-memory-compaction-20261127.md). This is an
ordinary representation change to the existing open-addressed index, not an
implementation of a new paper algorithm. It preserves exact statements and
kernel rule sequences. Source-to-CNF correctness remains outside the checker
boundary. No new full-corpus or faster-default claim follows from these tests.
