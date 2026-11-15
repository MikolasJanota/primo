# Arithmetic certificates by benchmark origin

This is a provenance and completion breakdown of the **3,849 historically
solved UNSAT inputs** in the certificate inventory. Success means a cumulatively
kernel-verified refutation of the exported CNF. It does not mean a fresh run of
the current build, a solve rate over all SMT-LIB, or verification of the
source-SMT-to-CNF transformation. No solver or checker is executed for this
analysis.

The [machine-readable breakdown](../coverage/arithmetic-family-applications-20261115.json)
records every family, NEC size/function group, SMPT model and Bofill real/random
subgroup, with source-ledger hashes and representative provenance URLs.
The full inventory contributes 605 LRA and 3,244 LIA cases. Cumulative successes
are 605/605 LRA and 2,789/3,244 LIA, or 3,394/3,849 overall.

## Application-focused reading

NEC is the largest application-derived gap: **378/736 verified (51.4%)**.
All 311 recorded checker failures are NEC: 303 allocation diagnostics and eight
other producer errors. Here, native means the Primo solver/exporter. Latest
native-only replays leave 13 allocation failures before theory-lemma CORE
extraction (selecting theory lemmas sufficient, with the input CNF, to show
UNSAT) and 34 completed exports awaiting checking. Those 34 do not increase
the verified count. NEC is software verification, with an
[industrial SMT-LIB provenance](https://explore.smt-lib.org/benchmark/308305.html),
so it should remain a priority when synthetic arithmetic stress cases are
weighted less heavily.

Other substantial application workloads fare much better: SMPT reachability
1,550/1,554, Dartagnan software safety 84/84, and the real-instance Bofill
wastewater scheduling subset 150/150. The Bofill random scheduling variants
also verify 95/95, but deserve a separate label. Among the 97 remaining native
reconstruction gaps, 91 belong to synthetic arithmetic families, four to SMPT
`SharedMemory`, and two to CIRC. This supports prioritizing NEC size/encoding,
then the shared-memory and circuit export gaps, while retaining synthetic
cases for correctness regression.

“Application” does not establish a production deployment. SMPT is extracted
from a real verification tool, but its Petri-net collection includes academic
and parameterized models, algorithms and puzzles. Similarly, LassoRanker and
invariant-synthesis inputs are verification-tool queries over example programs,
and Meti-Tarski supplies mathematical proof obligations.

## Complete family comparison

Counts below use the full selected family as denominator. “Unverified” is a
recorded certificate gap, not a claim that the original solver could not show
UNSAT. The tables link each family to one selected representative's SMT-LIB
metadata. They are not an audit of every instance's category tag.

### QF_LIA

| Family | Application or origin | Verified / selected | Unverified |
| --- | --- | ---: | ---: |
| [20180326-Bromberger](https://explore.smt-lib.org/benchmark/320314.html) | Slack-variable transformations of random/crafted arithmetic instances | 94/94 | 0 |
| [2019-cmodelsdiff](https://explore.smt-lib.org/benchmark/319038.html) | Answer-set solving: wire routing | 7/7 | 0 |
| [2019-ezsmt](https://explore.smt-lib.org/benchmark/317313.html) | Constraint answer-set solving: scheduling in LIA; robotics/blending in LRA | 14/14 | 0 |
| [20210219-Dartagnan](https://explore.smt-lib.org/benchmark/308019.html) | Software reach-safety verification cases | 84/84 | 0 |
| [20220307-SMPT](https://explore.smt-lib.org/benchmark/313962.html) | Petri-net reachability; application models and academic examples | 1550/1554 | 4 |
| [20231117-c_inference](https://explore.smt-lib.org/benchmark/310959.html) | Random cyclic conditional-inference instances | 6/6 | 0 |
| [Averest](https://explore.smt-lib.org/benchmark/307889.html) | Verification of parallel prefix sums | 10/10 | 0 |
| [CAV_2009_benchmarks](https://explore.smt-lib.org/benchmark/317761.html) | Random linear integer feasibility systems | 78/85 | 7 |
| [CIRC](https://explore.smt-lib.org/benchmark/319234.html) | Circuit verification, including multipliers | 12/14 | 2 |
| [bofill-scheduling](https://explore.smt-lib.org/benchmark/318745.html) | Wastewater treatment scheduling; real and random variants | 245/245 | 0 |
| [calypto](https://explore.smt-lib.org/benchmark/311347.html) | Sequential equivalence checking | 13/13 | 0 |
| [check](https://explore.smt-lib.org/benchmark/320856.html) | Solver incompleteness/regression checks | 3/3 | 0 |
| [convert](https://explore.smt-lib.org/benchmark/319385.html) | Integer encodings of bit-vector queries for jpg2gif conversion | 39/39 | 0 |
| [cut_lemmas](https://explore.smt-lib.org/benchmark/307815.html) | Crafted arithmetic cutting-lemma tests | 6/67 | 61 |
| [dillig](https://explore.smt-lib.org/benchmark/319782.html) | Random unbounded integer systems; see literature correction to metadata label | 0/3 | 3 |
| [fft](https://explore.smt-lib.org/benchmark/320023.html) | Search for low-operation-count FFT implementations | 2/2 | 0 |
| [mathsat](https://explore.smt-lib.org/benchmark/308055.html) | FISCHER fairness queries (all selected filenames) | 100/100 | 0 |
| [nec-smt](https://explore.smt-lib.org/benchmark/310527.html) | NEC software-verification conditions; login, configuration, process and list functions | 378/736 | 358 |
| [pb2010](https://explore.smt-lib.org/benchmark/318310.html) | Pseudo-Boolean competition collection; per-instance application origin not resolved | 22/22 | 0 |
| [pidgeons](https://explore.smt-lib.org/benchmark/317666.html) | Pigeonhole encodings | 19/19 | 0 |
| [prime-cone](https://explore.smt-lib.org/benchmark/317647.html) | Crafted integer cones around prime-coordinate points | 4/18 | 14 |
| [rings](https://explore.smt-lib.org/benchmark/317490.html) | Generated modular-arithmetic equivalence tests | 26/26 | 0 |
| [rings_preprocessed](https://explore.smt-lib.org/benchmark/311189.html) | Preprocessed modular-arithmetic equivalence tests | 73/73 | 0 |
| [tightrhombus](https://explore.smt-lib.org/benchmark/319155.html) | Crafted integer-infeasible rhombi testing cut selection | 2/8 | 6 |
| [wisa](https://explore.smt-lib.org/benchmark/320015.html) | Wisconsin Safety Analyzer software verification | 2/2 | 0 |

The synthetic arithmetic group comprises Bromberger, CAV 2009, cut lemmas,
dillig, pigeonholes, prime cones, rings and tight rhombi: 302/393 verified.
Dillig requires care: its SMT-LIB representative is tagged industrial, but
[Jovanović and de Moura, *Cutting to the Chase*, section 6](https://dddejan.github.io/papers/jovanovic-jar2013.pdf)
explicitly describe the family as randomly generated unbounded systems. We
classify its origin from that primary description. All 94 selected Bromberger
cases are `more_slacked` transformations: 75 CAV 2009 and 19 cut-lemma inputs.
The category tag alone would obscure these distinctions.

The bit-vector interpretation of `convert` is documented in
[Timothy King's dissertation, section 5.3, pp. 135–136](https://cs.nyu.edu/media/publications/king_tim.pdf):
these integer encodings include fixed-width bit-vector selection operations.

FFT has a crafted tag but an algorithm-design objective, so it is not grouped
with pure arithmetic stress tests. PB2010 mixes competition inputs; individual
application origins were not resolved. The six `c_inference` inputs are random
conditional-inference instances. Solver checks are also kept separate.

### QF_LRA

| Family | Application or origin | Verified / selected |
| --- | --- | ---: |
| [2017-Heizmann-UltimateInvariantSynthesis](https://explore.smt-lib.org/benchmark/41850.html) | Program invariant synthesis | 18/18 |
| [2019-ezsmt](https://explore.smt-lib.org/benchmark/41172.html) | Constraint answer-set solving: scheduling in LIA; robotics/blending in LRA | 21/21 |
| [LassoRanker](https://explore.smt-lib.org/benchmark/41348.html) | Program termination: ranking-function synthesis | 92/92 |
| [TM](https://explore.smt-lib.org/benchmark/42670.html) | Temporal metric planning | 1/1 |
| [check](https://explore.smt-lib.org/benchmark/42773.html) | Solver incompleteness/regression checks | 1/1 |
| [clock_synchro](https://explore.smt-lib.org/benchmark/41784.html) | Clock-synchronization verification | 34/34 |
| [keymaera](https://explore.smt-lib.org/benchmark/42022.html) | KeYmaera verification conditions | 21/21 |
| [latendresse](https://explore.smt-lib.org/benchmark/42718.html) | Biochemical flux-balance analysis | 1/1 |
| [meti-tarski](https://explore.smt-lib.org/benchmark/42067.html) | Proof obligations from real-valued mathematical theorem proving | 150/150 |
| [miplib](https://explore.smt-lib.org/benchmark/42748.html) | Linear relaxations of mixed-integer optimization instances | 9/9 |
| [sal](https://explore.smt-lib.org/benchmark/42569.html) | SAL model-checking verification conditions | 96/96 |
| [sc](https://explore.smt-lib.org/benchmark/41204.html) | Synchronizer-circuit verification with metastability | 36/36 |
| [spider_benchmarks](https://explore.smt-lib.org/benchmark/42712.html) | Reintegration-protocol verification | 42/42 |
| [tta_startup](https://explore.smt-lib.org/benchmark/41083.html) | Time-triggered architecture startup verification | 46/46 |
| [uart](https://explore.smt-lib.org/benchmark/41888.html) | 8N1 serial-decoder verification | 37/37 |

Thus the LRA successes include substantial verification workloads, not just
crafted arithmetic. In particular, synchronizer circuits, serial decoders,
clock synchronization, startup and reintegration protocols contribute 195
verified cases; SAL contributes another 96, and ranking/invariant synthesis 110.

## NEC by program group and size

These are benchmark directory names, not independently recovered source-level
properties. The interpretation as login/password handling, configuration,
process cleanup and list processing is inferred from those names; the established
family-level origin is NEC software verification. “Checker failure” includes
both recorded allocation diagnostics and the eight other producer errors.

| Group | Selected | Verified | Recorded checker failure | Native allocation | Exported; awaiting checker |
| --- | ---: | ---: | ---: | ---: | ---: |
| `large/bftpd_login` | 49 | 41 | 8 | 0 | 0 |
| `large/checkpass` | 102 | 42 | 41 | 3 | 16 |
| `large/checkpass_pwd` | 80 | 0 | 70 | 1 | 9 |
| `large/getoption` | 7 | 7 | 0 | 0 | 0 |
| `large/getoption_directories` | 34 | 0 | 34 | 0 | 0 |
| `large/getoption_group` | 38 | 20 | 0 | 9 | 9 |
| `large/getoption_user` | 5 | 5 | 0 | 0 | 0 |
| `large/handler_sigchld` | 115 | 115 | 0 | 0 | 0 |
| `large/int_from_list` | 124 | 0 | 124 | 0 | 0 |
| `large/mygetpwnam` | 1 | 1 | 0 | 0 | 0 |
| `med/checkpass_pwd` | 44 | 33 | 11 | 0 | 0 |
| `med/config_read_line` | 20 | 20 | 0 | 0 | 0 |
| `med/int_from_list` | 100 | 77 | 23 | 0 | 0 |
| `small/checkpass_pwd` | 2 | 2 | 0 | 0 | 0 |
| `small/int_from_list` | 15 | 15 | 0 | 0 | 0 |

The contrast within NEC is useful: large `handler_sigchld` is 115/115,
while large `int_from_list` is 0/124; medium `int_from_list` is 77/100 and
small `int_from_list` 15/15. Large `getoption_directories` is 0/34.
These provide application-derived stress cases and same-family passing
controls. Their [allocation inspection](../leads/cnf-export-memory.md#recorded-checker-allocation-failures-metadata-inspection)
points to very large, mostly binary CNF inputs even after theory-lemma CORE
reduction; it does not yet establish a specific encoder defect.

## SMPT by modeled application

The [SMPT submission report](https://nicolasamat.github.io/media/Report_SMT-LIB.pdf)
identifies these as Petri-net reachability queries. The
[MCC model catalogue](https://mcc.lip6.fr/2022/models.php) distinguishes academic
models from industrial projects. The application labels below describe what
the models represent; they do not certify industrial origin.

| Model | Modeled application | Verified / selected |
| --- | --- | ---: |
| `2PhLockVParam` | Origin unresolved; locking suggested by name | 9/9 |
| [BART](https://mcc.lip6.fr/2022/pdf/BART-form.pdf) | Train speed control | 83/83 |
| [CircularTrains](https://mcc.lip6.fr/2022/pdf/CircularTrains-form.pdf) | Railway model | 71/71 |
| [DatabaseWithMutex](https://mcc.lip6.fr/2022/pdf/DatabaseWithMutex-form.pdf) | Distributed database | 2/2 |
| [Diffusion2D](https://mcc.lip6.fr/2022/pdf/Diffusion2D-form.pdf) | Spatial diffusion | 39/39 |
| [ERK](https://mcc.lip6.fr/2022/pdf/ERK-form.pdf) | Biochemical signaling | 56/56 |
| [Eratosthenes](https://mcc.lip6.fr/2022/pdf/Eratosthenes-form.pdf) | Prime sieve example | 99/99 |
| [FMS](https://mcc.lip6.fr/2022/pdf/FMS-form.pdf) | Manufacturing | 81/81 |
| [HouseConstruction](https://mcc.lip6.fr/2022/pdf/HouseConstruction-form.pdf) | Construction workflow | 58/58 |
| [HypertorusGrid](https://mcc.lip6.fr/2022/pdf/HypertorusGrid-form.pdf) | Grid architecture | 20/20 |
| [IOTPpurchase](https://mcc.lip6.fr/2022/pdf/IOTPpurchase-form.pdf) | Purchase transaction protocol | 21/21 |
| [Kanban](https://mcc.lip6.fr/2022/pdf/Kanban-form.pdf) | Manufacturing | 88/88 |
| [MAPK](https://mcc.lip6.fr/2022/pdf/MAPK-form.pdf) | Biochemical signaling | 66/66 |
| [NeighborGrid](https://mcc.lip6.fr/2022/pdf/NeighborGrid-form.pdf) | Cellular automata | 46/46 |
| [Referendum](https://mcc.lip6.fr/2022/pdf/Referendum-form.pdf) | Voting protocol | 154/154 |
| [RobotManipulation](https://mcc.lip6.fr/2022/pdf/RobotManipulation-form.pdf) | Concurrent robot control | 110/110 |
| [RwMutex](https://mcc.lip6.fr/2022/pdf/RwMutex-form.pdf) | Reader/writer synchronization | 160/160 |
| [SharedMemory](https://mcc.lip6.fr/2022/pdf/SharedMemory-form.pdf) | Shared-memory architecture | 59/63 |
| [SmallOperatingSystem](https://mcc.lip6.fr/2022/pdf/SmallOperatingSystem-form.pdf) | OS task scheduling | 247/247 |
| [Sudoku](https://mcc.lip6.fr/2022/pdf/Sudoku-form.pdf) | Puzzle encoding | 13/13 |
| [SwimmingPool](https://mcc.lip6.fr/2022/pdf/SwimmingPool-form.pdf) | Resource-allocation protocol | 68/68 |

All four SMPT gaps are in `SharedMemory-PT-000050` (queries RC-00, RC-03,
RC-07 and RC-13), before checker execution. Across all selected shared-memory
sizes, 59/63 verify. They are native reconstruction resource-limit outcomes,
not checker rejections. `2PhLockVParam` has no resolved model-origin reference
in this inspection; its locking interpretation is only suggested by its name.

## Bofill: real and generated scheduling

Both subsets are described by their submitter as wastewater treatment
scheduling. The directory/category distinction is useful for an
application-focused report:

| Subset | Representative category | Verified / selected |
| --- | --- | ---: |
| [SMT_real_LIA](https://explore.smt-lib.org/benchmark/318745.html) | industrial | 150/150 |
| [SMT_random_LIA](https://explore.smt-lib.org/benchmark/318806.html) | random | 95/95 |

## Evidence boundaries

The [full inventory](../coverage/full-arithmetic-certificates-20261108.json),
[remaining-case inventory](../coverage/arithmetic-failure-breakdown-20261114.json)
and [latest native-error replay](../coverage/native-sat-allocation-boundary-20261114.json)
are joined by logic, relative input file and input SHA-256. Cases absent from
the complete unresolved inventory inherit cumulative kernel-verification
evidence, including six split-elimination recoveries. Only the 47 original
native errors receive the later replay overlay; no other status is silently
refreshed.

Recorded checker gaps use checker `62353d2d` and stream native `a5123159`;
native error replays use `0b00c309` and discard output. Prior passing
certificates span historical revisions and budgets. These are coverage counts,
not a controlled timing comparison or evidence that every old success was
rerun on the newest binary. There are no new SLURM jobs for this metadata and
provenance analysis.
