# Arithmetic certificate attribution

This experiment maps observed Micromath work back to the exact conflicts and
integer cuts in Primo's saved output. It refines the
[gprof profiles](checker-gprof-20261111.md), whose function totals could not
identify individual input records. Native solving, export and CORE selection
are reused. No solver or checker optimization is implemented.

## Measured result: repeated arithmetic normalization

**All nine real proof runs verify, with byte-identical streams within each case.**
The observed costs are spread across many conflicts. The ten costliest conflicts
account for only 1.6–4.8% of producer CPU measured inside conflict scopes.
These measurements locate expensive input records and reconstruction phases;
they do not establish a speed improvement or a causal effect of numeral size.

| Input | Proved / indexed conflicts | Proved cuts | Scoped producer CPU seconds | Scoped kernel CPU seconds | Top ten conflicts: producer CPU share |
| --- | ---: | ---: | ---: | ---: | ---: |
| Rings | 1,557 / 1,567 | 21,933 | 36.306 | 10.080 | 1.64% |
| LassoRanker | 1,456 / 1,691 | 0 | 68.831 | 17.276 | 2.28% |
| Clock7 main invariant | 965 / 988 | 0 | 57.744 | 16.700 | 4.84% |

Producer and kernel columns come from their respective observation runs, not
the control, and exclude work outside conflict instruction ranges. They are
not additive wall times. The full streamed proofs retain exactly 90,417,780,
165,625,482 and 162,602,600 instructions respectively. Measured conflict scopes
cover 88,826,359, 162,989,173 and 160,508,527 instructions; the remaining
1,591,421, 2,636,309 and 2,094,073 instructions remain outside those scopes.
All nested exclusive step totals agree exactly with their covered roots.

The following values are **exclusive**, so observed child work is not counted
again under a parent. Dashes mean that entry point was not observed for that
logic, not that the mathematical operation is absent.

| Observed entry/category | Rings producer / kernel seconds | LassoRanker producer / kernel seconds | Clock7 producer / kernel seconds |
| --- | ---: | ---: | ---: |
| Concrete linear normalization (`linear-constant`) | 31.663 / 8.306 | 0.002 / 0.004 | 2.525 / 0.751 |
| Variable cancellation (`linear-cancel`) | — | 60.673 / 15.096 | 32.257 / 9.477 |
| Intermediate polynomial collection (`linear-polynomial`) | — | 0.167 / 0.044 | 14.087 / 3.867 |
| Rational sign proof (`rational-sign`) | — | 0.005 / 0.000 | 5.499 / 1.616 |
| Remaining observed scope work | 4.643 / 1.774 | 7.984 / 2.132 | 3.375 / 0.989 |

The complete per-category breakdown, call counts and source rankings are in the
{download}`ledger <../coverage/checker-attribution-20261112.json>`.

### What in each input is costly

**Rings:** concrete linear normalization takes 87.2% of scoped producer CPU
and 82.4% of scoped kernel CPU. Of its 14,639 calls, 13,082 occur under cut
reconstruction, costing about 31.588 seconds; 1,557 at the final conflict
conclusion cost only 0.075 seconds. The expensive work establishes the
weighted polynomial identities needed for cuts. The source contains many
such derivations; the largest ten cut scopes together use only 0.59% of all
observed producer cut CPU. Nested normalization time is included in a cut's
inclusive ranking but removed from its exclusive remainder.

For a concrete inspection target, conflict **137**, cut **1** (label `s1`),
is exactly this 30-byte source record:

```text
(cut s1 1 (p11 16384) (p25 1))
```

It produces 14,299 primitive instructions and uses about 25 ms of observed
producer CPU. Its derived row contains 12 variables, with maximum coefficient/
bound height 16 bits. This excerpt has neither its premises nor the surrounding
proof; the complete conflict and original certificate remain in the bundle.

**LassoRanker:** variable cancellation takes 88.2% of scoped producer CPU
and 87.4% of scoped kernel CPU: 142,891,474 instructions in 1,456 calls.
The later concrete constant evaluation contributes only 1,456 instructions
and about 0.002 seconds. The dominant work is normalizing the weighted
linear sum, rather than evaluating its final constant. The costliest observed
conflict, **1565**, has 53 nonzero weighted premises and 131 multiplication
nodes in their source expressions. Input literal heights are at most 3 bits,
while witness height is 17 bits. It uses 0.181 seconds and 353,891 instructions.
These input features describe that record; they are not an ablation proving
which feature causes its cost.

**Clock7:** variable cancellation accounts for 55.9% of scoped producer CPU,
intermediate polynomial collection for 24.4%, and sign proving for 9.5%.
The costliest observed conflict, **664**, has 28 nonzero weighted premises,
20 source division nodes and witness height 56 bits. It uses 0.294 seconds
and 779,409 instructions. Its byte range is `[740535,742799)` in the original
native certificate. The costly work here includes both intermediate collection
and final cancellation, not just the final sign test.

All conflict/cut indices above are zero-based. Source snippets and hashes make
these observations inspectable without reading an expanded primitive proof.

### Fresh control and observation effects

| Input | Control producer / kernel CPU seconds | Producer-observed command CPU seconds | Kernel-observed command CPU seconds |
| --- | ---: | ---: | ---: |
| Rings | 37.41 / 9.42 | 38.09 | 10.28 |
| LassoRanker | 63.42 / 18.50 | 72.31 | 17.63 |
| Clock7 | 61.07 / 19.39 | 59.52 | 17.11 |

These are GNU time's command-level user plus system CPU, unlike the scoped
process-clock values above. The producer command includes waited-for SAT
children. Each observation stage uses an unmodified counterpart. Control
wall times are 37.63, 63.82 and 61.46 seconds. All runs share node `node-08`
within each worker allocation; the build and smoke checks used `node-01`.
They use three CPUs per worker, including the hash forwarder. The earlier
gprof run used a different allocation/node and is not a timing baseline here.

These are single-pass observations. Compared with control, observed producer
command CPU changes by approximately +1.8%, +14.0% and -2.5%; observed kernel
command CPU changes by +9.1%, -4.7% and -11.8%. Variation and instrumentation
are not separated by these measurements. The percentages within a measured
run locate dominant work, while exact instruction totals remain independent
of timing variability. Small per-scope times are diagnostic, not statistically
precise intrinsic costs or evidence for a performance improvement.

## Input coordinates and representation

A conflict is identified by its zero-based position in the native certificate's
`conflicts` section. Integer cuts additionally have a zero-based position in
that conflict's proof and their original label, such as `c0`. The index records
half-open byte ranges and SHA-256 hashes, so a reported cost can be traced back
to unchanged input bytes. Indices include unused conflicts; only conflicts
actually proved by Micromath receive runtime measurements.

The indexer uses the existing bounded lexer. It retains declarations and one
conflict's arithmetic state, parses one premise/cut at a time, and writes
metadata without retaining the whole certificate or expanded proof stream.
For LIA it replays cuts with the existing exact integer arithmetic to measure
derived-row bit heights. Input features such as expression nodes, depth,
premise counts, multiplier/divisor bit heights and derived-row sizes are
static descriptions, not estimates of checking time.

## Measurement design and invariants

The producer observer links against the pinned checker's public C interfaces.
It maps each returned conflict pointer into the corresponding immutable
certificate array. Observer scopes record process CPU and monotonic wall clocks,
the generated raw-proof instruction position, a unique scope ID, its parent, the conflict
index and an optional cut/premise index or internal expression symbol.
The checker is single-threaded; the observer uses a bounded 256-frame stack.
Pointers into certificate arrays remain valid until the certificate is freed;
scopes copy scalar IDs rather than retain references to mutable theorem storage.

Two observation-only edits mark the existing LIA premise and cut loop bodies
and the proof-replay loop. Other scopes wrap externally called entry points
for polynomial collection, variable cancellation, concrete constant evaluation,
integer equality normalization and rational sign proving. Calls internal to
the same compilation unit are not necessarily intercepted by the linker.
Unwrapped work remains in the nearest enclosing observed scope's exclusive
remainder (a conflict, cut or wrapped suboperation); the
categories are measurement boundaries, not a complete function profiler.

For a scope spanning raw instructions `[a,b)`, its exact step cost is `b-a`.
Its exclusive cost subtracts its immediate children. The same subtraction
partitions observed CPU time. Inclusive parent and child measurements must
never be added together. Source indexing and pointer registration do not create
kernel facts. Observation hooks neither alter proof rules nor add axioms.

Each input has three streamed runs with the same qualified SAT executable:

1. **Control:** qualified producer and qualified kernel, with a streaming hash.
2. **Producer observation:** observed producer and qualified kernel; retain
   per-scope time and instruction boundaries.
3. **Kernel observation:** qualified producer and observed kernel; read the
   previous run's sorted boundaries and record clocks at those exact offsets.

All three must have zero producer/hash/kernel exits, exact `challenge proven`
and no `Inconsistency proven!`. Their complete raw proof hashes, byte counts
and generated/exported instruction counts must agree. This verifies the
instruction-offset correspondence against the actual stream and guards against
instrumentation changing proof construction. The association of array indices
with source conflicts/cuts relies on the pinned reader's array order and public
interfaces, supplemented by source-span indexing and authored fixture checks;
stream equality does not independently verify that association. It does not
prove the observer correct on arbitrary programs. The original source-to-CNF boundary remains
trusted. Native LIA v3 uses the existing body-preserving v2 compatibility copy.

The kernel observer adds one instruction counter and conditional branch per
successful replayed instruction; clocks are read only at requested boundaries.
Every recorded start/end must be measured, including zero-length scopes. The
Python join rejects missing parents, cycles, overlapping sibling/root scopes,
invalid input indices, nonmonotone clocks, missing boundaries and inconsistent
exclusive totals. Exclusive steps must sum to the covered root intervals;
all remaining proof steps are reported separately.

## What the times mean

Per-scope CPU uses `CLOCK_PROCESS_CPUTIME_ID`: it excludes external SAT children
and time blocked on the pipe. GNU time separately records command-level user
and system CPU, including waited-for children. The difference contains work
outside measured conflicts, external SAT work and observation overhead. Scope
wall time can include scheduling, pipe backpressure and tracing overhead; it
must not be substituted for CPU when ranking computational cost.

Producer and kernel scope times come from different runs of byte-identical
proofs. They are associated costs, not simultaneous latency measurements.
Kernel measurements cover instruction replay; challenge loading, proof-header
handling, final EOF/verdict checks and teardown lie outside those intervals.
Measured boundary-writing overhead can enter the next interval. Producer child
trace-writing overhead can enter its parent's exclusive remainder. The fresh
control measures overall instrumentation effects; very small scope times
should be interpreted with that overhead in mind.

Attribution assigns physical work to where it executes. First-use library
proofs built inside a conflict are charged there, even if Micromath's own
semantic phase counters charge them to library preparation. Warm caches can
make a later identical expression cheaper. These are observed costs in this
proof order, not intrinsic costs of isolated lemmas. An unused input has no
observed reconstruction cost, rather than a measured zero-cost proof.

## Sources and implementation status

This is an original interval-accounting measurement adapter, not an
implementation of a new solving or proof-minimization algorithm. Its ownership
and conservation obligations are the checklist above. The implementation uses
Micromath revision `62353d2da3035fdc544c374156bd616b44fb8640` and an isolated
observation build, preserving the qualified checkout and executable hashes.
The interface contract is its public conflict/certificate, normalization,
recording and proof-stream headers. No external implementation is copied into
Primo; the patcher adds only observation calls around existing boundaries.

The producer and kernel observers are compiled as C++20 against those headers.
The patcher, indexer, bounded stream hasher, measurement driver and result join
are separate Python workflows. Tests exercise source-span identity, cut-label
mapping, nested conservation, retained unmeasured work, malformed hierarchy and
incomplete/nonmonotone boundary rejection. Small authored LRA and LIA examples
exercise the complete observation path before the three saved real inputs.

Implementation owners are the {checkerattributionsource}`streaming input indexer
<scripts/arithmetic_certificate_index.py>`, the C++
{checkerattributionsource}`scope and kernel observer <scripts/micromath_attribution_probe.cpp>`,
and the {checkerattributionsource}`boundary patcher <scripts/prepare_micromath_attribution.py>`.
The {checkerattributionsource}`driver and conservation join <scripts/checker_attribution.py>`
loads compact input metadata and scope/boundary tables, validates the hierarchy,
and writes rankings plus an attribution row per observed scope. These tables
are retained in memory; expanded proofs and complete certificate syntax are not.
The {checkerattributionsource}`hash forwarder <scripts/stream_proof_digest.py>`
uses bounded reads/writes and publishes a digest only after complete forwarding.
The {checkerattributionsource}`build wrapper <scripts/slurm_build_checker_attribution.sbatch>`
and {checkerattributionsource}`measurement wrapper <scripts/slurm_checker_attribution.sbatch>`
run compilation and all proof checks in SLURM. The
{checkerattributionsource}`pure tests <tests/python/test_checker_attribution.py>`
cover the metadata/conservation contracts;
{checkerattributionsource}`authored inputs <tests/fixtures/checker-attribution/selection.json>`
exercise the linked observer interfaces.

## Evidence and replay packet

Build `385314`, authored smoke array `385373_0..1`, measurement array
`385425_0..2` and archival job `385429` all complete with exit `0:0`.
The smoke checks prove both a strict LRA contradiction and an integer cut
example through all three pipelines. Five pure tests pass in every proof
worker. Across the smoke and real cases, all fifteen proof pipelines verify;
there are no proof timeouts, proof errors, changed streams or failed
conservation checks. The canonical entry is in
{download}`the run log <../run-log.json>`.

The {download}`replay and hotspot bundle <../../benchmarks/checker-regressions/checker-attribution-20261112/results.tar.gz>`
is 11,272,769 bytes, SHA-256
`72a0829b68bb1e6773962fe1c07447e1a24bd40cb76d1a48e5150442a3057ef1`.
All 426 payload hashes/sizes, immutable input hashes, retained source-span
hashes and frozen workflow hashes were checked after collection. The
{download}`final scheduler receipt <../../benchmarks/checker-regressions/checker-attribution-20261112/accounting.tsv>`
includes build, smoke, measurement and archive completion.

The bundle contains full original source/CNF/certificate inputs, source
indices, all observed scope and boundary tables, proof hashes/counts,
per-command timings, diagnostics, build metadata, frozen workflows and
exact excerpts for the ten highest-cost conflicts/cuts by each CPU metric.
Those excerpts are inspection aids, not standalone complete certificates.
No expanded proof stream, executable binary, binary challenge or external
checker implementation is redistributed. Private metadata prefixes are
normalized; input and excerpt bytes are unchanged.

Reproduce with the source-pinned build and measurement wrappers above and the
{download}`saved three-case selection <../../benchmarks/checker-regressions/checker-medium-comparison-20261111/selection.json>`.
Set the saved-export root to the bundle's `inputs/` tree; wrapper environment
variables identify the qualified build, isolated observation checkout, SAT
executable and shared-storage GNU time executable. Reuse native exports from
`a5123159`; do not solve or export again. Smoke inputs and their selection are
under `workflow/tests/fixtures/checker-attribution/`. Per-stage commands and
all binary/source/input hashes are retained in the ledger or archived stage
summaries. The observer adds no certificate-format requirement.
