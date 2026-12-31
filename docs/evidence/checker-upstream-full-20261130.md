# Full uM regression sweep, 30 November

Array **479346** completed the checker-eligible arithmetic cohort
against upstream uM `e43fd815e257b2405b234774fa4fa02ae89c8d3d`.
It contains **3,739 cases**: all 3,394 successes and 345 checker failures from
the [completed earlier sweep](um-coverage-20261130.md#completed-earlier-sweep).
The 110 recorded native failures are listed separately and are not rerun.
All 3,739 cases and 64 workers have terminal receipts. **3,434 cases verify**,
with **40 gains and no regressions** against the earlier full sweep.

## Results

| Logic | Tested | Verified | Failed |
| --- | ---: | ---: | ---: |
| QF_LRA | 605 | 605 | 0 |
| QF_LIA | 3,134 | 2,829 | 305 |
| Total | 3,739 | 3,434 | 305 |

All 3,394 previously verified cases still verify. The 40 recoveries are in
NEC: 19 `large/getoption_directories`, 18 `med/int_from_list` and three
`med/checkpass_pwd`. Of these, 35 use recovered saved certificate/CNF pairs
and five use regenerated native streams. Every regenerated gain has the same
complete mapped-certificate hash as its original run. External-CNF identities
were not independently hash-matched for those streams, so the comparison
retains the attribution limits described below.

| Input route | Verified | Failed |
| --- | ---: | ---: |
| Complete saved pairs | 3,344 | 8 |
| Empty-theory adapters | 0 | 63 |
| Native streams | 90 | 234 |

The full sweep compares upstream `e43fd81` with `35d18f0`, which predates
the storage changes. To measure what changed since the patched checker
`05cda86`, the [paired comparison](um-coverage-20261130.md) replayed 39
saved certificates. Both `05cda86` and `e43fd81` verified the same 31.

The {download}`case index <../../benchmarks/checker-regressions/checker-upstream-full-20261130/results.csv>`
records every selected/original index, input identity, route, status, elapsed
time and failure diagnostic. The
{download}`summary <../../benchmarks/checker-regressions/checker-upstream-full-20261130/results.json>`
lists all recoveries and cohort counts. The
{download}`terminal receipts <../../benchmarks/checker-regressions/checker-upstream-full-20261130/terminal-metadata.tar.gz>`
include all case summaries, raw kernel acceptance output, bounded log tails,
worker completion/machine receipts, original stream receipts and final scheduler
accounting. Its `analysis.py` reproduces both result files when run from the
repository root. All 3,434 successes require the raw kernel acceptance marker
and successful process exits, rather than just trusting the stored status.

## Remaining failures

All 305 failures are NEC LIA cases. **297 have explicit allocation
diagnostics**; **eight producer/proof failures required follow-up**.

| Stage | Explicit allocation diagnostic | Untriaged producer/proof failure |
| --- | ---: | ---: |
| Challenge construction | 105 | 0 |
| Producer | 192 | 8 |

The most frequent producer messages are `LRA challenge:0: out of memory`
(132) and `LRA challenge:0: Boolean selection allocation` (26). The other
34 explicit producer allocation failures name SAT storage, definition indices,
free-run links, sharing, node pages or slot ownership.

In all eight cases the producer and kernel exited with status one, and the
kernel reported `invalid solution`. The original sweep recorded these messages.

| Producer message | NEC case (`.smt2` omitted) |
| --- | --- |
| LRAT ended without an empty clause/global contradiction | `large/getoption_directories/prp-11-49` |
| Same LRAT message | `med/checkpass_pwd/prp-29-32`, `prp-24-32`, `prp-22-32` |
| `signed SAT SUB1` | `large/getoption_directories/prp-10-50`, `prp-11-50` |
| `recipe term instance` | `med/int_from_list/prp-33-40` |
| `identity` | `med/int_from_list/prp-26-40` |

The 1 December replays traced all eight to memory exhaustion under the 5 GiB
per-process address limit. Four failed while reading an LRAT line, and the
reader patch reports that failure explicitly. In the other four, the producer
failed to grow the kernel theorem array in `_set_thm` and printed the name
of the calling proof rule. None verified in those replays. Jobs 481382
and 481415 are recorded in the [per-case evidence](../coverage/um-eight-producer-failures-20261201.json).

A second downstream patch makes the producer report the failed theorem-array
growth directly. SLURM job 481585 replayed the same eight challenge and
certificate pairs under the original 5 GiB limit. The {download}`verification record <../../contrib/patches/micromath/producer-oom-v2/verification.json>`
gives the diagnostic for each input.

The subsequent replay-reclamation candidate streamed LRAT deletion IDs and
freed each deleted clause header once deferred proofs released its last pin.
All four reader-OOM cases passed the large deletion record and later failed
in definition-index growth under the same 5 GiB per-process limit. The
{download}`per-case reclamation measurements <../../contrib/patches/micromath/replay-reclamation-v3/verification.json>`
record replay outcomes separately from physical header counts at failure.

These eight were also failures in the previous full sweep; none was a
previously verified case. The 110 excluded native failures remain outside
this run, so this result does not resolve all 3,849 historical inputs.

## Selection and input reuse

| Input route | Cases | Native SMT solving |
| --- | ---: | --- |
| Complete saved certificate and CNF | 3,352 | No |
| Saved CNF with explicit empty-theory adapter | 63 | No |
| Native export streamed into uM | 324 | Yes |
| Excluded historical native failures | 110 | Not scheduled |

The saved pairs comprise the original 3,309 plus 43 whose previously incomplete
CNF conversions have now been completed. Preparation **479339** derives the
last four CNFs from intact, hash-checked native certificates; it invokes no
SMT/SAT solver. These four use the same conversion workflow as the earlier
39-case preparation. Every saved certificate/CNF pair has an
expected size and hash.

The 63 empty-theory inputs retain the
[adapter boundary](um-coverage-20261130.md#which-failures-can-be-replayed-without-rerunning-primo):
the saved external CNF is authoritative; the small envelope supplies no theory
lemmas. Its empty signature and duplicated CNF sections are accepted by the
uM adapter. Existing transport maps native version 3 to uM version 2. These are
full proof attempts, not loading probes. Their CNF hashes are pinned to the
recent completed retry, not to a hash recorded at original export time.

The 324 missing-input cases comprise 85 earlier successes and 239 checker
failures. They use the unchanged qualified native executable
`0b00c3094c6e6e956ce8d9fc8a3eedcf45ce4c9b` with CORE lemma reduction. The
certificate goes through a pipe; only its CNF prefix is temporarily spooled.
The complete certificate is not retained in RAM. The exported CNF and challenge
remain case artifacts. Native reconstruction guards remain unchanged. A fresh
native failure remains distinct from a uM regression.

The {download}`selection directory's case list <../../benchmarks/checker-regressions/checker-upstream-full-20261130/selection/selection.json>`
and {download}`excluded list <../../benchmarks/checker-regressions/checker-upstream-full-20261130/selection/excluded.json>`
partition the original 3,849 identities exactly. Each scheduled case retains
`full_sweep_index` for comparison with its earlier result. The new selected
index names the current case directory; it must not be mistaken for the
original inventory index.

The {umfullsource}`selection builder <scripts/prepare_checker_full_sweep.py>`
adds an optional retry mode. It requires a complete terminal audit of the same
inventory and both replacement lists. It rejects duplicate or changed input
identities, attempts to replace an excluded native failure, non-proof probes,
and replacements without both hashes. It copies the input metadata, reindexes
remaining stream fallbacks and assigns each selected case to one worker by
historical wall time. This is ordinary deterministic scheduling, not a solver
algorithm. The old builder invocation and output defaults remain supported.

```sh
python3 scripts/prepare_checker_full_sweep.py \
  --inventory docs/coverage/full-arithmetic-certificates-20261108.json \
  --previous-audit-tar benchmarks/checker-regressions/checker-full-20261126/final-audit-20261130.tar.gz \
  --saved-pairs benchmarks/checker-regressions/checker-upstream-full-20261130/saved-pairs.json \
  --workspace-pairs benchmarks/checker-regressions/checker-upstream-full-20261130/workspace-pairs.json \
  --shards 64 --out NEW_SELECTION_DIRECTORY
```

`NEW_SELECTION_DIRECTORY` must not exist. The three retry-input options must
be supplied together. Paths inside saved pairs are relative to the original
artifact root; empty-theory inputs use the qualified workspace's result root.
The builder fixes these as the `saved` and `workspace-results` artifact sets,
respectively. Private installation roots are supplied externally, not embedded
in the manifest.

## Execution and qualification

The {umfullsource}`full-sweep wrapper <scripts/slurm_checker_full_sweep.sbatch>`
accepts an optional `CHECKER_FULL_SELECTION`, `CHECKER_FULL_RUN_NAME` and
`CHECKER_FULL_WORKSPACE_ARTIFACTS`. Defaults preserve the earlier workflow.
Each worker checks the native executable hash, clean uM revision, qualified
checker executable hashes and pinned CaDiCaL. It runs cases serially, recording
each result and completion line before proceeding. A CPU/memory allocation
receipt is saved for each worker. The 64-worker plan covers every selected
index once.

Qualification **479345** passes **13 focused Python tests**, including nine new
selection tests, and confirms all selected input paths and recorded sizes.
The {umfullsource}`qualification wrapper <scripts/slurm_qualify_checker_full_sweep.sbatch>`
checks containment in the correct artifact root. Actual content hashes are
checked when the replay worker opens each pair; streamed exports hash the
original input snapshot before invoking Primo. The earlier unchanged upstream
[release, sanitizer and generated-CNF gates](um-upstream-20261130.md)
remain the executable qualification. No native C++ or uM implementation changes
are part of this sweep.

Every replay requests two CPUs and 5 GiB of SLURM memory, with **5 GiB of
virtual address space per child**, rather than a strict aggregate limit on the
pipe. Up to 64 workers may run concurrently. There are no added per-case stage
deadlines, file-size caps or Yices calls. The scheduler allocation has unlimited
wall time subject to site policy. Qualification has its own five-minute job
budget; it does not constrain the benchmark cases.

Saved pairs use the existing
{umcoveragesource}`strict replay worker <scripts/replay_checker_update.py#L114>`.
Native streams use the existing
{umcoveragesource}`streaming worker <scripts/stream_arithmetic_certificate.py#L100>`.
Both pipe `--raw` producer output into the independent kernel. Verification
requires producer/kernel exits zero, `challenge proven`, and no
`Inconsistency proven!` marker; native streams additionally require a successful
native `unsat` result. A scheduler exit of zero alone is not proof acceptance.

## Comparison and limits

The reference is the full `35d18f0` sweep **473646**, not the sparse recent
sample. Compare each logical input's result and separate saved-pair replays,
empty-theory adapters and regenerated exports. For original saved pairs the
certificate identities match. The 43 newly recovered saved pairs can differ
from the earlier fallback's native export. Regenerated cases also need matching
complete certificate and CNF identities, with the same SAT backend, before a
change can be attributed solely to the checker. The compact `final-audit.json`
does not retain historical stream certificate digests. Where matching
identities cannot be recovered from the original receipts, report a pipeline
outcome change with that limit.

The worker receipts record CPU models and hosts. Hardware and load can differ
from the older run, so raw wall-time differences are descriptive, not an
isolated speed comparison. No PAR2 applies without a deadline. The cohort is
historically UNSAT: SAT-model validation is inapplicable, and the implication
from the original SMT-LIB formula to the exported CNF remains outside uM's
verification boundary.

The [ledger](../coverage/checker-upstream-full-20261130.json) and
[run log](../run-log.json) record jobs, exact revisions, frozen-source provenance,
input selectors, limits and final state. The
{download}`launch receipts <../../benchmarks/checker-regressions/checker-upstream-full-20261130/launch-metadata.tar.gz>`
preserve the terminal preparation/qualification logs and frozen workflow, plus
an initial progress snapshot, retained as historical launch evidence. The
terminal archive and final summary supersede that snapshot.

## Capped allocation replays on 2 December

With the same saved NEC QF_LIA inputs and a 5 GiB address-space cap on each
process, the v3 producer exhausted its definition index on four cases. Raising
the hash table's growth threshold to 75%, probing before expanding, and
rebuilding from live node pages after resizing allowed two to verify:
`prp-22-32` (43,137,114 exported steps) and `prp-11-49` (129,065,296).
Two historically successful controls still verified on both revisions.

On the other two, the next failing request was a 50% expansion of the kernel
theorem array. Retrying once with a 12.5% reserve allowed both `prp-29-32`
and `prp-24-32` to verify. For the former the requested extra space falls
from 324 MiB to 81 MiB. Jobs 483895 and 483918 together verified four of the
eight prior failures with the index change and its predecessors. Job 483906
verified six with the smaller retry. Both versions verified `prp-10-50` and
`prp-11-50`. The remaining `med/int_from_list/prp-33-40`
and `prp-26-40` stopped during proof production at the shared-instances
and shared-theorem allocations respectively. This targeted comparison measures
recovery under a cap. It does not estimate a corpus-wide success rate.

The {download}`definition-index receipts <../../contrib/patches/micromath/definition-index-v4/verification.json>`
and {download}`theorem-array receipts <../../contrib/patches/micromath/array-retry-v5/verification.json>`
include paired input digests, exact revisions, limits and kernel outcomes.

### Where the remaining two producers used memory

Job 484071 stopped the unmodified v5 producer at its allocation diagnostic,
before teardown, on the same saved challenge and certificate as job 483906.
The table reports MiB of **virtual address space**. Rows are rounded
independently. A walk of every occupied LRAT bucket measured owned clause
storage. Kernel and term array sizes come from the live capacities. The
allocator's own report separates free heap space from other retained memory.

| At producer failure (MiB) | prp-33-40 | prp-26-40 |
| --- | ---: | ---: |
| LRAT clauses, clause index and replay arrays | 1,012 | 1,040 |
| Kernel theorem bodies | 915 | 915 |
| Slot bookkeeping and free-run pages | 802 | 802 |
| Term nodes and definition index | 779 | 780 |
| Reconstructed Boolean encoding tables and vectors | 447 | 447 |
| Loaded challenge metadata tables, indexes and strings | 44 | 44 |
| Shared theorem and instance hash tables | 108 | 76 |
| Free chunks reported by glibc | 449 | 426 |
| Other allocator usage, unattributed | 499 | 517 |
| Mappings outside the allocator | 38 | 38 |
| **Virtual address space used** | **5,092** | **5,086** |
| **Headroom to the 5,120 MiB cap** | **28** | **34** |

The growth code allocates a replacement table and rehashes before freeing
the old one. On `prp-33-40`, doubling the 44 MiB instance table requested
88 MiB at once. On `prp-26-40`, doubling the 32 MiB theorem-handle table
requested 64 MiB. The largest free chunks listed by glibc were respectively
2.50 and 1.75 MiB. The allocator's top chunk was below 0.13 MiB in both.
Approximately 495 and 573 MiB respectively lay above the highest slot extent
in the kernel and bookkeeping arrays combined. Those bytes are already included
in the table. They measure reserved capacity at this instant; reducing that
reserve would require a different growth policy.

The {download}`snapshot procedures and byte counts <../../benchmarks/checker-regressions/checker-upstream-full-20261130/followup/sharing-allocation-budget.tar.gz>`
include the allocator reports and the aggregation script. The profiler
sent the raw proof stream to `/dev/null` as it was generated. The preceding paired replays
establish the same failure with the kernel connected.

### Smaller reserves for slot bookkeeping

On the same two `int_from_list` certificates, uM verified both challenges
with the 5 GiB per-process cap after changing only the growth policy of the
four slot-bookkeeping arrays. At 1,048,576 slots and above, the v6 producer
reserves another 12.5% on each growth. The v5 producer doubled the arrays.
Both use contiguous storage, geometric growth, and the same allocator. The
sharing tables still rehash into a doubled table. These replays show that
reserving less space elsewhere can let that allocation succeed. The six other
previously verified pairs also passed, bringing the selected set from six of
eight to eight of eight in SLURM job 484097.

The {download}`paired receipts <../../contrib/patches/micromath/slot-growth-v6/verification.json>`
record challenge and certificate hashes, both process exits and the kernel verdict.
The {download}`workflow archive <../../contrib/patches/micromath/slot-growth-v6/workflow.tar.gz>`
includes the cross-version checkpoint test for the new non-power-of-two slot capacity.

### Growth-factor controls on previously verified proofs

The usual dynamic-array analysis explains why a threshold is plausible. With
a full array of capacity $C$, growing by a factor $g>1$ reserves about
$(g-1)C$ extra slots. For the four arrays, which together use 25 bytes per slot,
at 16,777,216 slots the next growth requests 400 MiB extra with doubling and
50 MiB extra with 12.5% growth. The example compares requests at the same old
capacity. The actual capacity sequences differ. If every growth copies all old
entries, the work of copying $C$ entries is spread over approximately
$(g-1)C$ subsequent insertions. Both fixed factors give constant amortized
cost per insertion, with a larger constant for the smaller factor. Real
`realloc` can extend a block in place or move its mapping. The model predicts
neither elapsed time nor the best threshold for this producer. See section 1
of [Tarjan and Zwick, *Optimal Resizable Arrays*](https://arxiv.org/pdf/2211.11009).

The timing comparison used saved, historically verified proofs outside the
eight failure replays. The first 16 were selected by logic, family and
historical duration. Five additional inputs were selected by taking the
highest historical producer RSS per logic and family among remaining saved
proofs with at least 512 MiB RSS and at most 80 producer CPU seconds. Each
case ran twice per revision on one worker in v5/v6/v6/v5 or reverse order.
Each replay used an identical challenge and certificate and the same 5 GiB
per-process cap. A separate GDB run counted slot expansions and changes of
array address, with the proof output discarded. Timings below exclude GDB.

All 84 timed replays verified. The 21 controls span 16 benchmark families
(12 QF_LIA cases and nine QF_LRA). The following comparisons use the mean
of the two runs per revision on each input. Wall time covers the producer
and kernel pipeline; CPU and peak RSS are measured on the producer side.
CPU includes work in child processes waited for by the producer.

Seven cases crossed the threshold. On these seven the median change was +0.34%
in producer CPU, +0.49% in pipeline wall time and −13.3 MiB in peak producer
RSS. The profiler counted 19 large growths on v5 and 97 on v6, with 49 and 117
individual array address changes respectively. An address change alone cannot
measure bytes physically copied. The other 14 cases exercised the same growth
policy in both builds. With two timings per build and a selected sample,
sub-percent differences are descriptive.

| Selected input | Mean wall time v5 → v6 | Mean producer peak RSS change |
| --- | ---: | ---: |
| NEC `int_from_list/prp-32-39` | 72.71 → 74.01 s | −182.3 MiB |
| Wire routing `p25` | 9.4316 → 9.4324 s | −67.4 MiB |
| Dartagnan `insertion_sort-2-O0` | 12.27 → 12.26 s | +3.1 MiB |

The Dartagnan run illustrates an effect of comparing different geometric
sequences. The v5 arrays ended at 4,194,304 slots, while v6 reached 4,309,529.
A smaller growth factor can still leave a larger final allocation on a
particular input. For the subsecond controls, absolute differences are more
informative than percentages. In the shortest control, a 13% mean wall-time
difference amounted to about four milliseconds and both revisions stayed below
the threshold.

The {download}`individual timings, growth traces and paired statistics <../../benchmarks/checker-regressions/checker-upstream-full-20261130/followup/slot-growth-controls.json.gz>`
and {download}`selection and SLURM workflows <../../benchmarks/checker-regressions/checker-upstream-full-20261130/followup/slot-growth-controls-workflow.tar.gz>`
preserve the individual cases and both execution orders.

### Testing a smooth transition towards 25% growth

The v7 experiment keeps the v6 crossover of 1,048,576 slots and applies Go’s
smooth growth rule above it. For threshold $T$ and old capacity $C \geq T$,
the added capacity is $\lfloor C/4\rfloor + 3T/4$. The first growth at $T$
doubles the arrays; at $4T$ the factor is 1.4375 and at $16T$ it is about
1.297. The limiting factor is 1.25. Go itself uses 256 elements and rounds
the final allocation to an allocator size class. [Go runtime source](https://go.dev/src/runtime/slice.go#L325)

The comparison replayed the same eight cap-sensitive proof pairs and all
seven previously verified controls that crossed the v6 threshold. The controls
ran twice per revision on one worker in alternating v6/v7/v7/v6 and reverse
order across cases. Each producer and checking kernel had a 5 GiB
address-space cap. Per-control changes use the mean of the two runs for each
revision. The {download}`v7 receipts <../../contrib/patches/micromath/smooth-growth-v7/verification.json>`
include strict kernel verdicts and the input hashes.

A second candidate, v8, used Go’s 256-element threshold in the same recurrence.
Because it changes growth on smaller proofs as well, the timed comparison
included all 21 controls. Each control ran twice on v6 and twice on v8 on the
same worker. Separate debugger runs recorded the slot capacities after each
expansion. Both candidates use uM’s initial 64-slot allocation, free-bin
allocator and C reallocations. The {download}`v8 receipts <../../contrib/patches/micromath/go-growth-v8/verification.json>`
permit the two candidates to be compared with v6 separately.

The million-slot crossover lost one of the eight verified proofs.
On NEC `prp-33-40`, the shared-theorem allocation failed during proof
production. The 256-slot crossover verified this proof and `prp-26-40`
under the same cap. Moving the crossover changes the entire sequence
of reserved capacities, even at sizes far above either threshold.

On the large NEC control `int_from_list/prp-32-39`, v8 grew 13 times from
capacities at or above one million slots, compared with 26 on v6. Including
small allocations, the counts were 48 on v8 and 41 on v6. Beginning the
transition earlier trades more small expansions for fewer large ones. The v6
growth traces came from the earlier control campaign.

| Candidate and control set | Cap-sensitive proofs verified | Timed control replays verified | Median wall change vs v6 | Median peak producer RSS change vs v6 |
| --- | ---: | ---: | ---: | ---: |
| v7, seven controls crossing the v6 threshold | 7/8 | 28/28 | −0.81% | +18.0 MiB |
| v8, same seven controls | 8/8 | 28/28 | −0.32% | +9.5 MiB |
| v8, all controls (includes the seven) | 8/8 | 84/84 | −0.08% | −0.6 MiB |

V8 preserved the v6 proof coverage on this sample. Its aggregate timing
difference was small relative to the two-run measurement design.
Both candidates passed the release and sanitizer suites, all four cross-version
checkpoint combinations with v6 and 1,000 seeded fuzz inputs each.
