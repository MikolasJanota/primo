# Reusing a SAT session for local proofs

Justifying many prepared clauses separately repeats the common input. This chapter starts with the missing exports, measures that overlap and follows the change to incremental local replay. The {ref}`final evaluation <cert-default-local-replay-for-qf-lra>` distinguishes proof coverage from end-to-end timing.

(cert-retrying-the-15-missing-qf-lra-exports)=
## Retrying the 15 missing QF_LRA exports

**Carcara accepted all 15 proofs.** Together with the [647 earlier proofs](alethe-auto.md#qualification-of-adjacent-witness-reuse),
this covers all 662 UNSAT answers from the ordinary Auto run. This is
cumulative coverage across jobs with different limits. The ordinary
run also returned 991 SAT models accepted by Dolmen and timed out on
100 other inputs.

Job 530404 paired ordinary solving with proof export on `amd-1` using
one CPU per input and alternating which run went first. It used the
release at `56ed5dcd` for ordinary solving. The export diagnostic
build added timestamps and statistics and raised the initial query
limit from 90 to 300 seconds. A separate Carcara process checked each
published proof against the original input. The ordinary and export
runs matched in SAT conflicts and arithmetic pivots on every input.

The unmodified release in job 530454 produced **14 of 15** proofs on
the same node with the original 90-second limit. Each matched the
diagnostic proof by SHA-256. Only Heizmann's `_avg60.i_5_5_4.bpl_5.smt2`
reached that limit. The earlier 15 timeouts in 516231 all ran in the
compute partition with binary `451cc281`. Both revision and execution
environment changed between those runs.

### What the 90-second limit covers

The {download}`CLI worker <../../src/cli/checked_alethe.cpp>` sets the alarm before
reading the snapshot. It clears the alarm when `export_cnf_once` calls
the consumer with the prepared problem. The timed interval includes
solving, recording conflicts, selecting the core and reconstructing
arithmetic witnesses. Alethe assembly, writing and Carcara follow.
A successful public export can therefore take longer than 90 seconds.

| Stage in job 530404 | Median seconds | Maximum seconds | Sum over 15 (s) |
|---|---:|---:|---:|
| Ordinary run for comparison | 40.64 | 62.54 | 645.95 |
| Read and prepare frontend for export | 0.04 | 1.99 | 3.84 |
| Solve and collect, including preprocessing | 41.17 | 61.44 | 649.07 |
| Core reduction | 2.82 | 5.00 | 39.71 |
| Arithmetic witnesses | 2.42 | 54.48 | 100.12 |
| **Timed query subtotal** | **50.49** | **97.41** | **792.74** |
| Alethe assembly | 7.07 | 161.15 | 410.23 |
| Write candidate | 0.10 | 0.35 | 2.04 |
| Built-in Carcara | 1.88 | 4.14 | 32.84 |
| **Entire public export** | **59.54** | **229.13** | **1,241.09** |
| Separate Carcara check | 1.62 | 4.02 | 29.87 |

The public export total includes worker startup and cleanup. The sums
are elapsed seconds across inputs. Medians need not add. In the case
with the slowest preprocessing, `yPositive-SIscaled100`, the export
run spent 13.03 seconds preprocessing versus 3.59 in ordinary solving.
The equality bridge alone took 9.29 seconds during export.

On `_avg60`, solving and collecting took 37.88 seconds. Core reduction
used its five-second budget, leaving all 18,517 conflicts. Reconstructing
their witnesses took 54.48 seconds and 923,870 pivots. In a separate
GDB sample (530483), 256 of 291 stacks inside
`reconstruct_lra_certificate` included `LraTableau::pivot`. The timed
query ended at 97.41 seconds. Assembly took just 5.17 seconds. This
case calls for measuring how to reduce the number or cost of witnesses.

### Why some successful exports still take minutes

The {download}`prepared replay code <../../src/smt/alethe_replay.cpp>` justifies a clause
locally when it cannot reuse a suitable source derivation. It adds
complementary assumptions to a common clause set. For each such
query the CLI writes a CNF, starts CaDiCaL and reads an LRAT proof.
Job 530495 timed those calls on five inputs. All five outputs matched
the corresponding proofs from 530404 by SHA-256.

| Input index and short name | Local calls | Seconds in local CaDiCaL calls | Assembly seconds |
|---|---:|---:|---:|
| 1374 Kroening | 35 | 1.29 | 3.49 |
| 1540 yPositive-SIscaled100 | 623 | 142.32 | 159.81 |
| 1546 yPositive-SIscaled50 | 454 | 81.22 | 93.94 |
| 1622 pp08a-4000 | 714 | 8.63 | 13.06 |
| 1696 simple_startup | 388 | 61.44 | 89.15 |

The local call interval includes process creation, CaDiCaL work and
waiting for exit. CNF writing and LRAT reading are outside it.
On index 1540, calls reused a common prefix of 199,287 clauses.
The next experiment should separate parsing and startup from search
and test whether local obligations can share work while preserving
an independently checkable derivation under each set of assumptions.
That optimization would address total export time after the alarm
has already been cleared.

### Reproducing the deadline on the compute nodes

Job 530508 ran the same diagnostic binary on compute nodes and stopped
each run after 91 seconds. At the 90-second mark **none of the 15 had
reached Alethe assembly**. The latest phase marker identifies what
the worker was doing.

| Phase at 90 seconds | Cases | Full ledger indices |
|---|---:|---|
| Solving and collecting, including preprocessing | 9 | 1046, 1237, 1362, 1374, 1389, 1438, 1540, 1546, 1696 |
| Selecting the core | 3 | 1030, 1045, 1437 |
| Reconstructing arithmetic witnesses | 3 | 1000, 1004, 1622 |

The three core cases reached UNSAT at 87.99, 87.20 and 88.74 seconds
respectively. On `pp08a-4000`, the worker reached UNSAT at 62.56
seconds and began witness reconstruction at 64.10 seconds. Thus a
deadline raised only for SAT search would leave several gaps.
These phase assignments describe the repeat. Job 516231 did not
record the separate stages. The fixed wall deadline makes coverage
sensitive to the machine and its load.

### Independent kernel results

Jobs 530444, 530471 and 530516 rebuilt the 15 challenges from the
original inputs and elaborated the proofs with uM v38. The standalone
kernel accepted every solution. Elaboration took 16.12 to 653.24
seconds, with a median of 165.32 seconds. Only `_avg60` exceeded
600 seconds. Its 2,988,716,093-byte solution took 14.07 seconds to
check. The median independent kernel time was 5.24 seconds.

Across the recorded runs, **662 of 662 ordinary UNSAT results** have
both a Carcara check and kernel acceptance with extended allowances.
Of these, 661 have a checked export under the original 90-second query
limit. For 651 the export also has a kernel-accepted solution with
elaboration under 600 seconds. These totals combine matching hashes
from several runs. They do not predict the result of a single run
on another machine. Including the 991 accepted SAT models, this covers
all 1,653 solved originals out of 1,753.

The {download}`per-input timings and hashes <../evidence/data/qflra-retry-530404.csv>`
link each new proof to its kernel job. The
{download}`SLURM scripts, samples and receipts <../evidence/data/qflra-retry-530404.zip>`
include `report15.py` to reconstruct the table.

## How much of the exported lemmas can share a prefix?

Jobs 530994 and 531027 measured the 15 proofs from 530404. We built
separate prefix trees for each proof. Each edge represents one token.
We count the difference between the number of token occurrences and
the number of edges. For example, paths `a b` and `a c` take three
edges for four occurrences, saving one. The frequency test orders the
tokens within each path by decreasing frequency in that proof, with
ties broken by first assigned token ID. It leaves the proof unchanged.

| Tokens in each path | Paths | Occurrences | Edges in written order | Shared | Shared after frequency ordering |
|---|---:|---:|---:|---:|---:|
| Signed assumptions for one local clause | 2,356 | 4,787 | 4,669 | 2.47% | 14.98% |
| Signed literals of a native arithmetic step | 109,165 | 2,071,961 | 1,700,139 | 17.95% | 47.26% |
| Same arithmetic literals paired with exact weights | 109,165 | 2,071,961 | 1,973,084 | 4.77% | 23.29% |

The local paths are the complementary assumptions inside each
`prepared.*.sub` anchor. We checked their lengths and order against
the sequence of local query sizes on all five inputs traced in 530495.
No two adjacent local queries shared a first assumption. With a tree,
only `simple_startup` shared any assumption prefixes in written order.
Frequency ordering also helped `pp08a-4000`, which shared 561 of
1,428 occurrences. No local paths were identical even after sorting.

For `yPositive-SIscaled100`, all 654 assumptions in 623 queries were
distinct. The same held for the 515 assumptions in 454 queries on
`yPositive-SIscaled50`. However, each call in the first case shared
a base of 199,287 clauses. Loading that base once could avoid sending
123,956,514 repeated clause occurrences to external processes. The
exporter already caches the serialized base. The opportunity is to
reuse it inside the SAT backend while keeping assumptions and their
proofs scoped to each query.

The arithmetic paths use the nonzero terms of native `lemma.*`
steps justified by `la_generic`, including the sum before weakening.
They exclude preprocessing steps and conflicts omitted from the final
proof. A weighted token pairs a signed literal with the printed
coefficient. On `_avg60`, frequency ordering shared 34.29% of weighted
occurrences. This measures potential reuse of partial sums after
weights are known. It does not measure reuse during witness search.
None of these structural savings establishes a runtime improvement.

The {download}`per-input counts <../evidence/data/qflra-prefix-531027.csv>`
include adjacent prefix lengths, node counts and duplicates. The
{download}`extraction scripts, token sequences and checks <../evidence/data/qflra-prefix-531027.zip>`
retain proof-local IDs for reproducing the measurements.

## Incremental refutations of local prepared clauses

This design applies the positive-hint fragment of Cruz-Filipe et al.,
*Efficient Certified RAT Verification*, section 3 and figure 3, described
above. The incremental interface contract comes from CaDiCaL 3.0.0,
Solver::connect_proof_tracer, Solver::conclude and Tracer's original,
derived, assumption-clause and conclusion events. The following is
Primo's design for translating those events.

* A single prepared replay fixes its signed variable namespace, source
  labels and common clauses before the local loop. Give one SAT session
  exactly those clauses, once. Submit the negation of the next target
  as temporary unit assumptions. Never feed an assumed unit as a
  permanent clause. Start fresh for a different replay, including
  compact or sliced reconstruction.
* Keep the solver's event IDs separate from the input positions. Adding
  an input can itself cause derived events. Map original IDs in insertion
  order and own each derived clause and its ordered positive hints.
  Check references at insertion. A deletion retires a reference for
  future events but leaves earlier dependencies readable.
* For a failed assumption core, the solver reports a clause implied by
  the base. Match every literal to a complementary unit in this query.
  Prepend those unit IDs to the reported hints to refute the local
  problem. A permanent conflict needs no local units. Do not retain a
  local empty clause as a reason in the next query.
* Walk backwards from the conclusion using an explicit stack and emit
  the reachable derivations in ID order with fresh numbers above all
  input and assumption IDs. Use the existing LRAT reader, scoping and
  independent Carcara check. Reject unsupported hints and missing or
  ambiguous conclusions. This implements neither general RAT checking
  nor a new trusted checker.
* Expect one linear base load, storage proportional to proof events and
  their payloads, and a per-query slice cost of
  $O(1 + AC + (V+E)\log(V+2))$ plus trace serialization. Each of the $C$
  failed-core literals scans up to $A$ assumptions. The ordered set
  tracks $V$ reachable derived reasons while visiting $E$ hint
  references. This estimate assumes expected constant-time ID lookups.
  Check SAT after UNSAT, repeated
  assumptions, root implications, interleaved original and learned IDs,
  and separate proof scopes. Compare the 15 measured proof exports and
  check changed proofs against their original challenges.

### Reusing the common clauses in the 15 retried exports

Nine inputs reached the local proof loop. On these inputs, one session
per replay handled 2,356 queries. Their bases contained 708,103 clauses
in total. Multiplying each base size by its query count gives 297,585,352
clause occurrences if the base is loaded afresh on every call.

SLURM job 531103 ran one pair per input on amd-1 with Release
`02f24fa7`, alternating the order by input ordinal. Both modes include
the built-in Carcara check. The separate check is outside the timings.

| Export time in seconds | Fresh processes | Incremental |
| --- | ---: | ---: |
| yPositive-SIscaled100 | 206.41 | 70.90 |
| yPositive-SIscaled50 | 147.51 | 52.37 |
| simple_startup, 15 nodes | 147.79 | 67.16 |
| pp08a-4000 | 60.05 | 46.00 |
| Median across all nine | 67.44 | 61.25 |
| Sum across all nine | 860.82 | 524.63 |

All nine incremental exports finished sooner in this run. The three
largest savings account for about 93% of the total reduction. Peak
child RSS across the nine was about 1.90 GiB in both modes. The
incremental configuration also disables inprocessing, so the timings
measure the combined change. One pair per input gives little evidence
about small differences.

Carcara accepted all nine changed proofs against their original inputs.
Their source and proof hashes match the pilot pairs checked by the
standalone v38 kernel in job 531086. The five successful controls in
531206 had unchanged proof hashes and took 221.12 and 221.14 seconds
in aggregate. The remaining control, `_avg60`, hit the 90-second native
alarm before local replay in both modes in 531212. Its earlier certificate
used an extended budget. The pilot used opt-in incremental replay.

The {download}`per-input comparison <../evidence/data/qflra-incremental-531103.csv>`
includes CPU time, memory, proof sizes and hashes. The
{download}`scripts and receipts <../evidence/data/qflra-incremental-531103.zip>`
also cover 3,072 incremental SAT queries checked against Z3 with forward
propagation checks on all 1,976 refutations, and 3,000 generated QF_LRA
exports checked against Z3 with Carcara validation on all 1,500 proofs.

(cert-full-qf-lra-comparison-of-incremental-local-replay)=
## Full QF_LRA comparison of incremental local replay

**Both modes returned the same outcome on all 1,753 inputs.** Using
one CaDiCaL session per prepared replay cut total export time by 39.2%
on the 281 proofs that used it. The other 364 proofs were byte-identical.
The change shortened proof construction after solving. It left the
number of answers within the native query budget unchanged.

Job 531290 ran the Release binary from `02f24fa7` twice on each original,
alternating which mode ran first. Each pair shared a node. Both modes
used the same 90-second native query alarm, 540-second outer limit
and built-in Carcara check. The separate Carcara check took place
outside the timings. Elapsed times below are sums across inputs.
The incremental mode also uses plain CaDiCaL with inprocessing disabled,
so this comparison measures the combined effect of those choices.

| Primary run | Fresh processes | Incremental |
| --- | ---: | ---: |
| SAT | 984 | 984 |
| UNSAT with independent Carcara acceptance | 645 | 645 |
| Native query timeouts | 124 | 124 |
| Other failures or answer disagreements | 0 | 0 |
| Proof exports completed within 90 s end to end | 627 | 642 |
| All inputs, seconds | 22,982.39 | 20,614.59 |
| Solved inputs, seconds | 11,811.06 | 9,442.95 |
| UNSAT inputs, seconds | 7,720.76 | 5,354.18 |
| SAT inputs, seconds | 4,090.30 | 4,088.77 |
| Total proof bytes | 3,371,506,754 | 3,089,128,639 |
| Highest child RSS, GiB | 3.00 | 3.00 |

The native alarm ends before proof assembly. Thus a successful proof
export can take longer than 90 seconds. Counting completed exports
at that point is a separate measurement from counting native timeouts.

### Where reuse helped

The 281 sessions handled 19,330 local queries. Loading the base once
per session required 12,252,218 clause occurrences. Multiplying each
base size by its query count gives 1,012,270,762 occurrences for fresh
processes. Only the local refutations use these sessions.

| Local queries per proof | Proofs | Fresh, s | Incremental, s |
| --- | ---: | ---: | ---: |
| 1 to 10 | 81 | 530.34 | 490.73 |
| 11 to 100 | 155 | 2,513.35 | 2,010.84 |
| Over 100 | 45 | 2,993.22 | 1,171.76 |
| All affected proofs | 281 | 6,036.90 | 3,673.33 |

The 45 proofs in the last range account for 77% of the reduction on
affected inputs. All ten families with local queries had lower
aggregate times. The largest saving was in `uart`, from 1,815.51 to
642.17 seconds. Of the 281 pairs, 270 finished sooner and 162 saved
more than a second. Only one slowed by more than a second.

The two slowdowns above half a second were LassoRanker inputs 1376
and 1375. Four more pairs each on node-03 gave median times of
21.98 versus 22.05 seconds and 10.16 versus 10.08 seconds respectively
(jobs 532099 and 532100). Input 1375 originally ran on node-09.
The repeats do not establish that small differences are reproducible.

### Timeouts and independent checks

The 124 timeouts include all 100 timeouts from the earlier ordinary
Auto run plus seven historical SAT and 17 historical UNSAT inputs.
These 24 additional timeouts occurred on node-06 and node-07. Job
531588 retried just these 24 on amd-1 with the same binary and limits.
Both modes recovered seven SAT answers and 16 Carcara-verified proofs.
Only `_avg60` again reached the native alarm. The repeat changes the
host and load, so it cannot isolate the cause. The primary table keeps
the original outcomes.

The export command prints only the answer for SAT. Separate ordinary
Auto replays requested a model and enabled Primo's model check.
Dolmen 0.10 accepted all 984 primary and seven retry models in each
mode (jobs 531549 and 532149). That is 1,982 checks on 991 distinct
inputs. These are models from fresh solves. The checks do not recover
the exact internal assignments from the export processes.

Every incremental proof has an independent kernel verdict against its
original input. The primary run supplied 281 changed proofs for fresh
v38 checks. The other 364 matched previously accepted source and proof
hashes. The retry added two fresh checks and 14 matching receipts.
The longest fresh elaboration was `vpm2-10` in job 531587. It took
879.16 seconds to produce a 5,612,288,361-byte solution and another
26.50 seconds for the standalone kernel to accept it.

Across the two placements, this binary therefore has certificates for
661 of the 662 earlier ordinary UNSAT answers and checked models for
all 991 earlier SAT answers. The earlier extended-budget certificate
for `_avg60` remains separate. These results support using incremental
replay for QF_LRA builds with the matching tracer. The measured revision
keeps it opt-in. The comparison does not cover other logics.

The {download}`paired rows <../evidence/data/qflra-whole-531290.csv.gz>`
cover the primary run. The
{download}`family totals <../evidence/data/qflra-whole-531290-families.csv>`
include a separate aggregate row for the 24 retries. Their individual
results are in `repeat.csv` in the
{download}`reproduction archive <../evidence/data/qflra-whole-531290.zip>`
alongside the manifests, commands, model summaries, kernel receipts
and a script to regenerate the tables.

(cert-default-local-replay-for-qf-lra)=
## Default local replay for QF_LRA

Starting at `2cc6dbf9`, checked QF_LRA export automatically uses a
shared CaDiCaL session for local prepared-clause proofs when the tracer
is available. The [export options](../reference/options.md) describe
the override and compatibility behavior. The ordinary solver and
global proof reconstruction are unchanged.

With the override unset, job 532181 ran all 1,753 inputs once. Dolmen
accepted the models from all 991 separate SAT replays in job 532183.
Carcara accepted all 661 published proofs. The native 90-second query
alarm stopped 101 inputs, including `_avg60`. Of the 661 successful
exports, 660 also finished within 90 seconds end to end. Placement
differed from the earlier paired trial, so use that trial for speed
comparisons.

All 292 proofs that used a shared session matched their previously
certified opt-in proofs byte for byte. They used 21,759 local queries.
Of the other 369 proofs, 368 matched earlier kernel receipts. The
remaining proof, `MenloPark` at index 1486, passed a fresh v38 kernel
check in job 532563. On the same node the earlier opt-in binary and
the new binary in automatic and forced modes all reproduced the new
proof without opening a local session (job 532564).

A separate OpFuzz campaign produced 350 mutations of 14 real seeds.
The default exporter returned 246 SAT answers and 97 independently
checked proofs. Seven UNSAT mutations, representing six distinct inputs,
failed to produce a proof because the candidate clauses were
propositionally satisfiable. Six failures occurred while justifying
prepared clauses in gasburner variants. The other involved a bignum
variant. The previous binary and the explicit opt-out reproduced all
seven failures. Ordinary solving agreed with Z3 on those inputs.
They remain gaps in proof coverage. No failed export published a proof.

The {download}`per-input results <../evidence/data/qflra-default-532181.csv.gz>`
link each proof to its kernel job. The
{download}`qualification archive <../evidence/data/qflra-default-532181.zip>`
includes the model checks, mutation inputs, replay receipts, family
totals and reproduction scripts.
