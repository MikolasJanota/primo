# Moving Real proof production into Primo

A second batch tested how much work the exporter could avoid by selecting a core. The next step was to reuse the native parse and move construction into C++. The last section accounts for the complementary 753 inputs. These are stages in the development of the [current command](../reference/options.md#checked-proof-export).

## Second batch of 500 original inputs

The {download}`second batch manifest <../../benchmarks/checker-regressions/qf-lra-batch-2/manifest.csv>`
lists 500 inputs prepared for certificate and model checking. From the 1,753
QF_LRA files in the [full inventory](../evidence/uniform120.md), we excluded
the 500 frozen originals and took the next 500 by ascending SMT-LIB file
size, breaking ties by relative path. SLURM job 501320 verified each selected
file against its inventory SHA-256. Sizes range from 836 to 70,406 bytes.
The cutoff splits a tie at 70,406 bytes. That batch deferred the [remaining 753 files](#remaining-753-original-inputs).

The batch has 437 expected SAT and 63 expected UNSAT answers. For 458 files
the inventory supplies the expected verdict. For the other 42, the recorded
Z3 and cvc5 runs agreed on each file (21 SAT and 21 UNSAT). The manifest
records the source of each expectation.

The public CLI matched the expected verdict and output contract on **493 of
500** originals in SLURM 501321. It returned SAT on 434 inputs and published
59 UNSAT proofs, all independently accepted by Carcara. The fragment export
hit its internal 90-second limit on five MIPLIB inputs (three SAT, two UNSAT).
Two further UNSAT inputs exposed exporter errors. The source-order bridge
lookup raised `KeyError: 820` on `blending/10.smt2`, and the exporter
reached Python's recursion limit on the eight-clock main invariant.

Tracing the four UNSAT publication failures in SLURM job 501748 located
each failure before Carcara. Carcara independently accepted all 59 published proofs.

- `2019-ezsmt/blending/10.smt2` declares a Boolean symbol `|286|` and
  also multiplies a Real by the numeral `286`. The source-clause builder
  removes declaration quotes for symbol lookup, then looks up the bare
  numeral before trying to parse it as a number. It consequently interns
  the factor as Boolean node 820. When `order_bridges` looks up that factor
  in its table of Real polynomials, the lookup raises `KeyError`.
- `clocksynchro_8clocks.main_invar.induct.smt2` reaches Python's recursion
  limit while `SourceClauses.term` converts the original assertion into
  proof terms. The traceback includes 49 recursive transitions into `let`
  bodies and 473 pairs of term-conversion and generator frames for children.
- On `miplib/pp08a-1000.smt2` and `pp08a-2000.smt2`, the public driver
  allows 90 seconds for the native fragment export with preprocessing off.
  Ordinary solving with preprocessing off returned UNSAT in 37 and 45
  seconds, respectively. Fragment export with default preprocessing
  returned UNSAT in 23 and 26 seconds. These controls measured native solving
  and fragment generation separately. Complete publication also binds the
  proof to the original assertions and checks it with Carcara. Job 501752
  kept preprocessing off and raised the outer fragment budget to 240 seconds.
  The two runs returned `unknown` after 99 and 105 seconds. Both reported
  interrupted arithmetic witness reconstruction and produced no fragment.
  Native reconstruction has its own 60-second budget for the collected
  theory conflicts.

The native collector saves conflict clauses during solving. After UNSAT it
builds a fresh arithmetic tableau for each retained conflict to find exact
multipliers, then writes that lemma to a temporary spool. Job 501757 ran
the same two inputs with native phase counters enabled.

| MIPLIB input | Preprocessing | Solve and collect | Witnesses completed / selected | Reconstruction, including spooling | Final write |
|---|---|---:|---:|---:|---:|
| pp08a-1000 | Off | 37.16 s | 717 / 2,782 | 60.01 s | Never reached |
| pp08a-2000 | Off | 41.82 s | 730 / 2,968 | 60.00 s | Never reached |
| pp08a-1000 | Default | 6.22 s | 996 / 996 | 16.40 s | 0.038 s |
| pp08a-2000 | Default | 6.40 s | 997 / 997 | 16.81 s | 0.035 s |

The two runs with preprocessing off recorded 97,854 and 100,017 certificate
tableau pivots on completed witnesses alone. The counters combine coefficient
search and per-lemma serialization within reconstruction. The final fragment
write is timed separately.

### Core reduction before arithmetic reconstruction

With the input CNF fixed, the Python reference requested a propositional
UNSAT core of the collected theory conflicts. Only the survivors entered exact
arithmetic reconstruction. The driver used one native prefix for both proof routes. The closing LRAT trace determines which native
bridges and prepared input justifications enter the published proof.

The {download}`six-clause regression <../../benchmarks/smoke/source-prefix/pruned-conflicts.smt2>`
can be checked by hand. If $c \le a$ were false, clause 5 would force
$a \le b$, and clause 2 would force $c \le a$. Thus $c \le a$ holds.
Clause 6 then forces $a \le d$, so clauses 3 and 4 force $b \le c$ and
$b > a$. The sole arithmetic lemma needed is transitivity,
$b \le c \land c \le a \Rightarrow b \le a$. Job 502976 collected two
conflicts, discarded one, attempted one witness, and wrote that transitivity
lemma with coefficients $(1,1,1)$.

| Input | Collected | Removed before reconstruction | Witnesses reconstructed | Native lemmas cited in the proof |
|---|---:|---:|---:|---:|
| MIPLIB pp08a-1000 | 2,782 | 2,626 | 156 | 55 |
| MIPLIB pp08a-2000 | 2,968 | 2,748 | 220 | 105 |

Core selection took 0.067 and 0.080 seconds in job 501762. Reconstruction
then finished in 2.35 and 5.02 seconds. The single-prefix publications took
40.03 and 48.75 seconds including the driver's Carcara check. Each conflict
removed by the core avoided witness reconstruction entirely. Of the reconstructed
witnesses, 101 and 115 were absent from the final proofs.

Across the frozen 395 UNSAT originals, core selection removed 66,807 of
84,715 conflicts. All 17,908 retained witnesses were reconstructed once. Carcara
accepted all 395 proofs. Fresh kernel checks passed for 191. The other 204
matched previously kernel-checked proofs byte for byte. Across the 61 successful publications
in the second batch, core selection removed 94,400 of 236,789 conflicts.
The other two UNSAT originals still encountered the source-term and nesting
failures described above.

On the 59 second-batch inputs that produced proofs in both arms of the paired
comparison (job 501764), core selection reduced total size from 1,421,728,087
to 1,400,506,383 bytes. There were 35 smaller proofs, 12 larger proofs and
12 of equal size. Summed publication time on this cohort fell from 3,171 to
2,947 seconds with the two-pass driver held fixed. The
{download}`per-input core ledger <../evidence/data/qflra-um-alethe-core-publications.csv>`
also gives single-prefix timings from a separate run, independently checked
proof hashes, and the number of native groups that appear in each proof.
The `final_*` columns record the run after removing redundant leading LRAT
unit hints. This changed two proofs in the second batch, saving 28 bytes on
EZSMT input 402 and 32 on UART input 478. All frozen proof hashes stayed
the same. Carcara and standalone uM both accepted the corrected UART proof.
The {download}`frozen shape supplement <../evidence/data/qflra-um-alethe-new-shapes-core.csv.gz>`
identifies 33,828 additional written signatures by representative file, step,
emitter branch and checked fixture.

Across both batches, the final public CLI returned 539 SAT answers and
published 456 proofs, all independently checked by Carcara. Each public
proof matched its measured driver output byte for byte. Of the five other
inputs, three exceeded the 90-second native limit on SAT problems and two
encountered the known UNSAT export failures. Dolmen separately checked 541
of the 542 expected SAT models, with one solver timeout at 480 seconds.
The 3,000 seeded affine cases all agreed with Z3 and all 1,500 generated
UNSAT proofs passed Carcara. On 160 real-seed mutations, 142 returned SAT
and five produced proofs accepted by both Carcara and the standalone kernel.
The other 13 had the same unsupported export outcomes as the prior driver.
See the {download}`1,000-input CLI and model ledger <../evidence/data/qflra-um-alethe-core-public-cli.csv>`.

On the second batch, uM proved **40 of 63** expected UNSAT originals,
including both recovered MIPLIB proofs. Of the other 23, 21 were blocked
by the existing challenge-reader limitations and two had no published proof.
Both TTA startup proofs passed standalone checking with core reduction.
For the six-node case, uM elaboration finished in 1,696 seconds under the
1,800-second limit, and the kernel check took another 92 seconds. Its earlier
proof exhausted the same elaboration budget.

### Independent model and kernel checks for the original batch run

Dolmen independently accepted **436 of 437** expected SAT models with Primo
preprocessing off. Job 501322 validated 434 within the initial 60-second
solver budget. Two of three retries produced valid models with the solver
budget raised to 480 seconds in job 501466. The remaining input,
`miplib/pp08a-7350.smt2`, timed out in Primo before producing a model.

For the 59 checked UNSAT publications, uM constructed **38 challenges** from
the original SMT-LIB files in job 501465. The challenge builder rejected
20 EZSMT originals at line 19, where each defines the two-argument Real
function `max` with `define-fun` (diagnostic job 501689). The remaining
seven-clock invariant exceeded the reader's nesting limit of 512.

The standalone kernel proved **37 of 63** expected UNSAT originals. Of the
38 constructed challenges, 36 passed on the first run. In job 501681, the
five-node TTA startup proof passed after 1,061 seconds of elaboration and
43 seconds of kernel checking. The six-node TTA proof still timed out at
the 1,800-second elaboration limit. SLURM reported 110,988,212 KiB peak RSS
on that shard, exceeding its 32 GiB request. Carcara accepted both TTA proofs.

{download}`Per-input publication, model and kernel results <../../benchmarks/checker-regressions/qf-lra-batch-2/results.csv>` ·
{download}`Commands, tool hashes and per-family totals <../run-log.json>`

## Reusing the native SMT-LIB parse in checked proof export

In the Python reference, the driver received declarations and assertions from
Primo's native parser. SLURM array 506410 repeated the first two batches of 500 original
inputs with the same per-call time limits as the core-pruning run. It returned 539
SAT answers and published 457 independently Carcara-checked proofs. All 456
previously published proofs matched their earlier SHA-256 digests.
[Per-input comparison](../evidence/data/qflra-native-source-corpus.csv.gz)

The additional proof is for `2019-ezsmt/blending/10.smt2`. Its Boolean
variable `|286|` and its arithmetic coefficient `286` now retain distinct
spellings and sorts in proof construction. The uM challenge reader used for that run
rejected this file's function definition at line 19. Its Alethe
proof also contains a width-46 `la_generic` step outside the archived shape
matrix. On the four remaining inputs, three MIPLIB runs reached the native
90-second limit and the eight-clock invariant reached Python's recursion limit
while constructing proof terms from the parsed assertions.

### Native construction port

To reproduce the Python reference, build Primo revision
`a76bc2be5f850929680d7d8773e692d88c48f367` and run its
`primo --export-alethe PROOF ORIGINAL`. Its driver uses a private handoff
provided by that revision's binary. Inspect the pinned implementation with
`git show a76bc2be:scripts/qualification/source_prefix/export_checked_alethe.py`.

The first C++ candidate, `771890a2`, lost five previously checked proofs
because it reversed two XOR clause labels. The corrected candidate,
`8770aeb8`, reproduced all 457 checked UNSAT inputs and all 539 SAT results.
It also closed the eight-clock invariant in 50.406 seconds with a 3,583,275-byte
checked proof. All 435 changed proofs with a prior successful standalone uM
replay passed again. Dolmen validated every returned SAT model separately.
{download}`Paired exports and kernel outcomes <../evidence/data/qflra-native-alethe-8770aeb8-paired.csv.gz>` ·
{download}`Model checks <../evidence/data/qflra-native-alethe-8770aeb8-models.csv.gz>`.

After type checking a command, the export path can move its original assertion
into a query-owned `AletheSource`. Each assertion retains its `smtlib::SExpr`
tree, including token categories and nested simultaneous let bindings. Declaration
records own the canonical name and result sort. The reconstruction callback
consumes these records directly during the same query.

{download}`AletheSource records <../../src/smt/alethe_source.hpp>` ·
{download}`Collection after type checking <../../src/smt/cnf_export.cpp>`

The native text LRAT reader targets positive ordered reverse unit
propagation (RUP) hints in section 3,
figure 3 of [Cruz-Filipe et al., *Efficient Certified RAT Verification*](https://arxiv.org/pdf/1612.02353).
Under RUP, assuming every literal of a proposed clause false makes the ordered
premises propagate to a contradiction. The native reader checks trace structure
and selects inferences for translation. Carcara checks their logical validity
in the complete proof.
{download}`Native LRAT reader and Alethe slice writer <../../src/smt/alethe_lrat.cpp>`

The native reader implements the following subset.

- Index input clauses in DIMACS order. Keep derived records and ordered parents
  by ID. Validate numeric fields, terminators, variable bounds, active references
  and monotone additions, including records outside the eventual slice.
- Retire deleted IDs for later references while retaining their earlier payloads
  for dependency traversal. Require deletion lines to repeat the most recent ID
  (initially the input clause count), as in the supported CaDiCaL output.
  Reject RAT hints. Deletions emit no inference.
- Walk backwards from the first derived empty clause with an explicit stack.
  Skip leading unit hints already assumed by the complements of the target.
  For example, when deriving $p \lor q$, a leading unit `(not p)` adds no assignment.
- Emit selected steps in trace order, reversing the retained hints for Alethe
  resolution. Use reordering for a permutation and contraction in first-occurrence
  order for a duplicate-removing step. Carcara must validate the final candidate.
- Budget storage for the parsed clauses and hints, including deleted records.
  The dependency walk visits each selected step once. Report selected inputs
  separately so callers can justify just those inputs.

Prepared clauses may have separate local refutations over the same numbered
common replay clauses, including generated axioms and units. The writer can
move a nonempty resolution, contraction or reordering step outside its assumption
scope when each parent is a common input or an earlier step already proved
outside that scope. Induction in trace order justifies the move. The empty local
conclusion stays inside its anchor. `AletheSharedSteps` belongs to one replay
and maps the exact ordered sequence of signed literals to a proof label.
Two local proofs can cite that label because their common source variables
have the same meanings. Assumptions introduced inside an anchor stay local.
The writer checks parent eligibility in a single pass and looks up the clause
in an ordered map. The regression writes two local slices. They share a
contraction and a reordering and each emits its own closing resolution.
{download}`Scope-sharing regression <../../tests/unit/alethe_lrat_tests.cpp>`

The checked CLI creates a private copy of the
file or stdin. The construction worker parses that copy once. Its query-scoped
`AletheProblem` owns the original syntax, numbered clauses, variable bindings,
conditional definitions and retained arithmetic witnesses. The latter three
can contain term IDs. The caller consumes them before destroying their
`TermManager`. {download}`Query-owned proof records <../../src/smt/alethe_problem.hpp>`. Core reduction operates on the numeric clause spools before
the arithmetic solver reconstructs any witness.

`AletheTerms` assigns IDs to proof expressions by operator, ordered child IDs
and sort. Its symbol table distinguishes a quoted numeric name from a numeral.
It evaluates simultaneous let right-hand sides in the enclosing scope and
restores shadowed bindings after visiting the body. The source and solver term
walks, conditional substitution, dependency selection and definition emission
use explicit work stacks or topological ID order. The term limit is 100,000
distinct proof expressions per route.

For a nullary `define-fun`, `AletheDeclaration` owns the original body.
`AletheTerms` borrows it from the immutable query and expands it on first
use. A local `let` binding takes precedence over a definition. Expanding
a definition pushes a fresh scope so that free names in the body retain
their declaration meanings. A stack frame restores the caller's scope and
caches the expanded ID for that replay. The frontend checks definitions
before capture. This mechanism covers ground Real and Boolean definitions
in the supported syntax. It does not expand parameterized applications.

In compact replay, a selected equality rewrite can start from an equation
whose coefficients are spelled differently in the original assertion.
`Replay::solved_atom_bridges` adds the unordered operand pair of the
starting equality to `compared`. This costs one set insertion attempt per
retained rewrite starting from an equality. It preserves both order bounds
even when the term budget
restricts equality splitting. The existing `orders` pass derives those
bounds from the source equation by exact scaling. The disequality rule
then recovers the equation needed for congruence. The rewrite still needs
its equality premises. The term cap and independent checker remain in force.

The first route builds Boolean clauses from source assertions and arithmetic
clauses from the retained witnesses. If this clause set is propositionally SAT,
the source route is unsupported, or Carcara rejects its candidate, the second
route uses the prepared CNF. It slices the final LRAT first, runs a local SAT
refutation for each cited prepared CNF clause under the complements of its literals,
then discharges those assumptions. Local queries reuse their common DIMACS body.
Both routes render only cited arithmetic witnesses and emit the transitive
closure of the proof's macro definitions. The shared arithmetic writer applies
the stored weights to the proof-local atom spellings.

The Linux worker starts a 90-second timer before reading the snapshot. That
timer includes parsing, solving, core reduction and arithmetic reconstruction,
which also has its existing 60-second deadline. The worker cancels the timer
on entry to the proof-construction callback. Each later CaDiCaL call has a
20-second limit and each Carcara call a 30-second limit.
The parent owns the temporary directories and links the private candidate to
the requested destination after the worker succeeds. Concurrent exports to the
same pathname compete on that single hard-link operation. The two external
programs use their existing command-line interfaces and executable overrides.
{download}`Native publication <../../src/cli/checked_alethe.cpp>` ·
{download}`Proof term lowering <../../src/smt/alethe_terms.cpp>` ·
{download}`Construction and slicing <../../src/smt/alethe_replay.cpp>`

## Remaining 753 original inputs

The {download}`remaining-input manifest <../../benchmarks/checker-regressions/qf-lra-remaining/manifest.csv>`
is the complement of the first 1,000 paths in the 1,753-file QF_LRA inventory.
No input hash occurs in both sets. Every remaining original, including the
93,354,922-byte EZSMT Labyrinth file, enters the same public export test.

The {download}`case runner <../../scripts/qualification/source_prefix/check_corpus_case.py>`
takes a stage, manifest, corpus root, output directory and zero-based manifest
index. Run `ref` and `public` first, then `model` and `kernel`. Use the same
output root for all four stages. The public stage records the exit status and
wall time of `primo --export-alethe PROOF ORIGINAL` before independently
checking each published proof against the original with Carcara. The model
stage runs on every expected SAT input and every SAT answer from the public
CLI. It uses Dolmen on a separate Primo run with preprocessing off. The kernel
stage takes each public UNSAT proof that passed Carcara, builds a fresh uM
challenge from the original, elaborates the published proof and submits the
resulting solution to the standalone checker.

The inventory supplied 671 expectations. For the 82 unlabelled inputs, fresh
60-second Z3 and cvc5 runs agreed on 38. For another 25 the fresh and
hash-matched archived runs provided agreement from at least two distinct
reference solvers among Z3, cvc5, Yices and OpenSMT. This join includes
successful `original_status` and `original_answer` records from the
[reference archive](../evidence/uniform120.md), including answers beyond its
normalized 120-second cutoff. A supplemental model run selected the 24
additional archive-supported SAT inputs and reused any completed model check.
The remaining 19 have no
two-solver expectation. A checked proof or model on one of these inputs counts
as independent certification, while its expectation column remains empty.

The historical public CLI with the Python exporter returned **419 SAT answers** and published **111 UNSAT
proofs**, all independently accepted by Carcara. Of the 487 expected SAT
inputs, 418 returned SAT. The additional SAT answer had no two-reference
expectation and passed independent model checking. All 111 published proofs
belong to the 247 expected UNSAT inputs. The other 223 inputs ended as follows.

| Public export outcome | Expected SAT | Expected UNSAT | No expectation | Total |
|---|---:|---:|---:|---:|
| 90-second native-prefix timeout | 69 | 97 | 18 | 184 |
| Source-proof builder term limit | 0 | 22 | 0 | 22 |
| Recursion in the historical Python exporter | 0 | 12 | 0 | 12 |
| 480-second whole-export timeout | 0 | 4 | 0 | 4 |
| Native witness reconstruction interrupted | 0 | 1 | 0 | 1 |

SLURM job 507903 reran all 12 historical recursion failures with the public
native exporter at `80f907b0`. Carcara accepted eight new proofs: the nine-clock
induction input and UART base cases 26 through 32. UART 33, 34, 36 and 37
reached the 480-second whole-export limit. The archived Python diagnostics
above describe the earlier run. uM built all eight challenges and its kernel
accepted the nine-clock proof. UART 26's uM elaborator received SIGKILL.
The other six UART elaborations reached their 600-second limit.
{download}`Native recheck receipts <../../benchmarks/checker-regressions/qf-lra-remaining/native-export-recursion-recheck.csv>`.

The native-prefix timeout includes solving, conflict collection and native
proof export. Its diagnostic does not identify which of those phases exhausted
the limit. The separate reconstruction diagnostic occurred on
`latendresse/shewanella-compact2.smt2`. All 22 term-limit cases were in
LassoRanker. Across all 1,753 originals, that version of the checked-export driver
returned 958 SAT answers and published 567 Carcara-validated proofs.

Size alone did not predict success. In the largest quarter by input bytes
(189 files from 2,840,187 to 93,354,922 bytes), the public driver returned
100 SAT answers and published three checked UNSAT proofs. The largest input
hit the 90-second native-prefix timeout. The largest input to return SAT
was a 66,154,749-byte EZSMT Labyrinth original. The largest input to yield
a checked proof was a 3,525,842-byte LassoRanker original.

Dolmen independently accepted **463 models**. This includes every one of the
419 public SAT answers and 44 additional inputs whose public export exceeded
the native-prefix limit. Of the 487 expected SAT inputs, 460 produced
validated models and 27 timed out before producing a model. A separate
diagnostic on the 18 unlabelled prefix timeouts checked for either answer at
the longer budget. It produced two further valid models (44.9 MB and 79.0 MB
Labyrinth originals) and 16 solver timeouts. The largest original timed out
after 480 seconds even on that run. Together with the unlabelled public SAT
answer, these two models account for the three certified SAT originals outside
the 487 expected SAT inputs.

Of the 111 Carcara-checked proofs, **93 passed the standalone uM kernel**.
Nine timed out during elaboration, including the seven-node TTA proof
(61,338,904 bytes; 1,800-second limit). Three originals exceeded the
challenge reader's nesting limit, and six encountered the resolution issue
below. The {download}`753-input result ledger <../../benchmarks/checker-regressions/qf-lra-remaining/results.csv>`
records the public verdict, proof digest, model outcome and uM stage for
each original.

SLURM job 507811 replayed the {download}`three depth failures <../../benchmarks/checker-regressions/qf-lra-remaining/um-v35-depth-replay.csv>`
with the v35 reader and the archived proofs. All three original challenges
built. The kernel accepted LassoRanker index 550. UART indices 719 and 721
reached the 600-second elaboration limit. This raises standalone kernel
coverage for the remaining batch from 93 to **94 of 111** checked proofs.

Six Heizmann proofs expose the same uM replay issue (diagnostic job 506003).
For example, step `r6736` at index 38 resolves
$(\lnot R \lor P \lor Q)$ against $\lnot P$ and $\lnot Q$ to derive
$\lnot R$. Here $P$ is `(< 0.0 0.0)`, $Q$ is `(> 0.0 0.0)`, and $R$
is their disjunction. Carcara accepts both resolution pivots. uM encodes
`>` by swapping the operands of `<`, so these two atoms share one internal
symbol. Its resolution-chain code removes every occurrence of the first
pivot, leaving no complementary literal for the second unit. The elaborator
stops before emitting a solution for the kernel. The per-file results
identify the failing step in each proof.
