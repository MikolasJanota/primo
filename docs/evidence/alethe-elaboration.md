# Sharing arithmetic work in uM

Several proof steps can depend on the same products of rational coefficients. Here the question is which computations the elaborator can reuse and how much work remains for the independent kernel. The bounds and checker revisions matter when comparing runs.

## Sharing arithmetic proofs during elaboration

The strongest candidate for the nine blending inputs is to reuse proofs
of exact rational products. In job 528453 this alone saved a median
26.4% of process CPU time at the same point in each proof. Adding a
cache for sums raised the median saving to 29.3%. On `vpm2-10` the two
caches together saved only 4.2%.

We linked measurement wrappers into copies of the v37 elaborator.
The original calculator still handles misses, including its existing
cache for small numbers in `prover/rationals/calculation.inc`. The
wrappers see calls across object files. A hit can duplicate a hit in
that small cache, so the hit rate alone cannot predict time saved.

For each input we stopped the clock for comparison at the last
checkpoint reached by all four variants within 65 seconds. We counted
completed calls to `lra_prove_conflict` at call one and every hundred
calls thereafter. These counts include arithmetic obligations beyond
the native lemma count. All four variants for each input in job
528453 ran on the same node. The nine blending checkpoints ranged from
1,000 to 1,200 calls.

| Extra proofs reused | CPU seconds summed over nine checkpoints | Median saving per input |
|---|---:|---:|
| None | 560.23 | 0% |
| Sums | 546.41 | 2.6% |
| Products | 408.32 | 26.4% |
| Both | 392.54 | 29.3% |

With both caches, 645,793 of 665,485 products and 447,889 of 460,577
sums hit. The nine processes retained a combined 32,378 entries at the
comparison points. Individual CPU savings ranged from 27.7% to 34.2%.
For `vpm2-10`, 2,800 calls took 60.93 seconds without extra caching
and 58.37 seconds with both operations cached.

The calculation table belongs to a single `RationalCalculator`. Each
of its 32,768 slots identifies an operation and two **ordered** pairs
of numerator and denominator symbols. A hit returns the retained
theorem and the result pair. A second experiment cached theorems
returned by `rational_equation` and `rational_implication` inside
`lra_prove_conflict`. That table belongs to one `DefinitionState`
and compares the kind, full rule name and both argument symbols.
The tables probe at most eight slots, bypass a full probe sequence
and never evict a live entry. The wrappers register symbol arrays
with `theory_roots` and release retained theorems and roots at
calculator teardown. They assume one proof in one thread with stable
definitions. The experiment shares the law itself. Each application
to a clause still uses that clause's assumptions and guard.

With both calculations already cached, reusing both kinds of law
saved another 9.9% to 15.7% on three same-node comparisons
(`blending/9`, `6` and `16`) and 11.0% on `vpm2-10` in job 528504.
The larger 27.6% saving on `blending/5` spans different nodes.
These percentages use a new baseline and different checkpoints.

In job 528532, each 100-second profile yielded 574 stacks with both
calculations cached. On `blending/5` and `vpm2-10` respectively,
31 and 29 stacks contained `rational_calculation`, 266 and 277
contained `collect_constant`, and 154 and 202 contained `fol_equal`.
These frames overlap. In `smt/linear-normalize.c`, `collect_constant`
normalizes the sum and repeatedly extracts the least remaining
variable to prove cancellation. Its temporary nodes are freed at the
end of the call. A future experiment could count repeated subexpressions
there before retaining any additional equality proofs.

The standalone kernel accepted all 16 solutions for the two controls,
`uart-15` and `sc-37`, across the two four-way experiments. Each control produced the same
solution SHA-256 in all eight runs (jobs 528652 and 528653). In job
528544 we changed the weights at step `primo!e2e!s7629` in `uart-15`
from (1, 1) to (2, 1). After 1,000 calls the calculation cache had
served 999 sums and 293 products. The baseline and both combined
variants rejected the changed step because the weighted variables
did not cancel. This tests certificate validation with warm caches.
The invalid step stops before proof construction.

The law table filled on all ten inputs in job 528534. In a separate 180-second
trial (528550), increasing its capacity from 65,536 to 262,144 slots
saved 5.5% and 8.2% on the two same-node pairs, `blending/6` and
`blending/9`. At 4,200 calls the larger tables added 19.9 and 17.5 MiB
of peak resident memory respectively. Across all five pairs, including
three that spanned nodes, CPU savings ranged from 3.5% to 8.2%.
Even the larger table had already filled at least 92% of its slots
at the comparison points. These measurements do not establish an
optimal size.

### Results at the 600-second limit

In job 528493 with only sums and products cached, `blending/8`
completed elaboration in 582.54 seconds. The standalone kernel accepted
its 1,556,039,995-byte solution. The other nine inputs reached the
600-second elaboration limit. On `blending/5`, `16` and `4` the log
already showed the rational spelling summary. In `smt/alethe-body.inc`
this message follows the check for a final empty clause and precedes
copying the final theorem and finishing the proof file. An interrupted
run at that point still lacks an independently checked solution.

The benefit of sharing laws declined as the blending proofs progressed.
The table compares jobs 528493 and 528534. Each pair ran on different
nodes, so the timings are indicative. The hit rates pool calls across
all nine inputs. The last column gives the median per-input CPU saving
from adding the law table to the calculation table in each interval.

| Completed calls | Equation hits | Implication hits | CPU saved |
|---|---:|---:|---:|
| First 1,500 | 77.7% | 67.3% | 10.4% |
| Next 7,500 | 51.4% | 24.1% | 2.8% |

For `vpm2-10` the law table saved 7.2% through call 9,000. The first
1,500 calls accounted for just 1,576 of 601,589 implication requests.
The phase of the proof matters when comparing short runs.

With both calculations and laws cached (528534), **all nine blending
proofs reached the final empty clause**. At 12,400 calls the law
table saved a median 3.7% across those inputs. Three solutions finished
within the limit and passed the independent kernel.

| Input | Elaboration wall seconds | Solution bytes |
|---|---:|---:|
| `blending/4` | 582.48 | 1,640,037,006 |
| `blending/5` | 583.25 | 1,673,482,825 |
| `blending/8` | 540.20 | 1,556,039,995 |

The two solutions for `blending/8` had the same SHA-256 (528668 and
528669). The other six blending runs timed out after the empty clause
check. The logs do not distinguish how much of that time went to
cleanup, proof recording or file output. Both variants timed out on
`vpm2-10` without a recorded empty clause check.

For implementation, start with a bounded table of exact products
owned by the calculator. Retain the theorem and its symbols together,
and release them when the calculator closes. Keep the law table
experimental until a replacement policy can preserve every outstanding
theorem reference and show sustained benefit on long proofs. Profile
the time between the empty clause and closing the output separately.

The {download}`114 measurements <../evidence/data/qflra-sharing-528436.csv>`
include repeats and controls. The
{download}`measurement drivers and checkpoints <../evidence/data/qflra-sharing-pilots-528436.zip>`
reproduce the comparisons. These experiments leave the qualified
v37 tools and the release count of 637 kernel acceptances unchanged.

## Exact products in downstream uM v38

Primo still exports the same Alethe files. The downstream elaborator
now reuses proofs of exact rational multiplication while checking an
Alethe body. The standalone checker and challenge builder are byte
identical to those used for v37. This change leaves the proof rules
and the kernel's acceptance criterion unchanged.

### Which theorems survive a clause

In `smt/prove-lra.c`, the arithmetic path gives its
`RationalCalculator` a table of 32,768 slots before processing the
Alethe body. Each entry holds one retained multiplication theorem.
The calculator registers six symbols per slot as definition roots,
covering the numerator and denominator of each operand and of the
result. An exact match on the four ordered input symbols returns
the theorem and both result symbols. Swapping the arguments or
changing a denominator requires a separate lookup. Even a zero
numerator does not justify ignoring its denominator in the key.

The table in `prover/rationals/calculation.inc` probes up to eight
slots. On a miss it calls the existing calculator, which can still
use its small-number lemmas. After deriving the product it checks
that a nested calculation has not occupied the chosen slot. Full
probe sequences bypass insertion. There is no eviction. This keeps
borrowed theorem handles valid until calculator teardown. The
calculator releases its retained handles before unregistering the
symbol array. Clause assumptions and temporary normalization trees
stay outside this table. The table itself is absent from saved
theories.

The calculator regression repeats exact fractions with negative,
zero and large operands. It checks the returned theorem statement
and fraction, forces overflow of an eight-slot table, and checks
the resulting solutions independently. With the larger table it also
requires fewer generated steps than the previous small cache alone.
In a separate negative control, job 528834 rejected the modified
`uart-15` proof at `primo!e2e!s7629` for noncancelling coefficients.

### Where reuse might help next

For `vpm2-10`, `MICROMATH_NORMALIZE_PROFILE` counts visits to
non-variable addition and multiplication expressions inside
`normalize` in `smt/linear-normalize.c`. Each key includes the
expression symbol and both flags that govern deferred constants
and fraction reduction. The probe roots the symbols for the
lifetime of the linear normalizer. It never substitutes a proof.
Eight probes in a 65,536-slot table bound the cost per visit.
Consequently a bypass can hide a repeated expression.

At its last checkpoint before 600 seconds, job 528796 recorded
2,469,692 hits, 64,796 insertions and 65,512 bypasses in 2.6 million
visits. This measures repeated inputs. A hit on a parent would skip
the visits to its children, so adding up the costs of all repeated
visits would count the same work more than once.

There is also a lifetime constraint. A `Normal` contains an equality
and a pointer into a temporary tree of `Node` objects.
`collect_constant` frees the nodes before returning. A reusable result
would need to own the normalized expression and retain its equality
and any branch application theorems needed by `extract`. The current
probe retains no such result. In the 574 earlier `vpm2-10` stack
samples, all 175 stacks containing `extract` lacked a `normalize` frame.
Measure cancellation independently before choosing how much of a
normalized tree to retain.

### Elaboration after the empty clause

With `MICROMATH_ARITH_PROFILE`, the elaborator records wall and process
CPU timestamps. Job 528796 allowed 900 seconds for the nine blending
inputs so that the measurements would include finalization. All nine
solutions passed the independent kernel. Elaboration alone took
608.19 to 706.47 seconds, with a median of 662.88 seconds. None met
the original 600-second limit in this run.

| Phase across nine blending inputs | Median wall seconds |
|---|---:|
| Replay the body through the empty clause | 643.083 |
| Copy the theorem and retire the body tables | 0.036 |
| Finish the challenge and signed logic | <0.001 |
| Mark proof dependencies | 4.077 |
| Assign declaration IDs | 0.054 |
| Schedule theorem slots and emit the proof stream | 10.272 |
| Free export tables, flush and close | 3.187 |
| **Total from empty clause to file close** | **17.644** |
| Separate kernel check | 15.178 |

The medians are taken independently. Elaboration also includes startup
and teardown outside the recorded phases. The write interval includes
buffered I/O, so it cannot isolate filesystem time. The total from
empty clause to file close ranged from 14.95 to 30.62 seconds.
Returning the final theorem and retiring the clause tables took less
than 0.041 seconds on every input. Cutting that work would have
little effect. Arithmetic replay remains the main opportunity.

Across the nine proofs, 9,166,882 of 9,221,512 product requests hit.
The calculators inserted 54,439 entries in total and bypassed 191
insertions. These counts include calls inside the calculator that
the earlier linker wrappers could not see.

### Comparison with v37

Job 529031 compared diagnostic copies of both elaborators sequentially
on the same node for each proof. The first version alternated by input
index. At 1,100 completed calls to `lra_prove_conflict` the nine
blending proofs used 22.1% to 32.4% less process CPU time, with a
median saving of **27.3%**. On `vpm2-10` the same comparison at
2,800 calls took 54.33 seconds for v37 and 55.22 for v38. This single
pair gives no evidence of improvement on that input. These runs
stopped at the checkpoint and did not produce solutions.

The full replays used the 647 frozen Carcara-accepted proofs from
527759 and 527763. We checked the source and proof hashes and rebuilt
every challenge against the original input. The standalone kernel
accepted all 637 previously verified proofs with elaboration under
600 seconds. With the extended allowance on blending, the total
rose to **646 of 647**. The remaining proof was `vpm2-10`.
The 15 ordinary UNSAT results without a checked Alethe export remain
outside this comparison. With the 600-second cutoff, this run still
accounts for 637 of the original 662 UNSAT results.

Job 528821 replayed the 1,500 UNSAT proofs from the earlier generated
controls. All passed the independent kernel. The other 1,500 inputs
were SAT and had no proof to elaborate. Job 528822 exercised the
calculator, LRA clauses and `uart-15` replay under AddressSanitizer
with leak detection disabled.

The {download}`per-input results <../evidence/data/qflra-products-528796.csv>`
include the matched checkpoints, kernel outcomes and solution hashes.
The {download}`SLURM scripts and replay receipts <../evidence/data/qflra-products-528796.zip>`
include an offline reconstruction script. The downstream queue
`contrib/patches/micromath/arithmetic-sharing-v38` preserves the
exact uM revision and offline recovery instructions.

## Investigating the last kernel timeout on vpm2-10

The original `miplib/vpm2-10.smt2` challenge and its 161,843,354-byte
Alethe proof are fixed throughout this experiment. Job 529701 counted
177,614 commands, including 21,842 uses of `la_generic` and 137,284
resolution steps. The 20,188 native arithmetic steps form one contiguous
block from command 29,345 through 49,532. Another 128,082 commands
follow. The suffix in a name such as `lemma.31451` identifies the
captured conflict. To measure progress, count commands in the block
instead of treating the suffix as a row number.

### Two opportunities for reuse

Downstream uM v39 tests two operations in `smt/linear-normalize.c`.
The environment variable `MICROMATH_LINEAR_SHARE` selects
`normalize`, `extract` or `both`. Both tables are off by default.

* Normalization proves equality between an input expression and a
  linear tree. The table covers addition, multiplication, subtraction
  and negation. Its key is the expression symbol and the two flags
  for deferred constants and fraction reduction.
* Extraction moves the smallest variable to the front of a subtree
  and combines its coefficients. It can leave a head, a tail or both.
  This table handles branches with a finite minimum. In addition to
  the symbol and flags, it checks the actual ordered tree, including
  node values, variables, minima, deferred flags and coefficients.
  The original symbol alone would be insufficient because a rewrite
  can change the children represented by an application theorem.

Each `LinearMemo` belongs to one real normalizer with a fixed coordinate
map and definition state. It copies trees into a fixed arena, registers
the symbols as definition roots and retains equality and application
theorems. Neither table stores a clause guard or a proof made under
a clause assumption. A hit borrows immutable data until the normalizer
closes. Ordinary scratch resets and disposal of the temporary node
list cannot invalidate these copies.

Each table has 65,536 slots and space for 524,288 nodes. An insertion
can copy at most 63 nodes in total. An unsuccessful eight-slot search,
a slot claimed during recursion or an insufficient copy budget leaves
the ordinary derivation in place. There is no eviction. The regression
in `tests/smt/test-lra-normalize.py` repeats expressions across scratch
resets and requires hits, insertions, bypasses and independent kernel
acceptance for each enabled mode.

### Measuring the two operations separately

Job 529699 ran four copies of the v39 elaborator concurrently on
`amd-1` with four CPUs in one SLURM allocation. Each stopped as it
announced command 33,500 (`lemma.15618`), after completing 4,155
native arithmetic steps. The parent sampled process CPU time and
resident memory through procfs when it read each marker. The trace
pipe and scheduling can introduce some lag.

| Tables enabled | Process CPU seconds | CPU saving | Resident GiB |
|---|---:|---:|---:|
| Neither | 205.33 | 0% | 11.00 |
| Normalization | 181.28 | 11.7% | 11.21 |
| Extraction | 202.83 | 1.2% | 11.21 |
| Both | 174.41 | 15.1% | 11.26 |

This comparison covers part of one proof. In particular, the single
1.2% difference is too small to establish that extraction alone helps.
The tables together cost about 271 MiB more resident memory at this
point. The extraction arena already held 524,287 of its 524,288 nodes.
At the last counter report before the cutoff, 509,027 of 3,700,000
extraction requests had hit, 24,072 had inserted an entry and 3,166,894
had bypassed insertion. A repeated expression generally saves fewer
operations than a count of all recursive visits would suggest.

The {download}`matched checkpoints <../evidence/data/qflra-vpm-529686.csv>`
give the measurements every 250 commands. None of these interrupted
runs produced a checked solution.

### Where the time goes

Job 529702 ran v39 with both tables on `amd-1`. The last native
arithmetic command completed between the 510.38 and 515.39 second
samples. At 600.49 seconds the elaborator was still resolving clauses,
at command 161,212 of 177,614. It reached the empty clause 608.43
seconds after entering the proof body. Another 25.72 seconds elapsed
before the export closed, including 5.86 seconds to slice the proof
and 15.86 seconds to write it. The standalone kernel then accepted
the 5,615,192,501-byte solution in 38.65 seconds.

| v39 table | Requests | Hits | Insertions | Bypasses | Nodes held |
|---|---:|---:|---:|---:|---:|
| Normalization | 862,850 | 434,344 | 41,188 | 387,318 | 524,288 |
| Extraction | 19,967,416 | 2,712,345 | 24,072 | 17,230,999 | 524,287 |

Job 529813 tested the original 600-second limit directly. Two CPUs
on `amd-1` ran v38 and v39 with both tables enabled for v39 only.
Both timed out during elaboration. Neither reached the kernel.
This concurrent run had no command tracing or arithmetic profiling.
The progress observations above apply only to the extended v39 run.

### Correctness checks

Job 529706 passed the normalization, LRA, encoding and clause tests.
Job 529703 ran normalization, clauses and the `uart-15` control under
AddressSanitizer with leak detection disabled. Job 529704 rejected the
altered coefficient at `primo!e2e!s7629` because the weighted variables
did not cancel. With both tables enabled, the standalone kernel accepted
all 1,500 generated UNSAT proofs in job 529705. These checks cover one
real timeout and the controls. The other 646 real proofs were checked
with v38.

### Why three arithmetic commands stand out

In both extended runs the resident set jumped at the same commands.
Job 529838 stopped v39 in `prover/core/export.c` at the end of each
call to `rehash`, before freeing the previous index. It recorded
the latest Alethe marker, the fact count and the old slot count.
The exporter doubles a half-full index and reinserts every fact.
Each slot stores the fact number plus one in eight bytes.

| Command | Label | Facts reinserted | Old index | New index |
|---:|---|---:|---:|---:|
| 33,392 | `lemma.14027` | 67,108,864 | 1 GiB | 2 GiB |
| 37,441 | `lemma.24952` | 134,217,728 | 2 GiB | 4 GiB |
| 45,637 | `lemma.48888` | 268,435,456 | 4 GiB | 8 GiB |

At the last rebuild both indexes together occupy 12 GiB before
the old one is freed. The marker for `lemma.48888` remained visible
for at least 15 seconds in v39 and 25 seconds in v38. The samples
include all work under that marker, so they cannot isolate the cost
of the rebuild. The exporter keeps each fact's first derivation for
the backward dependency walk from the empty clause. Finishing a
single arithmetic step is insufficient to release its source facts.

A useful next experiment would measure time inside `rehash` and test
four-byte index entries with a checked transition to wider entries
before the stored number overflows. That would halve these index
sizes while leaving the facts and their dependencies intact. Its
effect on elapsed time is unknown.

### Certification with extended limits

Both jobs rebuilt the original challenge and checked the same input
and Alethe hashes. Each allowed 2,400 seconds for elaboration and
600 seconds for the independent kernel.

| SLURM job | Elaborator | CPU host | Elaboration (s) | Peak child RSS (GiB) | Kernel (s) |
|---|---|---|---:|---:|---:|
| 529686 | Unchanged v38 | node-01 | 1,561.17 | 51.94 | 46.27 |
| 529702 | v39, both tables | amd-1 | 639.23 | 52.05 | 38.65 |

The hosts and profiling settings differ. The elapsed times cannot
establish a speedup. The independent kernel reported `challenge proven`
for both solutions. The two files have the same size and SHA-256 digest.
The previous elaborator already suffices with extra time. The v39
tables remain experimental.

Together with the v38 replays in the preceding section, this covers
**647 of 647 Carcara-accepted proofs**, or 647 of the 662 ordinary
UNSAT answers. The strict 600-second count remains 637. The 15
remaining UNSAT cases timed out during Alethe export. Across the
1,753 originals, the extended results and 991 Dolmen-accepted SAT
models account for 1,638 of the 1,653 solved instances.

The {download}`scripts, measurements and receipts <../evidence/data/qflra-vpm-529686.zip>`
include `report39.py` to reconstruct the checkpoints and progress tables.
The queue in `contrib/patches/micromath/linear-sharing-v39` preserves
the opt-in implementation and offline recovery material.
