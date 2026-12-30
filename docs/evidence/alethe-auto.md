# Checking Auto preprocessing on the full Real corpus

A proof can fail during search, reconstruction, elaboration or kernel checking. The first full Auto study separates these stages. Its remaining cases illustrate how the size of the source and the choice of arithmetic witnesses affect replay.

(native-auto-frozen-replay)=
## Replaying multi-premise resolution on the frozen QF_LRA cohort

In job 512937, Carcara checked all 577 native Auto proofs against their original
assertions. The v35 standalone kernel accepted 541 of the 544 previously
accepted inputs. Two LassoRanker elaborations reached the time limit and one
UART elaboration exited on a signal. These cases motivated a change in the
downstream uM elaborator. Both replays used the same archived Primo proofs.

For a chain of at least three named resolution premises, the elaborator tries unit propagation
in reverse premise order under the complements of the claimed conclusion. A
conflict permits one signed RUP derivation using the named premises. The
elaborator still infers a unique complementary pivot at each step in the written
premise order. It checks that every residual literal occurs in the conclusion
and that the conclusion demands no extra copies. Folded constants and unsupported orders follow the existing
binary derivation. A regression supplies premises sufficient for a conflict
and an intervening premise with no complementary pivot. The elaborator rejects the step. This propagation
test uses the ordered hints described in §3, figure 3 of Cruz-Filipe et al.,
*Efficient Certified RAT Verification*. The standalone
kernel and original-statement challenge builder are the qualified v35 binaries.
The {download}`v36 queue <../../contrib/patches/micromath/named-resolution-v36/README.md>`
records the two commits and offline recovery procedure.

With the original challenge builder and kernel pinned by digest, job 513986
elaborated the two LassoRanker proofs (rows 66 and 68) in 102 and 103 seconds.
Both kernel checks took under three seconds. The UART proof (row 561) took
36 seconds to elaborate and two seconds to check. All three use the same
per-input limits as the v35 run.

Job 514563 compared ordinary solving with checked export on six SAT controls
using the same binary. Both commands returned SAT on every input. Executable
traps for CaDiCaL and Carcara remained untouched and export created no proof.
The job also matched the original file hashes for all 539 previously validated
Dolmen models. Separately, Dolmen validated 3,000 newly generated SAT models
in job 512940. {download}`SAT control timings <../evidence/data/qflra-native-auto-514563-sat.json>`.

The pinned replay built all 577 original challenges and the standalone kernel
accepted 562 solutions, including all 544 required by the promotion cohort.
Among the other 33 inputs, 18 passed, nine timed out during elaboration, and
six stopped when uM could not find a complementary resolution pivot. All 545
v35 successes on these same Auto proofs were preserved. Each per-input
receipt identifies the original, proof and challenge by SHA-256, along with
the stage outcomes, times and peak memory measurements.
{download}`Frozen Auto qualification, job 513986 <../evidence/data/qflra-native-auto-513986.csv.gz>`.

## Written pivots and translated clauses

Alethe rules 6 and 7 (the Alethe specification, pp. 30–31) justify a clause by
successive resolution of its named premises. The downstream reader supports
a unique complementary pivot at each link. It expands proof-local nullary
definitions and compares leading negations by parity. The rest of the atom
retains its written operators, operands, token kinds and order. The reader
checks the final residual against the written conclusion, allowing reordering
and contraction under its existing multiplicity policy.

For example, let `A` denote `(< x y)` and `B` denote `(> y x)`. Primo
can take `(cl A B)`, resolve with `(cl (not A))` to obtain `(cl B)`, then
resolve with `(cl (not B))` to obtain the empty clause. Repeating the first
unit at the second link makes the written chain invalid. uM translates both
comparisons to one symbol, so the two versions have identical translated
premises. Job 514623 traced this collision in six archived proofs where both
operands were zero. The v36 elaborator removed both written atoms at the
first link.

The checker must answer two questions at each rule boundary. Does the written
step satisfy the rule, and is there a theorem of its translated conclusion
under the current guard? The following inventory covers the affected boundary
in the LRA Alethe reader.

| Operation | Representation and check |
|---|---|
| Resolution and theory resolution | Match the signed written atoms of the current residual and the next named premise. Remove every occurrence of the signed pivot from the residual and every occurrence of its complement from the next premise. Preserve distinct written atoms even if they translate alike, then validate the conclusion. For binary theorem construction, carry the corresponding translated literals alongside those occurrences. Grouped RUP uses only the named guarded theorems after the chain validates. |
| Weakening, reordering and contraction | The structural reader checks written operands and their multiplicities before deriving the translated implication. |
| Boolean gate rules and disjunction expansion | The Boolean reader checks the written gate and operand positions before building the translated clause. |
| Anchor discharge and lookup | The scope reader checks the named assumptions in order and the written final literal. Local theorem handles expire when the frame closes. |
| Original assumptions and arithmetic | The original challenge supplies the asserted theorem. Lookup can use translated terms and checked rational spelling transport. Arithmetic inference proves the translated clause with the supplied weights. |
| Equality and congruence | Some side conditions use compiled equality endpoints and operation trees. Their kernel derivations establish translated equalities. This resolution change does not establish exact written-step validation for those rules. |

Each resolution link borrows literal syntax owned by the parsed proof. Its
temporary occurrence arrays live only until the successor residual is ready.
The final residual and matching buffers expire before the next proof command.
A named clause retains its conclusion and guarded theorem while it remains
in scope, and the parser owns the proof syntax until replay ends. Thus
finishing one inference releases its working storage without invalidating
references from later steps.

SLURM job 514626 replayed the same 577 proofs with the
{download}`v37 elaborator <../../contrib/patches/micromath/written-resolution-v37/README.md>`.
The standalone kernel accepted 568, including all 562 v36 successes and all
six repaired proofs. The same nine elaborations timed out. On the 562 shared
successes, median elaboration time went from 1.319 to 1.293 seconds and the
95th percentile from 61.623 to 66.594 seconds. The 95th percentile of
SLURM batch MaxRSS rose from 2,375 to 2,454 MiB. This sampled measure covers
challenge construction, elaboration and kernel checking together.
{download}`Paired results <../evidence/data/qflra-written-resolution-514626.csv.gz>`.

(cert-full-qf-lra-evaluation-with-auto-preprocessing)=
## Full QF_LRA evaluation with Auto preprocessing

The 577-input qualification selected files with a prior Carcara acceptance.
To measure coverage of ordinary solving, the
{download}`full-corpus driver <../../scripts/qualification/source_prefix/full_auto.py>`
instead starts with all 1,753 paths. It concatenates the original 1,000-row
ledger and the complementary 753-row ledger, retaining their SHA-256 digests
and any expected answers. The driver checks each file before solving.
A successful zero-exit answer determines the second stage, including on
inputs without an expected answer. A contradiction with an expected answer
stops selection.

Ordinary solving uses `--quiet --preprocessing-mode=auto` with 120 seconds
per original. Checked export reruns each UNSAT input using the same binary,
with its own 90-second initial query limit and a 480-second outer limit.
A separate Carcara invocation checks each published proof against the
original file. The uM v37 elaborator receives that proof and a fresh
original challenge. Challenge construction has 60 seconds. Elaboration has
600 seconds, extended to 1,800 for `tta_startup`. Each proof task has a
48-minute SLURM allocation. The standalone kernel has 300 seconds.
A separate model run
uses the same Auto profile and requests a model on each SAT input, with
300 seconds for Primo and 120 for Dolmen. Neither validation stage enters
the ordinary run's elapsed time or PAR2.

SLURM jobs 515474 and 516077 solved 1,653 of the 1,753 originals.
Of the 100 timeouts, 43 had an UNSAT reference, 38 had a SAT reference
and 19 had no reference answer. Every returned answer agreed with its
reference. Dolmen accepted all 991 models in job 516232.

| Ordinary run (120 seconds) | SAT | UNSAT | Timeout | Mean PAR2 (s) |
|---|---:|---:|---:|---:|
| November uniform120, Primo | 983 | 659 | 111 | 21.130 |
| December Auto | 991 | 662 | 100 | 19.516 |

PAR2 charges 240 seconds per timeout. On the same input hashes, Auto
solved 16 former timeouts (10 SAT and six UNSAT) and timed out on five
former successes (two SAT and three UNSAT). The runs were collected at
different times, so the comparison does not isolate a preprocessing effect.

Job 516231 produced 619 Carcara acceptances out of 662 ordinary UNSAT
answers (93.5%). All 577 earlier proofs had identical SHA-256 digests.
Of the 85 remaining UNSAT answers, 42 yielded additional checked proofs.
The other 43 stopped before publication.

| Export diagnostic | Inputs | Families |
|---|---:|---|
| Alethe term limit | 24 | LassoRanker |
| Initial query exceeded 90 seconds | 15 | LassoRanker (8), Heizmann (5), miplib (1), tta_startup (1) |
| Propositional candidate clauses satisfiable | 3 | LassoRanker (2), latendresse (1) |
| Arithmetic witness reconstruction interrupted | 1 | miplib |

The propositional diagnostic concerns the clauses selected for proof
construction. It gives no SAT verdict on the original arithmetic problem.
The 43 export failures and the 43 reference UNSAT timeouts are disjoint.

Job 517298 rebuilt all 619 challenges from the originals. The standalone
uM kernel accepted all 42 additional proofs and reproduced the 568 prior
acceptances. The same nine `2019-ezsmt/blending` inputs reached the
600-second elaboration limit before kernel checking. No kernel invocation
rejected a solution. Overall, 610 of 662 ordinary UNSAT answers (92.1%)
have standalone kernel evidence in this run.

| Ordinary UNSAT cohort | Inputs | Carcara valid | Kernel proven | Export failed | Elaboration timed out |
|---|---:|---:|---:|---:|---:|
| Previously checked | 577 | 577 | 568 | 0 | 9 |
| Outside that cohort | 85 | 42 | 42 | 43 | 0 |
| Total | 662 | 619 | 610 | 43 | 9 |

The {download}`per-input ledger <../evidence/data/qflra-full-auto-515474.csv.gz>`
links each original to the November answer, the earlier proof cohort,
ordinary timing, model validation, export and replay. Empty fields denote
unreached stages or unavailable measurements. Ordinary and export peaks
come from Linux `wait4`. Replay memory is sampled SLURM batch MaxRSS
across the three replay stages. Sampling can miss peaks on short tasks.
For 12 tasks, SLURM reported more than the requested 12 GiB, with a
maximum of 19.9 GiB on task 517298_488. Eight of these tasks reached
kernel acceptance and four timed out during elaboration.

The {download}`family table <../evidence/data/qflra-full-auto-515474-families.csv.gz>`
breaks down the gaps by diagnostic.

## Three satisfiable local proof obligations

In job 526058 CaDiCaL refuted the prepared clauses and retained arithmetic
lemmas for each of the three December failures. Job 526062 identified the
first failed local query on each original. The IDs below are the zero-based
prepared input labels in that build. Each query consisted of the common
replay clauses plus the complement of each target literal. Job 526065
produced a satisfying Boolean assignment for each query. Checking these
assignments against the saved DIMACS files confirmed every clause.

| Original | Prepared input | Variables | Clauses | Target |
|---|---|---:|---:|---|
| LassoRanker `disj_nightmare`, iteration 1, loop 7 | `prepared.83566` | 93,834 | 169,890 | Disjunction of two conjunctions |
| LassoRanker `disj_nightmare`, iteration 2, loop 7 | `prepared.53111` | 93,568 | 167,512 | Disjunction of two conjunctions |
| latendresse `shewanella-compact2` | `prepared.3266` | 14,862 | 35,331 | Strict lower bound on the expanded objective |

In the first instance the Boolean assignment made source equation 45402
true and its normalized form 84246 false. The equation needed by the
substitution was missing both order bounds under compact replay. Keeping
the operand pairs of equality rewrites restored both LassoRanker proofs
in isolation in job 526069. In the third instance the original assertion
used the defined name `obj`. Replay treated it as a fresh Real constant.
The expanded bound had no occurrence in the common clauses, so assuming
its negation introduced no contradiction. The native reader now expands
that definition in its declaration scope. Public and independent Carcara
checks use `--apply-function-defs` alongside `--expand-let-bindings` and
`--allow-int-real-subtyping` to match expanded assumptions to the original. A failed local SAT call reports
the prepared label and whether compact replay was active.

To reproduce these regressions on SLURM, place the
{download}`three originals manifest <../../benchmarks/checker-regressions/qf-lra-remaining/prepared-justifications.csv>`
as `unsat.csv` in a fresh results directory and run the full-corpus
driver's `proof` stage as array 0–2. Require three independent Carcara
acceptances followed by three `kernel-proven` receipts. The
{download}`CLI scope test <../../tests/python/test_checked_alethe_cli.py>`
checks nested definitions and a SAT input on which no file should appear.
The {download}`term regression <../../tests/unit/alethe_lrat_tests.cpp>`
checks capture avoidance, scope restoration and reuse of the cached body.
With Carcara 1.1.0 (819f309), a `let` shadowing a free name in a
definition can still cause an assumption mismatch (job 526388). In
that case export fails without publishing the proof.

Job 526392 checked all three originals with Auto and the existing term
and time limits. Carcara independently accepted each published proof.
The uM v37 elaborator reconstructed all three solutions and the
standalone kernel accepted each against a fresh original challenge.

| Input | Proof bytes | Export (s) | Elaboration (s) | Kernel (s) |
|---|---:|---:|---:|---:|
| `disj_nightmare` iteration 1 | 279,595 | 26.198 | 13.999 | 0.120 |
| `disj_nightmare` iteration 2 | 354,065 | 28.354 | 13.894 | 0.118 |
| `shewanella-compact2` | 2,344,758 | 57.786 | 34.341 | 1.471 |

Changing just the objective coefficient in the definition of `obj`
from 1,000 to 999 made Carcara reject the original proof at the assumption
using that definition (job 526704).

Job 526395 also regenerated and checked the 619 previously published
proofs. For 618, both original and proof hashes matched the earlier
ledger, so we retained their 609 kernel acceptances and nine elaboration
timeouts. The proof of LassoRanker `sas2`, iteration 6, loop 7, changed.
Job 526462 rebuilt its original challenge and the kernel accepted the new
proof. Counting the three repairs gives 622 Carcara acceptances and 613
kernel acceptances among the 662 ordinary UNSAT results from December 15.
The other 40 export failures were outside this rerun.

The {download}`622 proof records <../evidence/data/qflra-prepared-526392.csv.gz>`
distinguish new checks from earlier replay results by job ID.
The {download}`generated controls <../evidence/data/qflra-generated-526394.csv.gz>`
record 1,500 SAT cases without publication and 1,500 UNSAT cases with
Carcara acceptance, all matching Z3.

## Selecting source assertions after the compact term limit

This is a Primo design for finding sufficient premises for local clause
proofs. It relies on the prepared LRAT slice and the existing arithmetic
and Boolean rules. It makes no claim to find a minimal set of assertions.

* When compact replay exceeds 100,000 syntax nodes, retry a nontrivial
  prepared refutation with the same cap and delay lowering original
  assertions until the LRAT dependencies are available. Keep the original
  assertion ordinals from `SourceFacts`, including duplicate occurrences.
* Start with the used bindings and the backward rewrite dependencies
  already selected by compact replay. Mark their subterms. In descending
  `TermId` order, propagate source ownership down the term DAG. Each node
  has no owner, one assertion index, or multiple owners. Children precede
  parents in the immutable `TermManager`. A constant is private when it
  has exactly one source owner.
* In ascending order, mark any formula containing a reached Boolean
  subterm other than a Boolean value. Keep sources marked this way,
  sources with a reached private constant, and sources without private
  constants. The latter can supply constraints on shared symbols.
  Mark subterms of retained roots and extend selection through the
  recorded rewrites in order. Only build relevant rewrite, pivot, unit
  and equality path candidates. The marking passes take linear time
  in manager nodes, child edges and assertion occurrences with linear
  scratch storage. Recovering the roots scans all source facts. The
  ordered term set costs a logarithmic lookup for each recorded rewrite
  and a logarithmic insertion for each retained subterm or matching
  rewrite result. These estimates exclude SAT solving and rendering.
* A retained assertion contributes its original syntax. An omitted
  source cannot justify any step. Reject a selected derivation that
  requests an omitted source. Each local clause still needs its usual
  proof, and Carcara checks the result against the complete original.
  Failure to find sufficient support or to fit the budget withholds the
  proof. Direct preprocessing closures have no prepared slice to select.

## LassoRanker term-limit qualification, December 18

In job 527193, 20 of the 24 failures reached the cap before replay
finished lowering the original assertions. Of the remaining four, one
reached the conditional processing stage and three reached the rewrite
stage. The size of the full input can obscure how little of it a proof
needs. On proof index 543 the combined pilot lowered only five of
19,597 assertions.

| Pilot selection | SLURM job | Carcara accepted | Insufficient local premises |
| --- | ---: | ---: | ---: |
| Private constant reached or no private constant | 527220 | 5 | 19 |
| Boolean overlap alone | 527279 | 20 | 4 |
| Both criteria with forward rewrites | 527254 | 24 | 0 |

The combined pilot kept 479 of 80,979 assertion occurrences. The pilots
also varied rewrite retention, so these counts do not measure each
criterion's contribution in isolation. In the
{download}`pilot records <../evidence/data/qflra-slice-pilots-527254.csv.gz>`,
a SAT label identifies the prepared clause whose local justification
lacked sufficient premises. All 24 original queries are UNSAT.

The release build of `881c4c0a` exported all 24 proofs in job 527305.
Independent Carcara checks against the complete inputs accepted all 24.
Replacing the first assumption of target 21 with `false` made Carcara
reject the altered proof at that step (job 527395). The C++ regression
also checks the budget by duplicating a source root, which makes the
previously private constant shared and forces the oversized occurrence
back into replay.

| Measure across 24 exports | Minimum | Median | Maximum |
| --- | ---: | ---: | ---: |
| Public export time (s) | 6.96 | 28.22 | 86.99 |
| Peak memory (KiB) | 215,452 | 465,234 | 3,145,328 |
| Proof size (bytes) | 50,988 | 204,040.5 | 23,163,019 |

Export time includes the built-in proof check. Independent checking and
uM replay ran separately. The 90-second limit applies to the initial
query. No ordinary solver timings were repeated.

The standalone uM v37 kernel verified all 24 original challenges. The
longest elaboration took 169.66 seconds. In job 527398, all 622 earlier
proofs passed Carcara again. Each original input and corresponding proof
matched the previous SHA-256 digests, so we retained 613 kernel successes
and nine elaboration timeouts from the earlier runs.

| Coverage among 662 ordinary UNSAT results | Before | After |
| --- | ---: | ---: |
| Accepted by Carcara | 622 | 646 |
| Verified by the uM kernel | 613 | 637 |
| Export failed | 40 | 16 |

The {download}`646 proof records <../evidence/data/qflra-sliced-527305.csv.gz>`
give the replay job for each result. The 16 outstanding cases were outside
this rerun. Fifteen reached the native query deadline and one stopped
during arithmetic witness reconstruction. The nine elaboration timeouts
are separate from those export failures.

All {download}`3,000 generated controls <../evidence/data/qflra-generated-527397.csv.gz>`
matched Z3. All 1,500 SAT inputs produced no proof and all 1,500 UNSAT
proofs passed independent Carcara checks.

## Arithmetic witness reconstruction on vpm2-10, December 18

On `miplib/vpm2-10.smt2`, ordinary Auto solving had reported UNSAT
in 16.68 seconds. Export stopped during witness reconstruction after
82.81 seconds. The release repeat in job 527639 took 82.00 seconds
and stopped at the same stage. Core selection exhausted its five-second
budget and left 54,365 conflicts, including 52,403 with 85 premises.
In a GDB sample of the construction worker, 279 of the 434 stacks
after 25 seconds included a private tableau pivot.

The [adjacent-witness check](../leads/lra-conflict-certificates.md#rechecking-an-adjacent-witness-in-native-auto-export)
addresses this cost. The pilot accepted 51,903 hints by checking exact
weighted contradictions on the new premises. Full source replay then
exceeded the 20-second CaDiCaL limit. With prepared replay first,
CaDiCaL needed 4.78 seconds in an isolated repeat on 6,133 prepared
clauses and 54,365 arithmetic clauses. Its LRAT dependencies selected
20,188 arithmetic clauses. The resulting Alethe proof passed Carcara
on the original input. See the
{download}`diagnostic variants and jobs <../evidence/data/qflra-witness-pilots-527669.zip>`
for the profiling and route experiments. The pilot counters for pivot
and matrix sizes are stale on a hit. Release code counts each new
matrix and records zero pivots on a hit.

## Why the nine blending proofs time out during elaboration

Every `2019-ezsmt/blending` proof in the timeout group has between
12,302 and 12,312 native arithmetic lemmas. Job 527649 reproduced the
original challenge hashes, then traced uM for 65 seconds on each proof.
All nine were processing arithmetic lemmas when interrupted. The default
setting had passed 8,720 of the 110,759 lemma rows in total. Turning off
factor grouping reached 8,663, with gains on four inputs and losses on
five. These partial runs measure progress only. The original 600-second
timeouts still stand.

In 891 sampled stacks for `blending/5.smt2`, 606 included
`lra_prove_conflict`, 412 included `normalize` and 298 included
`rational_calculation`. Frames overlap and some stacks were truncated.
Seven changes to Primo's search settings produced between 12,302 and
12,315 arithmetic lemmas on that input. None materially reduced the
number of obligations.

The {download}`per-input counts <../evidence/data/qflra-blending-527649.csv.gz>`
suggest a more specific experiment. Clear denominators in each row and
divide the weights by their greatest common divisor, as uM does before
factoring. Counting distinct pairs of signed atom and primitive integer
weight **within each proof** gives 76,491 pairs for 4,738,935 occurrences.
All 110,759 rows are distinct within their respective proofs. Investigate
sharing proofs of arithmetic identities used in scaling and normalization.
A cached result may depend on the exact expression, definitions and
arithmetic context. A guarded consequence cannot be transferred between
clauses on the strength of a matching coefficient. The counts measure
repetition before factoring, not cache hits or expected speedup.

## Qualification of adjacent witness reuse

The release build of `56ed5dcd` produced a 161,843,354-byte proof of
`miplib/vpm2-10.smt2` in 114.74 seconds with a peak of 871,760 KiB
(job 527759). That time includes proof generation and the built-in
Carcara check. The initial query still had a 90-second limit. A second
Carcara check also accepted the proof. Replacing the first of 85
weights in `lemma.1461` with 5/9 instead of 4/9 left a nonzero variable
coefficient. Carcara rejected the changed step (job 528049).

In job 527690 uM reached the 600-second elaboration deadline at
`lemma.31451` in the byte-identical pilot proof. That label indexes a
captured conflict. The proof contained 10,373 native arithmetic rows
before the interrupted command, out of 20,188 in total. Of those
20,188 rows, 19,623 use equal weights. The 1,676,837 weighted literal
occurrences reduce to 4,245 distinct pairs by the same count used for
blending. Grouping large factors alone cannot help the equal-weight
rows because their primitive weights are all one.

Carcara accepted all 646 earlier proofs in job 527763. Of those,
601 matched their earlier proof hashes. The other 45 differed only in
19,625 arithmetic steps. Job 528050 used exact cross multiplication
to verify that the weights in each affected row had changed by a
common factor. All other lines were identical.

The standalone kernel accepted all 45 changed proofs against fresh
challenges. For the other 601, matching source and proof hashes let us
retain 592 earlier kernel acceptances and nine elaboration timeouts.
The release replay of `vpm2-10` also exhausted 600 seconds in elaboration,
before kernel checking. Among the 662 ordinary UNSAT results from the
December 15 run, Carcara now accepts 647 and the kernel has verified 637.
The 15 remaining export timeouts were outside this rerun.

The {download}`647 proof records <../evidence/data/qflra-witness-527759.csv.gz>`
distinguish fresh and retained checks by job ID. In the
{download}`3,000 generated controls <../evidence/data/qflra-generated-527762.csv.gz>`,
all answers matched Z3. All 1,500 SAT cases left the proof path empty
and all 1,500 UNSAT proofs passed independent Carcara checks.
