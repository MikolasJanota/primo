# uM storage efficiency review

The clause-header split is a strong memory improvement with essentially neutral
runtime on the selected controls. Sparse free-list links save additional virtual
address space, but add a repeatable CPU cost. The combined candidate is useful
for the targeted 5 GiB failures; it is not a general speed improvement.

## Findings and readiness

1. **Sparse slot metadata costs throughput on this sample.** The combined
   variant is 4.2–9.3% slower than baseline across four application controls,
   while clause-only differences range from −0.25% to +0.86%. Compared directly
   with clause-only, the sparse change adds 4.1–8.3%. This isolates the
   sparse-slot change as a package; it does not identify individual
   instructions or prove a cache-miss explanation. The
   {umcompactsource}`page-link patch hunk <benchmarks/checker-regressions/um-memory-compaction-20261127/um-memory-compaction.mbox#L978>`
   adds page lookup and occupancy bookkeeping to allocator operations. Before
   tuning, profile those operations or count their paths. One candidate fast
   path is splitting a free range within the same page and bin without
   detaching/reacquiring the page. This is a proposal, not implemented behavior.
   Acceptance would require the allocator model, sanitizers and the same
   interleaved replay comparison, preserving independent proof acceptance.

2. **The next known memory failure is outside these two changes.** The remaining
   NEC `prp-7-48` failure comes from the
   [shared-theorem table](https://git.olsak.net/mirek/Micromath/src/commit/4363cf2a8501bbaab3e2e48f303b7bc019b245f9/prover/core/cache.c#L146).
   Its entry stores a 32-byte theorem body plus an 8-byte handle. Growth retains
   the old table while allocating a table twice its capacity. Investigate a
   handle-only index, reading exact keys from owned immutable kernel theorems,
   or a bounded sharing scope. The former could reduce raw table-cell storage
   from 40 to 8 bytes, but requires a lifetime/immutability argument and a
   benchmark for extra lookup indirection. No saving or recovery of this case
   has been demonstrated for that proposal.

3. **Clause storage is still linear in every trace ID.** There remain 7,264,611
   individually allocated
   {umcompactsource}`headers <benchmarks/checker-regressions/um-memory-compaction-20261127/um-memory-compaction.mbox#L431>`
   on the NEC representative, about 776 MiB of
   requested header storage even after compaction. Only 330,617 payloads are
   live at the matched checkpoint, and the completed run peaks at 731,215
   payloads. Stable-address block allocation could reduce allocator overhead
   and improve scans; this has not been measured or implemented. If nearly all
   clauses require payloads, splitting retains the original 224 requested bytes
   per clause and adds an allocation and indirection. A large, mostly-needed
   clause workload is an additional useful throughput probe before general
   promotion; correctness fuzzing is not a throughput measurement.

Keep the memory-bound result and throughput tradeoff explicit for author review.
The three recovered NEC failures support the memory objective. These four
controls do not establish full-corpus performance or justify a claim of a faster
default checker. No checker C source is changed by this review.

## Matched memory result

The [original checkpoint experiment](um-memory-compaction-20261127.md#memory-at-the-same-checkpoint)
holds clause count, kernel capacity and live theorem counts fixed:

| Change | Additional virtual memory saved | Additional RSS saved |
| --- | ---: | ---: |
| Clause header/payload split | 715.9 MiB | 715.4 MiB |
| Sparse free-list links | 255.0 MiB | 24.3 MiB |
| Combined | **970.9 MiB** | **739.7 MiB** |

These are producer snapshots immediately before LRAT replay, not whole-run
peaks. The sparse change principally saves reserved address space on this
example because much of the old dense array was not resident. That is useful
under `RLIMIT_AS`. RSS savings vary by workload: the CIRC control remains around
320 MiB at its completed-run peak across all three variants.

## Interleaved runtime comparison

SLURM array **474033** runs the
{umeffsource}`four saved controls <benchmarks/checker-regressions/um-efficiency-review-20261127/selection.json>`
with three pinned variants: baseline `35d18f04`, clause-only `18eea53e`, and
combined `2c9e59b6`. Each task stays on one allocation for one case, rotating
variant order over three repetitions. All 36 runs verify the saved input and
build identities and pipe `--raw` producer output to the independent kernel.
All **36 verify**, and each case has identical generated/exported proof-step
counts across its nine runs. Input, exported-statement, native-certificate and
SAT-executable identities also agree within each case.

The table uses the median producer elapsed seconds over three repetitions:

| Application | Baseline | Clause-only | Combined | Combined vs baseline |
| --- | ---: | ---: | ---: | ---: |
| UART (LRA) | 20.59 | 20.66 | 21.50 | +4.4% |
| FISCHER fairness (LIA) | 43.27 | 43.65 | 47.29 | +9.3% |
| CIRC bit-adder (LIA) | 38.87 | 38.77 | 40.51 | +4.2% |
| Clock synchronization (LRA) | 26.80 | 26.86 | 28.11 | +4.9% |

The geometric mean of the four per-case median ratios is **1.003** for
clause-only and **1.057** for combined. Combined producer CPU-time increases
also range from about 4.2% to 9.3%, supporting a CPU-work explanation rather
than just pipeline waiting. This is a small selected sample with three trials,
not a confidence interval or a full-corpus slowdown estimate. Later candidate
`03cac154` adds the read-only capacity query and stronger regression; it is not
one of the three timed variants in this matrix.

The host identity is the same across all runs; the qualified build receipt
identifies an x86-64 Intel Xeon E5-2690 v4 at 2.60 GHz. Each task requests two
CPUs and 5 GiB; each release child retains its 5 GiB address ceiling. There is
no external deadline or file cap. No native solving, SAT-model validation or
new full sweep occurs. No PAR2 is defined for this no-deadline experiment.

## What the changes do not reduce

The storage changes preserve the inference work. The completed NEC
representative still exports **96,446,457 kernel steps**. Its diagnostics
attribute 48,751,894 steps (50.5%) to Boolean filter input conversion and 78,098
steps (0.081%) to LIA conflict checking. Those are step counts, not measured
shares of CPU time; the conversion counter is part of SAT work, not an extra
disjoint category to add to the total. Reducing allocation footprint does not
reduce those proof operations or the original Boolean clause count.

## Reproduction and evidence

The {umeffsource}`SLURM workflow <scripts/slurm_review_um_efficiency.sbatch>`
uses qualified saved-pair workers and aborts on an unverified replay. Supply
the saved artifact root, three clean checkouts/build receipts, qualified SAT
executable and frozen workflow through its required variables. Validate the
batch script and run the workspace preflight immediately before submission.

The {umeffsource}`analyzer <scripts/summarize_um_efficiency.py>` checks all 36
receipts and their input/proof-work identities before computing medians:

```sh
python3 scripts/summarize_um_efficiency.py --metadata-tar results-metadata.tar.gz --out summary.json
```

The [ledger](../coverage/um-efficiency-review-20261127.json) and
{download}`sanitized receipts <../../benchmarks/checker-regressions/um-efficiency-review-20261127/results-metadata.tar.gz>`
retain all trial times, CPU/RSS values, executable/input hashes, measured
workflow, acceptance markers and terminal scheduler accounting. The existing
correctness gates are recorded in the
[compaction and qualification evidence](um-memory-compaction-20261127.md).
Source-to-CNF correctness remains outside the checker boundary. The allocation
and shared-table proposals above are source-grounded follow-ups, not new
implemented algorithms or measured improvements.

The subsequent [handle-only sharing index experiment](um-sharing-handles-20261127.md)
implements and tests the second finding's duplicate-body removal. It recovers
the remaining targeted NEC failure and measures its own runtime comparison
against the prior combined candidate. The sparse-slot finding above remains
historical evidence for that separate change.
