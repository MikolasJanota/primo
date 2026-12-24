# Alethe coverage checklist for Primo certificates

Start with [Producing and checking certificates](../reference/certificate-production.md)
for current commands, runnable examples and the statement each artifact proves.

For a single QF_LRA query, [checked proof export](../reference/options.md#checked-proof-export) writes a complete Alethe refutation after Carcara validates it. The separate fragment export writes the prepared CNF and selected theory conflicts. The uM prover justifies the theory clauses and obtains the Boolean refutation separately from CaDiCaL. That route uses **CaDiCaL → LRAT → uM** for the Boolean refutation. The separate Alethe experiment below connects SMT theory clauses to original assertions and emits a complete refutation when the resulting clause set closes.

The [frozen QF_LRA qualification](#qualification-of-all-500-frozen-original-inputs)
now accounts for all 395 UNSAT proofs and 105 SAT models, using the original
SMT-LIB files. Its per-input ledger identifies the proof route used.

Carcara also checked complete Alethe proofs against **all 395 frozen UNSAT originals**. Each proof is available by frozen index in one of four archives. The final 53 required reasoning about Real conditionals under arithmetic comparisons. [Final results and reproduction](#comparing-arithmetic-terms-that-contain-real-conditionals) · {download}`395-input proof index <../evidence/data/qflra-alethe-originals.csv>`

To reproduce a historical producer job, use its recorded Primo and driver revisions together. For example, `db0cc059` used `--export-alethe` for fragments and the December 9 prepared driver enabled branch comparisons with `--split-comparisons`. The subsequent Python publication driver requested `--export-source-prefix` and derived branch comparisons automatically. The archived proofs remain independently replayable with Carcara.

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

## Second batch of 500 original inputs

The {download}`second batch manifest <../../benchmarks/checker-regressions/qf-lra-batch-2/manifest.csv>`
lists 500 inputs prepared for certificate and model checking. From the 1,753
QF_LRA files in the [full inventory](../evidence/uniform120.md), we excluded
the 500 frozen originals and took the next 500 by ascending SMT-LIB file
size, breaking ties by relative path. SLURM job 501320 verified each selected
file against its inventory SHA-256. Sizes range from 836 to 70,406 bytes.
The cutoff splits a tie at 70,406 bytes. That batch deferred the 753 files evaluated above.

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

## Default CLI on the frozen originals

SLURM array `498053` ran `primo --export-alethe FILE ORIGINAL` on all 500
frozen inputs. Carcara independently accepted all 395 published proofs against
their originals. All 105 SAT inputs printed `sat` and created no proof. Every
case used fresh native exports and the same proof command, without archived
lemmas or per-input route settings. The {download}`per-input ledger <../evidence/data/qflra-default-alethe.csv>` records the source and proof hashes.

Array `498054` checked 1,000 newly generated affine bound pairs against Z3.
Carcara accepted all 500 UNSAT proofs. The other 500 inputs returned SAT.
These measurements establish coverage for the tested inputs. The CLI reports
failure if it cannot complete and check a proof within its supported rules
and resource limits. [Command and dependencies](../reference/options.md#checked-proof-export)

### Producer contract for the uM definition reader

The public QF_LRA driver tries the source route and then the prepared-clause
route. Both assemble the same two groups of top-level definitions, in order,
before emitting assumptions or steps. The following contract comes from the
writers at Primo `9bab418d`.

| Writer | Forms that reach the proof |
|---|---|
| `CnfConflictCollector` in {download}`src/smt/cnf_export.cpp <../../src/smt/cnf_export.cpp>`, `print_ground_term`, then `proof_definitions` | Each ordered `:define-real` record becomes `(define-fun name () Real (ite guard then else))`. The native term printer uses `(/ p q)` for fractions and unary minus for negative values. The header translator promotes bare digits to integral Real decimals. Bodies can contain nested ground terms and earlier names. |
| `SourceClauses.term` and `intern` in `complete_source_clauses.py` | Each distinct compound term has one fresh, zero-argument name. The body refers to already interned children. Arithmetic `+`, `-`, `*`, `/` produces Real. The comparisons `<`, `<=`, `>`, `>=`, equality, `distinct`, and the connectives `and`, `or`, `not`, `=>`, `xor` produce Bool. `ite` takes its branches' sort. Ground leaves include original constants, Boolean literals and exact numbers. `number` can spell a fractional Real as a single signed or unsigned `p/q` token. Source `let` bindings are resolved in their lexical scope and source annotations are stripped before interning. |
| `SourceClauses.complete` and `complete_prepared_alethe.complete` | Both concatenate the ordered header and term definitions before the proof body. The body can contain top-level assumptions, clauses, premise references, separate anchor blocks with local assumptions, and subproofs that discharge those assumptions. |

The native writer and the interner can give different names to the same Real
conditional. A proof can therefore use either name for the same arithmetic
coordinate. The top-level definitions are proof abbreviations. Input-side
SMT-LIB function definitions are a separate original-challenge feature.
{download}`Native definition collector <../../src/smt/cnf_export.cpp>` ·
{source}`Ground term printer <src/smtlib/term_printer.cpp>` ·
{download}`Header translation <../../scripts/qualification/source_prefix/alethe_definitions.py>` ·
{download}`Term interning and original-source proof <../../scripts/qualification/source_prefix/complete_source_clauses.py>` ·
{download}`Prepared-clause proof <../../scripts/qualification/source_prefix/complete_prepared_alethe.py>`

A definition binds a term of the declared sort. Its body may refer to source
names and earlier definitions. The reader must reject a name collision, a
forward or recursive reference, a parameter list with members, or a mismatched
result sort. Compiling an abbreviation must contribute no assertion. Reuse
uM's ground-term compiler and indexed names for type checking and sharing.
Test definitions by consuming their meanings in a kernel-checked arithmetic
proof and by changing a required meaning or sort. The next commands have separate proof obligations. A top-level `assume`
must identify an original assertion. An assumption inside an `anchor` has
local scope until discharge. The gate rules justify primitive Boolean clauses directly. Resolution
must identify its earlier premises. Equality and conditional comparisons can require
congruence, transitivity and arithmetic obligations. For example,
`SourceClauses.real_equality` emits a signed equality coefficient in
`la_generic`. The older sidecar reader accepts numbered lemmas of signed
inequalities with positive weights. Recognizing the rule name alone cannot
establish that the reader can elaborate those equality steps.

**uM reader result.** On downstream commit `3f8dfc09`, job 498535 consumed
3 to 70,142 definition commands per proof across all 395 original UNSAT
challenges. Every file reached its first top-level `assume`. The smallest
file moved from a rejection on line 1 to the assumption on line 4.
Separately, job 498536 used the actual `SourceClauses` interner on 100 seeded
linear-arithmetic contradictions. uM used the named terms in each weighted
clause and the standalone kernel accepted all 100 resulting proofs. Doubling
one coefficient caused all 100 witnesses to be rejected during arithmetic
cancellation. [Frozen header results](../evidence/data/qflra-um-alethe-headers-v25.csv)

### Replaying a complete Alethe body against the original challenge

The 113-byte proof for `keymaera/division_dijkstra-node701.smt2` asserts
`(not (= x x))`, proves `(= x x)` by reflexivity and resolves the two units.
Carcara accepted those bytes against the original SMT-LIB file in job 498618.
The downstream v26 prover elaborated them against the frozen challenge, and
`check-solution` returned `challenge proven` on the elaborated uM solution.
The {download}`113-byte Alethe file <../examples/alethe/frozen-e2e/0000.alethe>`
has SHA-256 `bd888f7bb6f9a38110a68a0e6754bdd2dba0b672a245d3daeb4fe3fdaf439954`.
Removing the final resolution produced a missing-empty-clause error. In job
498619 a synthetic challenge replaced the asserted negation with `(= x x)`.
The reader rejected the Alethe assumption at line 1. Independently, the kernel
rejected the saved solution for the previous synthetic challenge with
`invalid solution`. {download}`Control driver <../../scripts/qualification/source_prefix/check_um_whole_controls.py>`

The original assertion count determines where to stop descending the balanced
conjunction. The prover indexes each leaf by compiled symbol and position.
Sorting takes O(n log n) for n assertions. A lower-bound lookup selects the
first matching position, including when the assertion itself is a conjunction.
`assertion_projection` proves containment under the original guard. The
reader checks the guard and conclusion before making that proof ID visible.
A named Boolean definition can denote an assertion. A local assumption in
an anchor requires its own scope and discharge and is rejected by v26.

The implementation checklist for the default proof uses the same guard
throughout. The arithmetic equality step must justify the disjunction from
the Real equality/order law. The `or` step must recover the written literal
sequence from its named premise. The arithmetic unit must pass the existing
weighted conflict checker and produce exactly the requested literal.
Resolution must consume both named premises, discharge complementary pivots
and justify contraction of the repeated residual literal. Only a derived
empty clause can finish the challenge. After definitions, an empty stream or a first
`la_generic` step named `lemma.0` or `lemma.0.sum` selects the sidecar reader.
{download}`v26 implementation <../../contrib/patches/micromath/alethe-original-units-v26/0030-Project-Alethe-assumptions-from-original-assertions-.patch>`
The archived arithmetic sidecar interface continues to obtain its propositional refutation through LRAT.

### Default-file replay and the first remaining obligation

For frozen input 0, Carcara and uM now consume the **same 604-byte default
proof**. Job 498674 built uM from the v27 offline archive, rebuilt the
original challenge from SMT-LIB and checked both archived proofs. In each
case Carcara returned `valid` and `check-solution` returned `challenge proven`.
After the sole assertion was changed from `(not (= x x))` to `(= x x)`,
Z3 returned SAT, the reader rejected each original assumption, and the kernel
rejected both saved solutions against the changed challenge.
{download}`Default file <../examples/alethe/frozen-e2e/0000-default.alethe>` ·
{download}`Reproduction command <../../scripts/qualification/source_prefix/compare_um_original.sh>`

| Default proof step | What the checked theorem establishes |
|---|---|
| `a0` | Its alias denotes the original assertion that `x = x` is false. The checker projects that assertion under the original guard. |
| `eq2`, `s4` | The rational equality/order bridge and De Morgan's law derive the disjunction of `x = x` and two copies of the negated bound. The `or` step checks that the three written literals rebuild the premise. |
| `s5` | The arithmetic prover checks the supplied weight and derives the unit `x ≤ x`. A zero weight is rejected. |
| `r6`, `r7` | Resolution with `a0` eliminates the equality. Idempotence contracts the two copies of the negated bound. Resolution with `s5` then derives the empty clause. |

The ID table holds the clause arity, its Boolean term and a theorem under
the challenge guard. Only earlier checked IDs are available as premises.
The default-file controls change the source alias, set the weight to zero,
substitute a different earlier resolution premise, or reverse the residual
literal. Each mutation fails at the affected proof step. At v27 the checks covered the forms above.
Later versions added [signed equality coefficients](#named-weighted-arithmetic-clauses)
and [resolution chains](#replaying-named-resolution-with-the-sat-checker).
Scoped assumption discharge remains open.
{download}`v27 checker implementation <../../contrib/patches/micromath/alethe-default-replay-v27/0031-Replay-the-default-arithmetic-equality-proof-with-na.patch>`

| Replay of all 395 frozen default files | Count |
|---|---:|
| Standalone kernel accepted | **1** |
| First rejection at an unmatched top-level assumption | **394** |
| Resource failure | **0** |
| Standalone kernel rejected an elaborated solution | **0** |

SLURM arrays 498622 and 498678 agreed on every per-file outcome. Array
498739 reproduced those rows and recorded the first inference written after
the assumptions. It was `la_generic` in 224 files, an `anchor` in 111,
`and_pos` in 24, `equiv_pos2` in 23, `false` in seven, `la_disequality`
in three, `eq_transitive` in two and `implies_neg1` in one.

The reader compared compiled symbols at original assertion boundaries.
The 394 diagnostics identify a failure of that comparison. They give no
verdict on the later rules in those proofs. The {download}`per-file replay
ledger <../evidence/data/qflra-um-alethe-replay-v27.csv>` records the first
construct, line and ID, both checker exits where reached, and input hashes.

**Next rule family.** First justify numeral equivalence under the surrounding
formula by congruence. In frozen input 1, the original contains `1` and the
emitter writes `1.0`. The uM term compiler represents the decimal by a
division. Changing only the spelling in the proof-local definitions advanced
that diagnostic replay from the assumption on line 11 to general resolution
on line 16 (job 498676). The unchanged file is counted as an assumption
rejection. This example gives a concrete second target: resolution with two
distinct residual literals. For broader coverage, the first written
inferences prioritize multi-literal weighted clauses, followed by scoped
assumption and discharge for anchors. Those counts describe syntax. The
reader stopped earlier on 394 files.
{download}`Source emitter <../../scripts/qualification/source_prefix/complete_source_clauses.py>` ·
{download}`Prepared emitter <../../scripts/qualification/source_prefix/complete_prepared_alethe.py>`

### Caching rational spelling justifications

The v28 adapter matches an Alethe assumption written with `1.0` to an
original assertion written with `1`. Job 499028 replayed the unchanged
frozen file for input 1. The reader accepted the assumption at line 11
and reached resolution at line 16. Changing the decimal to `1.1` caused
the reader to reject the assumption at line 11.

The reader first searches for an exact compiled symbol. On the first miss
it builds a second sorted index of original assertion positions. Each key
is a Boolean term with literal integer ratios reduced; supported enclosing
applications retain their operator and operand order. The calculator reads
integer numerators and positive integer denominators within its numeral
planning limits. Variables are opaque. Position breaks ties within each
index. For n assertions, sorting costs O(n log n) in addition to building
the normalized terms; subsequent index searches cost O(log n).

Two theorem-cache entries serve different uses:

| Key within a proof session | Kernel equation | Example of reuse |
|---|---|---|
| Original term symbol, spelling operation | `s = normalized(s)` | A comparison and an addition that both contain `1.0` reuse its reduction to `1`. A shared parent can reuse its congruence proof as well. |
| Ordered source and emitted formula symbols, transport operation | `source_formula = emitted_formula` | A second proof ID using the same assumption can reuse the whole formula equality. |

The 4,096-slot cache is shared with other proof operations. It checks the
operation, key and metadata epoch, retains valid theorems, and supplies
scratch-safe results on hits. A collision can evict an entry and require
a fresh derivation. Every match projects an original assertion. An exact
match uses the projection directly. A spelling match also rewrites that
guarded theorem with the checked transport equality. An unconditional
cached equality alone cannot introduce a premise.

In the `1`/`1.0` regression, the reader built one numeric reduction, hit
the division cache once under a different parent, and hit the complete
transport cache once under a repeated assumption. The standalone kernel
accepted the solution. The same checks cover `0.0`, division by one, and
a reduced half-integer fraction. In array 499029 all 1,000 generated
proofs reached kernel acceptance and all 1,000 changed-rational controls
failed at the intended assumption. Job 499040 also rejected a changed
rational after the correct equality had entered the cache.
{download}`Checker patch <../../contrib/patches/micromath/alethe-cached-rationals-v28/0032-Cache-checked-rational-spelling-and-congruence-equat.patch>` ·
{download}`Cache and mutation controls <../../scripts/qualification/source_prefix/check_um_rational_spelling.py>`

On the same 395 frozen files, array 499034 reduced first rejections at an
original assumption from **394 to zero**. One file again produced a solution
accepted by the standalone kernel. The following counts give the first rule
that stopped replay in each remaining file. There were no crashes or resource
failures. The {download}`v28 per-file ledger <../evidence/data/qflra-um-alethe-replay-v28.csv>`
preserves input hashes, checker exits and diagnostics.

| First remaining rule or construct | Files |
|---|---:|
| Multi-literal `la_generic` | 224 |
| Scoped `anchor` | 111 |
| `and_pos` | 24 |
| `equiv_pos2` | 23 |
| `false` | 7 |
| `eq_transitive` | 2 |
| Resolution shape | 2 |
| `implies_neg1` | 1 |

### Named weighted arithmetic clauses

Barbosa, Fleury, Fontaine and Schurr, *The Alethe Proof Format*, rule 11,
steps 1–5, specifies one coefficient per written literal. The reader pairs
them by position and negates the clause to obtain a conjunction. In uM's
left-minus-right upper-bound convention, a negative equality coefficient
selects the bound $a \le b$ and a positive one selects $b \le a$ for the
written literal `(not (= a b))`.
Inequalities use the coefficient magnitude. Clear denominators by a common
positive multiplier. A zero coefficient contributes neither a term nor
strictness. For equality-only contradictions uM may reverse every equality
to prove that a nonzero constant is positive. Variable cancellation and the contradictory constant are
planning checks. The kernel must derive each bound from its guarded premise,
prove the sum, and return precisely the disjunction in the file before the
reader can register its proof ID. This covers Real arithmetic. Each temporary `LraConflict` owns its GMP
weights until the named theorem has been constructed. Binary resolution with
a complementary unit can consume either disjunct. At v29 the implementation excluded integer rounding and general propositional resolution.
Pairing and projection selection require
one visit per literal in addition to polynomial normalization and proof work.

The v29 reader accepts decimal and rational coefficients, including bare
negative tokens and the unary minus emitted by Primo. For example, the clause
`(cl (not (= x y)) (<= x y))` with `:args ((- 1.0) 1.0)` uses the equality
to derive $x \le y$. The other negated clause literal supplies $y < x$.
Their sum gives $0 < 0$. Reversing only the equality coefficient leaves
uncancelled variables and the reader rejects the witness.

Array 499295 generated 1,000 two-literal proofs whose empty clause depends
on the named arithmetic theorem. Carcara accepted all 1,000 proofs and
`check-solution` accepted all 1,000 independently elaborated solutions.
Setting a necessary coefficient to zero caused 1,000 rejections at variable
cancellation. Job 499348 separately exercised bare negative coefficients,
both orientations of conflicting equalities, and zero-weight strictness.

On the 395 hash-pinned default files, SLURM array 499296 moved **all 224**
previous first rejections at `la_generic` to later rules. Of these, 206 next
needed resolution, 17 needed `and_pos` and one needed `or_neg`. One of the
395 files produced a solution accepted by the standalone kernel, the same
complete-proof count as v28. All other files stopped at a named rule. There
were no kernel rejections, crashes or timeouts.
{download}`Per-file results with hashes <../evidence/data/qflra-um-alethe-replay-v29.csv>` ·
{download}`Generated Carcara and kernel checks <../../scripts/qualification/source_prefix/check_um_named_farkas.py>` ·
{download}`Coefficient boundary controls <../../scripts/qualification/source_prefix/check_um_farkas_edges.py>`

### Replaying named resolution with the SAT checker

The Alethe specification, rules 6–7 (pp. 30–31), defines a chain of binary
resolutions. For the unannotated chains emitted here, walk the cited premises
in order. Each binary link must have a unique complementary signed-literal pair.
Remove its occurrences and concatenate the residual literals. The last link
can reorder and contract duplicates. It must preserve every distinct residual
and may not increase its multiplicity. A compound Boolean
formula in a literal position remains one atom. Use the existing signed LRAT
reverse-unit-propagation checker to derive each link under the original guard,
using only its two parent theorems. Build a balanced disjunction from the written literal order for the final clause. The empty clause must yield a contradiction under that
same guard. The reader also accepts the equivalent unannotated `th_resolution`
rule. Explicit pivot arguments and ambiguous pivot choices are outside this
subset.

For example, from $A \lor B$, $\neg A \lor C$, and $\neg B \lor D$,
the intermediate clause is $B \lor C$ and the written result is $C \lor D$.
To check the first link, falsify $B$ and $C$. The first parent forces $A$;
the second is then false. For the next link, falsify $C$ and $D$. The
intermediate clause forces $B$, contradicting the third parent.

Each `CheckedClause` retains its ordered array of literal symbols for later
references. The current link borrows its parents and owns the temporary
residual array. The adapter maps the two parents and conclusion into a
local SAT vocabulary. `sat_rup_pair` imports the guarded theorems, and calls the same
`lrat_signed_derive` that checks signed LRAT additions. Its scratch result
survives teardown of that link's clause table. The caller owns the Boolean
library and the lifetime of symbols in the surrounding SMT proof. The
two-hint replay therefore leaves definition collection to the caller.
The simple pivot, multiplicity and atom lookups take at most quadratic time
in the combined width per link, before kernel work.

SLURM array 499988 replayed the same 395 files and original challenges as
v29. All 208 previous resolution stops advanced. The standalone kernel now
accepts **3 of 395** complete proofs, including the two previously blocked
at a three-literal clause with a non-unit residual (indices 1 and 2).
Across the corpus the most frequent next stops are `and_pos` (204 files) and
scoped `anchor` (120 files). Every remaining result is a reader rejection
with a named construct. There were no kernel rejections, crashes or timeouts.
{download}`Per-file results with hashes <../evidence/data/qflra-um-alethe-replay-v30.csv>`

Array 499967 checked 1,000 generated chains with 3–13 named parents in the
first resolution step. Carcara and the standalone kernel accepted every
positive proof. The adapter rejected all 1,000 mutations: a repeated premise
without a pivot, a missing residual, or extra copies of the written literals.
Job 500022 separately exercised the signed LRAT file path on the existing
56 RUP fixtures in raw and compact modes and 18 rejected inputs.

{download}`Signed LRAT integration <../../contrib/patches/micromath/alethe-resolution-v30/0034-Derive-named-Alethe-resolution-chains-with-scoped-si.patch>` ·
{download}`Generated chain and mutation checks <../../scripts/qualification/source_prefix/check_um_resolution_chains.py>`

### Written shapes in the default QF_LRA corpus

SLURM job 500060 parsed every command in the 395 frozen proofs after
checking both the proof and original SMT-LIB SHA-256 against the v30
ledger. The files contain 8,230,160 commands, including 131,540 anchors
and the same number of closing subproofs. Each row in the compressed CSV
gives the occurrence count and the index and ID of its first example.
Literal shapes record leading negations after alias expansion, the outer
constructor and its arity, and the operand sort for equality and ITE.
Duplicate counts use written literal syntax. A row describes an observed
shape. Kernel qualification requires a separate replay receipt.

{download}`Written command inventory (gzip CSV) <../evidence/data/qflra-um-alethe-shapes.csv.gz>` ·
{download}`Inventory generator <../../scripts/qualification/source_prefix/inventory_um_alethe.py>`

In SLURM job 500075, Carcara and standalone uM accepted three focused
proofs. Each cited its tested inference on the path to the final empty
clause. The constant fixtures resolve `true` with an asserted `(not true)`
and `(not false)` with an asserted `false`. uM defines its true symbol as
the negation of false, so signed resolution needs the spelling of that
literal to distinguish its two roles. The third proof opens a five-operand
`or` with a compound disjunct. The v31 reader compared the compiled Boolean symbols at each operand position
with those of the premise and reused its disjunction theorem. A polarity change
in each constant fixture and flattening the compound disjunct in the
third fixture all failed at the tested step.

{download}`Focused fixtures <../../scripts/qualification/source_prefix/check_um_boolean_clauses.py>` ·
{source}`Job 500075 verdicts and checker revision <docs/run-log.json>`

### Scoped Boolean and equality inferences

The v32 reader represents a nonempty clause by a theorem
$G=G\land C$, where $G$ is the active guard and $C$ is the disjunction of
the clause's literals. At top level $G$ is the original assertion guard.
A local assumption $A$ extends it to $G\land A$. The projection onto $A$
justifies the new assumption. When a step cites an outer theorem, the
reader projects back through the intervening guards and composes the
containments. For an empty clause the signed LRAT checker derives
$\neg G$. This theorem can close the original challenge or justify a
local contradiction for discharge.

A `ProofFrame` owns a table boundary, its closing ID, its parent guard
and its assumption count. At closure the reader matches each discharge ID
and literal with its assumption, then checks the final local conclusion.
It curries the assumptions in reverse introduction order and reassociates
the resulting clause in written order. Popping the frame restores the
hash bucket heads and releases its literal arrays and theorem references.
Only the discharged clause enters the parent's table. For example, a
local assumption $\neg p$ supplies the written discharge literal
$\neg\neg p$. Its compiled Boolean symbol can be $p$. The proof uses
a checked Boolean equality to connect the two spellings.

The Alethe specification's gate clauses (rules 48–62 and 65–68) determine
which operands and polarities are legal. A fixed-size gate first checks
these positions and sorts, then instantiates the Boolean library's
tautology proof. For `and_pos` and `or_neg`, the index refers to the
original operand list. The proof follows one path through the compiler's
balanced binary tree. The full clauses use complement, De Morgan and
reassociation. Clause weakening checks a preserved prefix, reordering
checks the multiset, and contraction checks a duplicate-free subsequence
containing every distinct premise literal.

For a congruence step the reader checks each changed argument against its
cited equality. It composes proved argument conversions through the
kernel representation, including the pair that holds ITE branches.
Transitivity checks consecutive endpoints. Constant-condition simplification
uses the corresponding true or false ITE theorem. Each rule must establish
the written conclusion before the reader publishes its ID.

SLURM job 500111 checked the fixed gates, both Real-ITE branches, local
contradiction, clause operations, arithmetic congruence, and the largest
observed full conjunction clause (159 operands). Array 500144 checked
1,000 mixed scoped proofs with seeds 32000–32999. Each seed instantiates
one of the two Real-ITE branches and varies its guard, affine branch terms
and mutation. Carcara and the standalone
kernel accepted all positives. Each mutation failed at the designated
step. On the frozen corpus, array 500112 advanced from 3 to **320 of 395**
standalone replays. The other 75 files stopped at 39 arithmetic
disequalities and 36 resolution steps.

{download}`Focused checks <../evidence/data/qflra-um-alethe-focused-v32.csv>` ·
{download}`Seeded checks <../evidence/data/qflra-um-alethe-mixed-v32.csv>` ·
{download}`Frozen-file outcomes <../evidence/data/qflra-um-alethe-replay-v32.csv>` ·
{download}`Fixture generator <../../scripts/qualification/source_prefix/check_um_emitted_shapes.py>`

(frozen-real-kernel)=
### Complete default QF_LRA kernel replay

The standalone uM kernel proved **395 of 395** frozen default QF_LRA
refutations against their original challenges in SLURM array 500243. The
source, Alethe proof and challenge hashes match the v30 ledger on every row.
The v30 reader proved three files. The v32 ledger retains the first failing
step for each of its 75 open files so that the same proof can be replayed.

Two interactions between previously checked rules accounted for the v32
failures. A Real equality containing an ITE can already have a Boolean
encoding based on its branches when `la_disequality` requests the two order
comparisons. The reader now derives the equivalence with the conjunction of
those comparisons from rational equality and caches the unconditional proof.
The source compiler can fold the written literal `(not true)` to false.
For signed LRAT replay the reader restores the explicit negative literal in
the premises and conclusion, then transports the result back along a proved
Boolean equality. The v33 `or` and `refl` handlers check operand syntax
after expanding definitions. The focused cases `ite_disequality` and
`folded_not_true` combine the rules that expose these two failures.

| Frozen replay | Per-process limit | Standalone kernel verdicts |
|---|---:|---:|
| v32, 500112 | 120 s | 320/395 |
| Integration fixes, 500200 | 120 s | 394/395 |
| v33, 500243 | 600 s | 395/395 |

Index 321, `tta_startup/simple_startup_4nodes.abstract.induct.smt2`, timed
out in the intermediate run. The final array used one CPU and 8 GiB per
shard. These measurements establish proof coverage at the stated limits.

The matrix groups 8,230,160 commands into 77,273 frozen shapes. Each row
names the emitter, the uM derivation, a focused fixture for that mechanism,
and the first frozen file and command ID exhibiting the exact shape.
The inventory records scope, arities, signs, duplicate multiplicities and
the arguments selecting the proof recipe. The executable check binds all
47 focused fixtures to their source and proof hashes, Carcara verdicts and
standalone kernel receipts. It checks dependencies back from the final empty
clause, including the last step of a subproof. The supplemental matrix identifies 49 further live shapes by exact fixture and step.
The focused set also covers
short reflexivity proofs and disjunction widths outside the frozen examples.

Run `python3 scripts/qualification/source_prefix/check_um_rule_coverage.py`
to verify the published matrix. Supply `--proof FILE --source ORIGINAL` to
check a new proof against the reviewed shapes. Job 500242 checked the 47
focused proofs and 63 targeted rejections. Array 500244 checked 1,000 mixed
proofs (seeds 32000–32999) with Carcara and the standalone kernel, and
rejected each seed's mutation at the designated step. The clean offline
rebuild in 500303 exercised SAT, LRA, LIA, arithmetic sidecars, original
assumptions and resolution, including the 113-byte and 604-byte comparisons
and changed-original challenges. Job 500304 reran LRA and the focused suite
with address and undefined-behavior sanitizers, with leak detection disabled.

{download}`Shape matrix <../evidence/data/qflra-um-alethe-coverage-v33.csv.gz>` ·
{download}`Focused-only shapes <../evidence/data/qflra-um-alethe-focused-shapes-v33.csv>` ·
{download}`Final per-file ledger <../evidence/data/qflra-um-alethe-replay-v33.csv>` ·
{download}`Intermediate replay <../evidence/data/qflra-um-alethe-integration-500200.csv>` ·
{download}`Focused receipts <../evidence/data/qflra-um-alethe-focused-v33.csv>` ·
{download}`Seeded receipts <../evidence/data/qflra-um-alethe-mixed-v33.csv>` ·
{download}`Recoverable v33 queue <../../contrib/patches/micromath/alethe-complete-v33/README.md>`

### Redundant work in the default Alethe proofs

A backward trace from the final empty clause found **3,606,092 unused commands
out of 8,230,160** in the 395 frozen files. Removing just those lines saves
386,546,077 of 937,743,808 Alethe bytes (41.2%). The resulting files total
551,197,731 bytes. The trace follows named
premises, discharged assumptions, implicit final steps inside subproofs, their
opening anchors, and transitive proof definitions. It preserves the original
line order and bytes of the retained commands. In job 500372 Carcara
accepted all 275 changed slices against their original inputs, and the
standalone uM kernel proved all 275 original challenges. The other 120
slices matched their kernel-checked frozen files byte for byte. These figures measure the
reachable proof as written. A different derivation can be shorter still.

| Commands outside the final dependency chain | Count |
|---|---:|
| Resolution steps | 2,451,472 |
| Proof-local definitions | 611,256 |
| Weighted arithmetic steps | 261,748 |
| Entire subproofs (opening and closing commands counted separately in the total) | 50,783 |

The 96 SAL files alone account for 314,918,775 removable bytes. In input 360,
24,029,800 of 35,284,459 bytes can be removed, including 190,048 resolution
steps. The prepared-clause builder already knows which inputs the final LRAT
trace selected. When its source-prefix definition list is empty, it still
justifies every prepared clause, invoking CaDiCaL afresh with the common
clause database for each obligation. It also emits the full native group
list. The v2 qualification route uses these extra obligations to audit every
prepared clause. Both source and prepared writers publish their full macro lists.
The first optimization to test is generating the selected obligations and
native groups only, then emitting their reachable definitions. Compare
CaDiCaL invocations, Alethe bytes, elaboration time and peak memory on SAL
and the whole frozen suite. The dependency audit measures output savings;
it does not time an optimized producer.

**Two hand traces.** In input 0 the original assumption is `¬(x = x)`.
The 604-byte default proof derives `x = x ∨ ¬(x ≤ x) ∨ ¬(x ≤ x)`, opens
the disjunction, proves `x ≤ x`, and resolves to contradiction. Every
command is reachable. Reflexivity supplies `x = x` directly, so the
113-byte comparison requires just the assumption, reflexivity and one
resolution. For input 1 the source asserts `¬(a = 1 + (a − 1))`. The two
comparison directions used in its proof refer to the original right side.
Four additional definitions (t7–t10) build a second spelling and its two
comparisons. Nothing in the final derivation references those four names.

| Same original challenge | Alethe bytes | Elaborated uM bytes | Executed / retained theorem facts |
|---|---:|---:|---:|
| Input 0, default arithmetic derivation | 604 | 2,865,508 | 636,193 / 289,136 |
| Input 0, reflexivity derivation | 113 | 1,557 | 636,724 / 176 |
| Input 1, default | 1,172 | 3,048,516 | — |
| Input 1, four unused definitions removed | 964 | 3,048,516 (same SHA-256) | — |

The uM exporter already eliminates duplicate and unreachable theorem facts.
Job 500433 measured the counters above with `MICROMATH_EXPORT_PROFILE=1`.
Even the short proof executed over 636,000 facts. In `smt/prove-lra.c`,
a whole Alethe body enables rational preparation and bridge construction
before the reader dispatches the first inference. Job 500434 printed the
existing recorder counters at these phase boundaries. The short proof used
636,137 recorded operations for library setup, 385 for bridges, and 198 for
the body and finish. The default used 635,147, 384 and 657, respectively.
Both instrumented solutions were byte-identical to the uninstrumented files.
Test demand-driven preparation on reflexivity, pure Boolean
and mixed arithmetic cases. Simply selecting the shorter input-0 proof
greatly reduces exported bytes but did not reduce executed facts in this pair.

A separate replay cost is visible in `resolution_chain` and `sat_rup_pair`.
The frozen files specify 7,400,398 binary resolution links. Each link starts
and ends a signed LRAT session for two parents. Pivot search compares parent
literals pairwise, and forming the local SAT vocabulary scans the current
atom list for each literal. Measure these costs on wide clauses with compound
literals and duplicate residuals after trimming unreachable steps. Any reuse
must retain the guard, signed constant spelling and exact residual checks.

{download}`Reproduce the per-proof dependency trace <../../scripts/qualification/source_prefix/audit_frozen_alethe_slice.py>` ·
{download}`Per-file sizes, hashes and checks <../evidence/data/qflra-um-alethe-efficiency-v33.csv>` ·
{download}`Qualification and commands <../run-log.json>`

### Implementation work following the efficiency review

We changed how Primo builds default QF_LRA certificates and measured the
result against the 395 frozen exports studied above.
The publication path now uses the closing LRAT trace to select prepared
obligations before calling CaDiCaL for their justifications. Primo still
produces the native sidecar and the reader checks every supplied group.
The Python writer constructs bridge steps only for selected groups. The
`NumberedClauses` owner keeps the original input numbers and assigns proof
labels after it knows which native groups to import. The source and prepared
writers share `SourceClauses.write_proof`, which follows proof-local names
back through the ordered definitions and emits them before their uses.
Both writers select a reflexivity unit for identical Boolean or Real equality
operands. The qualification driver's existing v2 mode still checks every
prepared obligation. Job 500739 exercised these boundaries, including
transitive quoted names and an unselected prepared clause.


#### Qualification of the smaller proofs

The v34 uM reader prepares rational theorems and signed SAT schemas when
first requested during whole-proof replay. For bodies containing only
assumptions, anchors, reflexivity and resolution it also skips the arithmetic
bridge pass. Saving a reusable theory keeps eager preparation. This change
is in the downstream checker. The standalone kernel accepts the same
challenge format. On the 113-byte reflexivity proof, job 500525 measured
948 executed and 176 retained facts, compared with 636,724 executed and
176 retained in v33. The new default emitter produced a 250-byte proof of
the same input, including two local definitions. Its checked uM solution
is 1,557 bytes.

SLURM job 500656 regenerated all 395 UNSAT proofs. Their combined size fell
from 937,743,808 to **551,692,461 bytes**. The earlier 551,197,731-byte
estimate counted reachable lines in the old proofs. Regeneration can choose
different derivations. Job 501036 traced every one of their 4,631,121 commands backward
from its final empty clause and found zero unused commands. Job 500738
found 6,493 additional written shapes in the regenerated cohort: 6,483
resolution signatures and 10 full conjunction signatures. The supplement
gives the checked representative file and step, fixture and derivation.
The new default reflexivity branch in `SourceClauses.build` is exercised
by the existing Real and Boolean reflexivity fixtures. Jobs 500595 and
500596 checked 47 focused proofs with 63 targeted mutations and 3,000
seeded mixed proofs with one targeted mutation each.

On the shortened proofs for inputs 200 and 360, gprof attributed 42.31%
and 55.07% of self samples to the theorem exporter's fact-table lookup in
`prover/core/export.c`. On input 360, 102,350 calls to `sat_rup_pair` took
0.03% of self samples, `sat_view` took 0.10%, and `resolution_chain` took
0.14%. Callees also do work on behalf of resolution. Job 501056 separately
profiled a 159-operand clause, a compound disjunction, a constant residual
and contraction, with kernel replay for each. These profiles support
investigating theorem-fact lookup before modifying the checked pivot or
multiplicity algorithms.

The paired publication measurement used a fresh process per export,
alternating the order of the two drivers by frozen index. It used the same
native Primo, CaDiCaL, Carcara and original input in each pair. The time
includes the exporter's Carcara check. Summed over the 395 files, publication
fell from 3,770.43 to 2,967.43 seconds and CaDiCaL invocations from 116,325
to 65,692. All 50,633 saved calls came from the 96 SAL files, whose summed
time fell from 1,697 to 850 seconds. The overall median rose from 0.146 to
0.162 seconds. These are single-run observations. Median driver peak RSS
was 25,088 KiB in both runs.

The public CLI reproduced every measured proof digest on the 395 UNSAT
originals and returned SAT on the 105 SAT originals (job 501058). On
3,000 generated queries it agreed with Z3 on all 1,500 SAT and 1,500 UNSAT
answers. Carcara accepted every published proof (job 501059). In the separate
model stage, Dolmen accepted all 105 frozen SAT models under the exporter's
preprocessing-off setting. A real-seed OpFuzz campaign produced 160 retained
mutations. The native solver and Z3 agreed on the mutated inputs tested by YinYang.
Both proof exporters returned SAT on 142 cases and published a checked
refutation on five UNSAT cases. The remaining 13 UNSAT mutations, involving
negated Real `distinct` terms, failed on both exporters because the local
justification of `prepared.1` returned SAT. Neither exporter published a
proof for these inputs. All five published refutations also passed uM against
new challenges built from the mutated originals.

Standalone paired replay in job 500736 proved all 395 regenerated files
and all 395 matched baselines. Job 500740 separately replayed all 395
original frozen proof files with the new reader. Summed uM elaboration
time fell from 2,456.71 to 1,835.59 seconds, and median peak elaborator
RSS fell from 95,020 to 70,660 KiB. The resulting kernel files totaled
12,685,160,578 bytes, 0.15% larger than the 12,665,637,732-byte baseline.
Standalone kernel checking took 97.51 seconds in total, versus 96.72.
Index 321 still required about 25 GiB peak RSS and 300 seconds of
elaboration. The Linux per-child RSS measurement exceeded SLURM's 9 GiB
request on that node.

{download}`Paired export and kernel measurements <../evidence/data/qflra-um-alethe-publication-v34.csv>` ·
{download}`Frozen replay <../evidence/data/qflra-um-alethe-replay-v34.csv>` ·
{download}`Additional shapes <../evidence/data/qflra-um-alethe-new-shapes-v34.csv.gz>` ·
{download}`Real-seed mutation outcomes <../evidence/data/qflra-um-alethe-mutants-v34.csv>` ·
{download}`Public CLI on frozen inputs <../evidence/data/qflra-um-alethe-public-cli-v34.csv>` ·
{download}`Public CLI on generated inputs <../evidence/data/qflra-um-alethe-generated-cli-v34.csv>` ·
{download}`Independent SAT model checks <../evidence/data/qflra-um-alethe-models-v34.csv>` ·
{download}`Offline v34 recovery <../../contrib/patches/micromath/alethe-demand-v34/README.md>`

## Automatic completion on frozen originals

Carcara checked **282 complete Alethe refutations of the 395 frozen UNSAT originals** with its ordinary resolution checker. A Primo-side experimental adapter generated each proof from the original SMT-LIB assertions and available theory clauses, with no hand-written per-input steps. All 15 earlier hand-completed examples now close automatically. Of the 80 inputs with archived arithmetic sidecars, 33 now have complete refutations. The other 249 successes used fresh exports. The adapter runs separately from Primo’s native Alethe exporter.

| Same 395 original files | Fully checked by Carcara | Remaining outcomes |
|---|---:|---|
| Primo-side adapter with supplied sidecar clauses | **282** | 113 satisfiable propositional abstractions |
| Same adapter with every supplied sidecar clause removed | **140** | 255 satisfiable propositional abstractions |
| cvc5 1.3.4 Alethe output | **0** | 264 proofs with unchecked steps (`holey`), 130 rejected at the named rewrite `ite-eq`, one 30-second proof-generation timeout |

Both Carcara modes gave the same verdict for every proof in the table. Both used integer-to-Real subtyping and SMT-LIB let expansion. The second mode also allowed reverse unit propagation (RUP) for resolution. The 113 open abstractions came from four families: SAL (57), SPIDER (26), TTA startup (24) and UART (6). A satisfying assignment to the adapter’s propositional clauses leaves an arithmetic proof obligation open. The earlier, separate uM pipeline kernel-checked all 395 original UNSAT statements.

**Contribution of the supplied arithmetic clauses.** Of the 282 checked proofs, 173 use arithmetic from fresh Primo exports and 33 use arithmetic from archived refinement sidecars. The latter can contain order, guidance and learned clauses added by the Primo qualification driver. A byte comparison found all 767 selected fresh rows and all 6,159 selected archived rows unchanged in the proofs. Removing all such rows while retaining the terms, definitions, Boolean clauses and order implications left 140 inputs with independently checked refutations. The other **142 depended on those rows in this experiment**, including all 33 archived-sidecar successes. On 64 inputs the selected proof used a supplied row and a second proof closed without one. On the other 76 the selected proof already used none.

**Controls.** Carcara rejected all 282 primary proofs and all 140 alternate proofs after the harness removed the original assertions. These negative controls used RUP mode. Each rejection occurred when matching an assumption to the problem. For each of the 206 primary proofs using a supplied weighted step, the harness also set every coefficient in the first selected sidecar step to zero and kept the original problem intact. All 206 were rejected because the resulting inequality was noncontradictory.

**Worked example.** Frozen input 201, `spider_benchmarks/pd_finish.induction.smt2`, has 396 archived arithmetic rows. The completed proof uses one original assertion and row `lemma.395`, the last of 89 learned clauses after 307 seed clauses. It expresses transitivity: from `x_27 ≤ x_0` and `x_0 < 2·x_2 + x_1`, infer `x_27 < 2·x_2 + x_1`. Removing the sidecar rows leaves the abstraction satisfiable. To replay from the repository root with Carcara revision `819f309` and the frozen input tree:

```sh
carcara check --allow-int-real-subtyping --expand-let-bindings \
  docs/examples/alethe/frozen-automated/0201.alethe \
  "$QF_LRA/spider_benchmarks/pd_finish.induction.smt2"
```

{download}`Browse input 201’s proof <../examples/alethe/frozen-automated/0201.alethe>` · {download}`All 282 primary proofs, indexed by frozen input number <../evidence/data/qflra-automatic-alethe.tar.xz>` · {download}`395 per-input verdicts, paths, proof hashes and controls <../evidence/data/qflra-automatic-alethe.csv>`

### How the adapter constructs a proof

`SourceClauses` in `scripts/qualification/source_prefix/complete_source_clauses.py` owns the term and clause tables for one input. Its proof rules follow Barbosa, Fleury, Fontaine and Schurr, *The Alethe Proof Format*, in particular rules 3–7, 9–13, 34, 48–68 and 79. Its backwards selection of positive LRAT dependencies follows the [text LRAT replay design](#from-primo-to-the-um-kernel). [Alethe specification](https://alethe-proofs.github.io/specification.pdf)

1. Intern ground subterms by operator, children and sort. Expand simultaneous SMT-LIB let bindings in the defining scope. Give compound terms proof-local names. Only original assertions supply top-level assumptions. A guarded Real conditional has a checked subproof discharging its local branch assumption. Ten primary proofs use these subproofs.
2. Emit Boolean connective clauses and link each binary Real equality to its two order bounds in both directions. Group parallel affine comparisons by normalized rational coefficient vector and link adjacent bounds with weighted implications. Sorting a group of *k* bounds takes O(*k* log *k*) comparisons. For a selected sidecar clause, retain its original text. Alethe arithmetic steps then connect its raw literals to their Real-sorted abbreviations, including comparisons that spell the same numeral as `0` and `0.0`.
3. Give the numbered clauses to CaDiCaL. Trace positive LRAT hints backwards from the empty clause, then emit the selected premises and derived clauses in dependency order. A single LRAT premise can stand for deleting duplicate literals. Emitting explicit `contraction` or `reordering` where applicable brought ordinary resolution acceptance from 218 to 282 on the same inputs. Carcara checks the whole proof against the original. The adapter does not generate arbitrary new separating inequalities or translate RAT steps. Unsupported terms and non-RUP traces share the `unsupported` outcome and have distinct diagnostics. The harness records timeouts separately.

**Reproduction.** From a staged Primo checkout on SLURM, set `PRIMO_CORPUS` to the original QF_LRA tree, `PRIMO_ARCHIVE` to the prior producer results root identified by the frozen ledger, and `PRIMO`, `CADICAL`, `CARCARA`, `CVC5` and `PYTHON` to the executables (Python 3.11 in the measured run). Create the `logs` directory before submission. The runner calls supplied sidecar clauses `native` in its flags and raw receipts. Each array writes per-input receipts under `results/alethe-sweep-JOBID/`.

```sh
driver=scripts/qualification/source_prefix/sweep_complete_alethe.sbatch
sbatch "$driver" --explicit-contraction
sbatch "$driver" --without-native --explicit-contraction
sbatch "$driver" --reference
```

SLURM jobs `497108`, `497109` and `496990` produced the three table rows. Each producer or checker invocation had 20–30 seconds, with a 240-second limit per input and a 4 GiB allocation per shard. The comparison measures proof coverage for these checker and producer revisions. The {download}`run log <../run-log.json>` records the binary identities and earlier trials.

### One missing arithmetic implication in the gasburner benchmark

Frozen input 180, `sal/gasburner/gasburner-prop3-2.smt2`, had the fewest interned terms among the 113 open inputs (235). Its original abstraction had 404 clauses, including six from Primo’s arithmetic export. One missing implication can be stated using just two Real variables:

$$
x_3 \le 0 \quad\land\quad 0 \le x_4
\quad\Longrightarrow\quad 20 x_3 \le x_4 .
$$

Multiplying the first premise by 20 gives $20x_3 \le 0$, and the second gives $0 \le x_4$. To check the Alethe step, assume its conclusion is false, so $x_4 - 20x_3 < 0$. Add that inequality to $20x_3 \le 0$ and $-x_4 \le 0$. The variable terms cancel, giving $0 < 0$. These are the three `la_generic` weights `1, 20, 1` in the literal order of step `gap.5`. The two-variable fixture asserts the premises and the negated conclusion. Removing any one assertion makes it satisfiable. {download}`Reduced problem <../examples/alethe/gasburner-gap/sign.smt2>` · {download}`Five-line proof <../examples/alethe/gasburner-gap/sign.alethe>`

**Where this occurs in the original.** With the other two additions below present, a Boolean model of all 406 retained clauses sets both premise comparisons to true and the conclusion to false. The adapter’s existing order implications compare parallel affine bounds. This inference combines bounds on two different variables. The model exposes the missing connection without assigning any real values to $x_3$ or $x_4$.

| Added clause | What it proves |
|---|---|
| `gap.2` | From $x_{12} \le x_4+x_6$, $x_4 \le x_2 \le x_1$, and $x_1+x_6 \le 1$, derive $x_{12}<60$. |
| `gap.5` | From $x_3 \le 0 \le x_4$, derive $20x_3 \le x_4$. |
| `gap.10` | Let $t$ be the source conditional `(ite (not x_9) (+ x_3 x_6) x_3)`. From $x_{11} \le t \le x_3$ and $20x_3 \le x_4 < 60 \le x_{12}$, derive $20x_{11} \le x_{12}$. |

SLURM job `497208` used Primo’s exact arithmetic witness builder on Boolean assignments to this input. It found 11 conflicting sets of comparisons. Deletion trials retained the three clauses above. Replay jobs `497209` and `497210` reproduced the frozen source, sidecar and original CNF hashes, then appended just those three clauses over existing atoms. Carcara checked the resulting empty clause against the original SMT-LIB file with ordinary resolution. Omitting any one of the three left a checked satisfying assignment to the remaining Boolean clauses. This establishes that each is needed **within this set**. Changing the weight 20 to 19 caused Carcara to reject both the full and reduced proofs at `gap.5`.

The earlier sweep still measures 282 automatic completions. This follow-up supplies a checked completion for one further original. To repeat the additions and controls, run the {download}`replay driver <../../scripts/qualification/source_prefix/check_gasburner_gap.py>` from the repository root in SLURM:

```sh
python3.11 scripts/qualification/source_prefix/check_gasburner_gap.py \
  ORIGINAL PRIMO CADICAL CARCARA CVC5 NEW_OUTPUT_DIRECTORY
```

{download}`Three arithmetic clauses <../examples/alethe/gasburner-gap/additions.alethe>` · {download}`Complete proof for input 180 <../examples/alethe/gasburner-gap/0180.alethe>`

### Replay of prepared clauses from original assertions

On frozen gasburner input 180, Carcara checked a complete proof that justifies **all 142 of Primo’s prepared clauses from the original SMT-LIB assertion**. The global CaDiCaL query contains exactly those clauses and the six exported arithmetic clauses on 81 Boolean variables. Its empty clause depends on 29 prepared clauses and five sidecar steps (`lemma.0`, `lemma.1`, `lemma.2`, `lemma.4`, `lemma.5`). All six sidecar steps appear byte for byte in the proof. The three extra gasburner clauses from the previous experiment are unnecessary on this route. {download}`Complete proof <../examples/alethe/gasburner-prepared/complete.alethe>` · {download}`Prepared SMT-LIB <../examples/alethe/gasburner-prepared/prepared.smt2>` · {download}`Six exported lemmas <../examples/alethe/gasburner-prepared/prepared.smt2.alethe>` · {download}`Numbered source prefix <../examples/alethe/gasburner-prepared/prefix>`

**How the clauses acquire proofs.** The driver runs Primo twice with preprocessing mode `off`, once for the prepared SMT-LIB and sidecar, once for the v2 source prefix. The prefix supplies candidate meanings for SAT variables. The driver matches signs and variable identities across exports, checks that the two theory streams agree, and represents each prepared gate by a proof-local abbreviation for its underlying formula.

For example, the original asserts `x_7 = ite(x_5, 0, 1)` inside a conjunction. Under `x_5`, the conditional equals zero. Equality transitivity derives `x_7 = 0`, which supplies `x_7 ≤ 0` in the checked proof. The other bound, `0 ≤ x_7`, follows independently from the original conjunct `x_7 ≥ 0`. In the prepared file, `primo_cnf_13` represents the conjunction of these bounds, and `input.85` is the clause `¬x_5 ∨ primo_cnf_13`. The branch proof supplies the connection to the written assertion.

For each prepared clause, the driver temporarily assumes the opposite of every literal. It asks CaDiCaL to refute these assumptions using the original assertion and checked Boolean, equality and affine-order steps. All six imported sidecar clauses are excluded from these local SAT queries. Alethe resolution replays the LRAT dependencies, and a subproof discharges the temporary assumptions. The driver obtains the global trace first and emits its resolution steps last, after all prepared clause proofs and the sidecar steps are in scope. Carcara checks the complete result in ordinary resolution mode. The driver uses rules 7, 10, 11, 13 and 26 and the connective rules from the [Alethe specification](https://alethe-proofs.github.io/specification.pdf).

**Checks and scope.** The same driver also produced checked proofs for `bignum_lra2` and gasburner inputs 184 and 185. It declined frozen input 0 (v4 early contradiction) and pursuit input 183 (v3 Real definitions). These are six focused inputs in total. That revision supported v2 single-query QF_LRA exports and positive LRAT dependencies, and spent up to 20 seconds per SAT query. For *n* v2 prepared clauses it made *n* local SAT calls plus one global call. It published `complete.alethe` only after Carcara returns `valid`.

Controls removed the original assertion, reversed the conclusion of prepared step 4, and zeroed the weights of `lemma.0`. Carcara rejected each damaged case. A separate satisfiable source containing only `p` also exercises the trust boundary: given prepared units `p` and `¬p`, the driver refuses to justify the latter even though the proposed prepared CNF itself refutes. Jobs `497221`–`497223` record the main replay, controls and focused comparison.

To generate and check a proof, run the following command from the root of a Primo checkout in a SLURM allocation. Pass a new output directory. To check the published example independently, run Carcara against the original corpus file.

```sh
python3.11 scripts/qualification/source_prefix/complete_prepared_alethe.py \
  "$ORIGINAL" "$PRIMO" "$CADICAL" "$CARCARA" "$OUTPUT"
carcara check --allow-int-real-subtyping --expand-let-bindings \
  docs/examples/alethe/gasburner-prepared/complete.alethe \
  "$QF_LRA/sal/gasburner/gasburner-prop3-2.smt2"
```

{download}`Driver source for inspection <../../scripts/qualification/source_prefix/complete_prepared_alethe.py>`

### Recheck of all 113 previously open originals

Carcara checked complete proofs for **37 of the 113** inputs whose source-based Boolean abstraction stayed open in the earlier sweep. These were all 37 inputs in the group that produced a v2 prefix. Each proof was checked with ordinary resolution against the frozen SMT-LIB original. Removing its assertions caused Carcara to reject every one of the 37 proofs at the premise check.

| Benchmark group | Original files | Complete proofs | Stopped at v3 prefix |
|---|---:|---:|---:|
| `sal/gasburner` | 19 | 19 | 0 |
| `sal/tgc` | 18 | 18 | 0 |
| `sal/pursuit` | 20 | 0 | 20 |
| `spider_benchmarks` | 26 | 0 | 26 |
| `tta_startup` | 24 | 0 | 24 |
| `uart` | 6 | 0 | 6 |

The three earlier successes on indices 180, 184 and 185 reproduced byte for byte. The other **34** are additional checked originals. Together with the 282 disjoint successes of the original automatic sweep, this gives **319/395** frozen UNSAT originals with independently checked complete Alethe proofs across the two routes.

The remaining **76** stopped at prefix import, before the driver attempted any prepared-clause proof. Each v3 prefix contained between 2 and 111 `:define-real` records. For example, pursuit input 183 names two Real conditionals before referring to them in comparison atoms. Job `497228` produced no Carcara verdict for these 76 inputs. The following experiment revisits them.

SLURM array `497228` ran the unchanged prepared-clause driver from `2cf3e772` once per input. The manifest records the original path and hash, prefix version, outcome, proof hash and negative control. The archive uses four-digit frozen indices as filenames. To reproduce the array, set `PRIMO_CORPUS`, `PRIMO`, `CADICAL`, `CARCARA` and `PYTHON` (3.11 in the run) in the staged checkout and submit `scripts/qualification/source_prefix/recheck_open_prepared.sbatch`. {download}`Per-input results <../evidence/data/qflra-open-prepared.csv>` · {download}`All 37 checked proofs <../evidence/data/qflra-open-prepared.tar.xz>`

Source for inspection: {download}`SLURM array wrapper <../../scripts/qualification/source_prefix/recheck_open_prepared.sbatch>` · {download}`Per-input worker and assertion-removal control <../../scripts/qualification/source_prefix/recheck_open_prepared.py>`

### Prepared proofs with v3 Real definitions

The v3 prefix puts ordered `:define-real` records before its numbered Boolean bindings. The adapter checks the fresh Real declarations in the prepared SMT-LIB against these records. It uses each definition twice. A proof-local `define-fun` gives the name a meaning in the emitted arithmetic steps, and the term table uses the conditional's existing term ID wherever the name occurs. A definition consumes no SAT variable number. Duplicate names, shadowing of source names, and forward references fail import.

For example, pursuit input 200 defines `$primo_ite_1` as `ite(x_16 = 40, 0, $primo_ite_0)`. The final refutation uses `lemma.29`, which mentions this name. Swapping the two branches in its proof-local definition made Carcara reject the bridge between a native comparison and the source term at `primo!e2e!n73.0` (job `497536`).

The global SAT query still contains all prepared clauses and one numbered clause per native lemma. If a multiplier is zero, Primo emits a weighted sum, then a weakening and a reordering. The adapter matches all three steps against the prefix and assigns a clause number only to the last conclusion. An ordinary positive-weight lemma still occupies one step. On v3 inputs the adapter justifies each prepared clause **selected by the closing LRAT trace** from the original assertions. Unselected prepared clauses require no local SAT call and do not appear as premises. The v2 route continues to check every prepared clause.

When assigning DIMACS variables, `SourceClauses` represents a negation by reversing its child’s sign. Two negations therefore give the same signed variable as the underlying formula. Alethe reordering compares the literal syntax. When a generated Boolean rule yields, for example, `¬¬p ∨ q`, the adapter can use `not_not` to obtain `¬¬¬p ∨ p` and resolve the two to obtain `p ∨ q`. The later permutation then has exactly the literals its premise supplies. These are rules 5, 7 and 34 of the Alethe specification cited above. {download}`Import and clause selection <../../scripts/qualification/source_prefix/complete_prepared_alethe.py>` · {download}`Literal representation and proof rules <../../scripts/qualification/source_prefix/complete_source_clauses.py>`

Carcara checked **23 additional originals**, bringing complete Alethe coverage to **342/395**. All 37 previously accepted v2 proofs reproduced byte for byte. Across the 60 accepted proofs in this recheck, removing the original assertions caused 60 premise-check rejections.

| Previously blocked v3 family | Original files | Complete Alethe proofs | Open prepared clause |
|---|---:|---:|---:|
| SAL pursuit | 20 | 20 | 0 |
| SPIDER | 26 | 3 | 23 |
| TTA startup | 24 | 0 | 24 |
| UART | 6 | 0 | 6 |

On each of the **53 open originals**, CaDiCaL refuted the global prepared CNF with the native arithmetic lemmas. When the driver tried to justify a selected prepared clause from the original assertions and the current set of Boolean and arithmetic proof steps, the local propositional query returned SAT. For example, on SPIDER index 203 the first such clause was `prepared.928`, the disjunction of gate variables 403, 443 and 485. This identifies the missing source-to-prepared implication. A SAT result for that local query leaves the original SMT-LIB verdict UNSAT. The 53 stopped before Carcara received a full proof.

SLURM array `497538` ran all 113 inputs. The per-input CSV gives the first open clause and the SHA-256 of its local DIMACS query, or the proof digest and negative-control verdict for a success. The archive contains the 23 additional proofs, named by frozen index. Run the same SLURM wrapper as for the original 113-input recheck. The numbered local queries and their solver output are retained as `failed.cnf` and `failed.out` in the corresponding job result. {download}`Per-input results <../evidence/data/qflra-prepared-v3.csv>` · {download}`23 complete v3 proofs <../evidence/data/qflra-prepared-v3.tar.xz>`

### Comparing arithmetic terms that contain Real conditionals

The prepared-clause adapter now derives branch implications automatically. The qualification below first exercised this rule on the 53 originals whose selected clauses still lacked proofs. Its input is an order comparison or one of the two order comparisons that express a Real equality. It generates an implication for each distinct branch. A local LRAT trace selects the implications needed by a prepared clause, and Carcara checks the selected steps in the complete proof. If `I = ite(g, t, e)` occurs in a comparison `P(I)`, the equality `I = t` implies `P(I) = P(t)`. The original assertion and the prepared clause can then reason about the same branch even if they write the conditionals differently.

The driver takes four steps.

1. Choose an outermost Real conditional in a comparison. Open an Alethe subproof and assume it equals one of its branches.
2. Replace occurrences of that conditional in the arithmetic operands. At each changed operator, rule 24 (`cong`) lifts the child equalities to the parent. At the comparison it yields a Boolean equality. Rule 10 (`subproof`) discharges the assumption. The other conditionals stay intact during this substitution.
3. Put the resulting comparison on the work list. The term table shares repeated expressions, and each comparison is expanded once. Splitting several independent conditionals can still produce exponentially many comparison variants. The qualification driver retains its 100,000-node limit.
4. Use the guarded equalities `¬g ∨ (I = t)` and `g ∨ (I = e)` with the Boolean clauses to select the applicable implications. In the else branch, discharging the assumption `¬g` yields `¬¬g` in the clause. Explicit double-negation elimination gives the signed literal expected by a later reordering. The final Carcara check uses ordinary resolution on the original SMT-LIB file. {conditionalproofsource}`Conditional comparison implementation <scripts/qualification/source_prefix/conditional_comparisons.py>`

**Worked example.** The first outstanding input in the size-ordered frozen ledger was SPIDER index 203. Its global refutation uses prepared clause 928. In its proof, put `I = ite(x_13, x_25, ite(x_49 < 3, x_49, 3))`. Assuming `I = x_25`, congruence proves `(I ≤ x_24) = (x_25 ≤ x_24)`. The driver discharges that assumption at `primo!e2e!branch868_61`. Resolution step `prepared.928.r11940` uses that clause in the subproof for the previously open obligation. Replacing the branch assumption with the true but irrelevant `x_25 = x_25` made Carcara reject the congruence step (`497772`).

A small regression compares `ite(¬p, b, a) + 1 ≤ 1` with `ite(p, a, b) + 1 ≤ 1`. The source asserts the first and denies the second. The earlier adapter leaves a local clause open. Carcara checks the refutation with conditional comparison splitting enabled. Swapping the branches only in the first assertion makes the source satisfiable at `p = true, a = 2, b = 0`. Carcara rejects the unchanged proof on that source. {conditionalproofsource}`Reproducible regression and controls <tests/python/test_prepared_alethe.py>`

To regenerate one of these proofs in a SLURM allocation, use a fresh output directory and pass the same original to the checker.

```sh
python3.11 scripts/qualification/source_prefix/complete_prepared_alethe.py \
  "$ORIGINAL" "$PRIMO" "$CADICAL" "$CARCARA" "$OUTPUT"
carcara check --allow-int-real-subtyping --expand-let-bindings \
  "$OUTPUT/complete.alethe" "$ORIGINAL"
```

**Qualification.** Carcara accepted all 53 previously open originals: 23 SPIDER, 24 TTA startup and six UART. Each accepted proof uses at least one of the new conditional implications. Removing the original assertions caused all 53 to fail the premise check. The 52 successes in array `497774` and the remaining TTA proof in `497828` bring cumulative Alethe coverage to **395/395**. Index 385 reached the original 480-second worker limit. Formatting the common DIMACS body once for all its local SAT calls reduced generation and checking to 266 seconds with the same limits. The per-obligation unit clauses still follow that common body. Paired checks on indices 203 and 381 produced byte-identical proof files with both writers.

**Independent archive replay.** SLURM `497834` read the four published archives and checked each member against its original input. The manifest identifies the archive, member, source hash, proof hash and producer job for each of the 395 originals. The 53 new rows also identify the formerly open prepared clause and the number of branch implications used. {download}`All 395 proof locations and hashes <../evidence/data/qflra-alethe-originals.csv>` · {download}`53 conditional-comparison proofs <../evidence/data/qflra-conditional-comparisons.tar.xz>`

For a standalone replay, run the following command for each archive listed in the manifest, with a different output directory each time. The checker verifies the file hashes and runs Carcara against the original SMT-LIB file. The per-proof JSON records the resulting verdict.

```sh
python3.11 scripts/qualification/source_prefix/check_alethe_archive.py \
  "$QF_LRA" "$CARCARA" "$ARCHIVE" docs/evidence/data/qflra-alethe-originals.csv "$OUTPUT"
```

## Complete Alethe proofs on 15 frozen originals

Carcara checked refutations of the **original SMT-LIB assertions** on frozen ledger indices 0–14. All 15 proofs derive the empty clause and received `valid`. These files are hand-completed regression fixtures. Nine include the exact arithmetic step emitted by a fresh Primo export. The other six are independently written examples of the rules needed to close the original statement. These 15 inputs fall outside the 80-sidecar experiment below.

| Frozen indices | What the complete proof checks |
|---|---|
| 0–2, KeYmaera | Reflexivity, then two affine identities proved from opposite weak bounds and `la_disequality`. Input 2 also exercises SMT-LIB let expansion. |
| 3–4, KeYmaera | Eliminate a negated implication, project the needed equality from a conjunction, and derive the bound that contradicts the denied conclusion. |
| 5, `check/bignum_lra2.smt2` | Each of six disjunctions gives two possible values for a variable. Exact rational arithmetic proves its sign on each branch. Resolution joins the branches and contradicts the final bound. |
| 6–14, MetiTarski | Project facts from the original conjunction, apply Primo’s unchanged `la_generic` clause, and resolve to the empty clause. Additional arithmetic steps justify changes of expression and one-way implications. For example, inputs 12 and 13 derive an upper bound from a source equality. |

For a six-line example, input 6 asserts both `¬(0 ≤ x)` and `¬(x ≤ 0)` inside a larger conjunction. The proof extracts both facts and uses Primo’s clause `0 ≤ x ∨ x ≤ 0` with weights ½ and ½. Carcara checks the arithmetic and the closing resolution. {download}`Input 6 proof <../examples/alethe/frozen-e2e/0006.alethe>` · {download}`Six-disjunction proof <../examples/alethe/frozen-e2e/0005.alethe>` · {download}`Per-input paths, hashes and verdicts <../evidence/data/qflra-complete-alethe.csv>`

**Paired controls and checkers.** cvc5 answered `sat` after a necessary premise or equality was changed on each of the 15 inputs. Carcara rejected each original proof on its altered statement at the assumption check. On indices 6–14, doubling one emitted weight also caused nine arithmetic rejections. cvc5 1.3.4 generated Alethe proofs for all 15 unmodified originals. With the same parser options, Carcara reported `holey` on all 15.

The standalone uM v24 kernel also verified all 15 original statements via Primo’s source prefix. In a separate comparison restricted to the nine emitted arithmetic clauses, uM closed four originals directly. For the other five, the propositional abstraction remained satisfiable. Passing the additional order implications from the Alethe fixtures allowed uM to close all nine. For example, input 10 writes a product as `(* skoB (- 1))` where Primo emits `(* (- 1) skoB)`. A two-premise weighted implication connects the comparisons. On this route uM consumes numbered arithmetic clauses and constructs its own Boolean proof.

Replay one complete proof with Carcara revision `819f309` from the repository root, using the original relative path listed in the CSV.

```sh
carcara check --allow-int-real-subtyping --expand-let-bindings \
  docs/examples/alethe/frozen-e2e/0006.alethe \
  "$QF_LRA/meti-tarski/Chua/1/VC2/U/Chua-1-VC2-U-chunk-0156.smt2"
```

The two runners in `scripts/qualification/source_prefix/` reproduce the paired experiment in SLURM job `494959`. `check_complete_alethe.py` takes the corpus, Primo, Carcara, cvc5 and an output directory. `check_complete_alethe_um.py` takes the corpus, Primo, the uM build directory, CaDiCaL, the first runner’s output and a second output directory. The fixtures exercise the arithmetic, propositional, and resolution rules described in [the Alethe specification](https://alethe-proofs.github.io/specification.pdf).

## Independent Alethe checking on frozen inputs

**Carcara independently accepted all 80 sampled Primo arithmetic clauses exactly as emitted** at revision `819f309` with integer-to-Real subtyping enabled. It rejected every changed-weight control because the sum of the inequalities no longer gave a contradiction.

The frozen proof ledger records a separate Alethe sidecar for 80 of the 395 UNSAT inputs. We tested all 80 with [Carcara](https://github.com/ufmg-smite/carcara), an independent Alethe checker. Each sidecar is a collection of derived clauses. A complete Alethe proof must derive the empty clause from the original assertions. A producer can derive clauses directly from those assertions or reuse preprocessed clauses and justify how it obtained them.

For each sidecar we selected the first newly supplied `la_generic` step with at least two literals and a nonconstant inequality. To check the clause in isolation, the harness asserts the complement of each literal as a premise, inserts the original step unchanged, and resolves its clause against those premises to derive the empty clause. Auxiliary Real names stand for arbitrary reals in this test. Their relationship to the original input is a separate proof obligation. The sample contains one selected step per input and excludes seed lemmas.

| Input to Carcara | Earlier revision `5d817d8` | Development `819f309` | Development + subtyping | Development + subtyping and let expansion |
|---|---|---|---|---|
| Archived Primo sidecar against the original SMT-LIB file | 80 invalid | 80 invalid | 80 invalid | 80 invalid |
| Selected Primo step, exactly as emitted, against its own premises | 31 valid, 49 invalid | 35 valid, 45 invalid | 80 valid | 80 valid |
| Same step, all weights scaled to integer-valued Reals | 80 valid | 35 valid, 45 invalid | 80 valid | 80 valid |
| Same scaled step, one weight doubled (negative control) | 80 invalid | 80 invalid | 80 invalid | 80 invalid |
| cvc5 proof of the selected premises | 80 invalid | 80 holey | 80 holey | 80 holey |
| cvc5 proof of the original SMT-LIB file | 79 invalid, 1 timeout | 79 invalid, 1 timeout | 79 invalid, 1 timeout | 23 holey, 56 invalid, 1 timeout |

Both revisions report version 1.1.0. The first two columns use the default `carcara check PROOF PROBLEM`. The third enables the parser option `--allow-int-real-subtyping`, which allows integer terms in Real arithmetic. The fourth also enables `--expand-let-bindings` to compare how the checker matches cvc5 assumptions against the original assertions. Only `valid` counts as fully checked. A `holey` verdict means at least one step lacks a checked justification. A timeout in the cvc5 rows is a proof-generation timeout. cvc5 1.3.4 generated Alethe on both the isolated premises and the original SMT-LIB files. Each program invocation had a 30-second limit. The generated proof hashes matched across checker configurations wherever cvc5 finished.

The earlier checker stopped at the spelling of a fractional weight in 49 raw steps. Scaling cleared the denominators and made all 80 checkable on that revision. On the development revision, 45 steps hit a sort error with default parsing. Enabling subtyping let the checker reach the arithmetic rule on all 80. With that option, the first diagnostic on a whole sidecar was an undeclared auxiliary Real in 60 cases and a missing final empty clause in 20.

For cvc5, enabling let expansion allowed 23 original proofs to reach a `holey` verdict. In 56 others, Carcara recognized the Alethe rule `rare_rewrite` but could not find the named rewrite `ite-eq` needed by that step. One original timed out during generation. These counts describe the tested toolchain and options. The remaining 315 frozen UNSAT ledger rows have no separately recorded sidecar and are outside this comparison. The existing original-statement evidence for all 395 is the standalone uM kernel verdict.

The control changes just the arithmetic witness. In the archived pursuit example (input 193), the three exact weights are `1/3 1/3 1/3`. Multiplying all three by 3 preserves the contradiction. Doubling just the first weight after scaling prevents the variable terms from cancelling. The problem and all three proof files are small enough to replay directly from a Primo checkout.

```sh
cd docs/examples/alethe/frozen-pursuit
carcara check --allow-int-real-subtyping raw.alethe premises.smt2
carcara check --allow-int-real-subtyping scaled.alethe premises.smt2
carcara check --allow-int-real-subtyping corrupt.alethe premises.smt2
```

SLURM arrays `494621`, `494644`, `494666` and `494667` correspond to the four columns in order. The ledger identifies each source, sidecar, selected step, weight vector, parser options, external verdict and producer proof hash. {download}`Per-input results <../evidence/data/qflra-carcara-comparison.csv>` · {download}`Example problem <../examples/alethe/frozen-pursuit/premises.smt2>` · {download}`Original step with wrapper <../examples/alethe/frozen-pursuit/raw.alethe>` · {download}`Scaled weights <../examples/alethe/frozen-pursuit/scaled.alethe>` · {download}`Changed weight <../examples/alethe/frozen-pursuit/corrupt.alethe>`

For future proof-format changes, repeat the comparison on the same obligations with an independent producer, keep the exact emitted step and its changed-witness control, and publish the external checker's verdict for each. Test a new preprocessing or Boolean proof step on the original statement as soon as the producer can export a complete example. A valid isolated clause establishes arithmetic portability. Only a checked empty clause derived from the original assertions establishes end-to-end Alethe portability.

### Binding the generated Real ITE names

The original-source refinement producer now writes `original-fragment.alethe` beside the sidecar used by uM. Primo supplies each generated name as a proof-local, nullary `define-fun` with its exact if-then-else body. Earlier definitions are in scope for later ones. For instance, the pursuit input gives `$primo_ite_0` the value `(ite (= x_6 0.0) 40.0 x_6)`. The adapter rejects name collisions with the input, duplicate definitions and references to a generated name before its definition. It spells integral Real constants with a decimal point so both branches of a Real ITE have the intended sort. It then copies the clause stream byte for byte. The original SMT-LIB file supplies the assertions to both checkers.

To regenerate the fragment from an archived refinement directory, use the row's `sidecar_file` from the frozen ledger as `$sidecar`. Use a separate output file.

```sh
python3 scripts/qualification/source_prefix/alethe_definitions.py \
  "$original" "$run/defs" "$run/$sidecar" > original-fragment.alethe
carcara check --allow-int-real-subtyping original-fragment.alethe "$original"
```

On the same 80 inputs, Carcara `819f309` previously stopped at an undeclared name in 60 cases. With the definitions it reached the missing final empty clause in **all 80** (SLURM `494924`). Across the cohort, 63 inputs supplied a total of 2,703 definitions. The other 17 produced byte-identical fragments. This establishes that the names resolve on the original statements. The exported clauses still need a refutation deriving the empty clause. {download}`Per-input before/after diagnostics and hashes <../evidence/data/qflra-alethe-definitions.csv>`

A small complete proof checks the binding itself. Its two original assertions give opposite polarities to a comparison containing a nested ITE. The proof names that ITE, refers to it in both assumptions and resolves them. Carcara returned `valid` for the supplied definitions, rejected a missing name, and rejected swapped branches when the assumption no longer matched the source (SLURM `494944`). A fresh refinement of pursuit input 193 also passed the uM kernel and produced the same fragment bytes as the archive conversion (SLURM `494946`).

## From Primo to the uM kernel

The experimental integer route consumes an SMT-LIB statement and Alethe derivations of the retained theory clauses. Initially the statement is the exported CNF. The challenge builder records the prepared assertions. The reader validates all integer derivations, and the prover constructs the clause theorems used by direct LRAT replay. The uM prover runs CaDiCaL on its exact abstraction and consumes its supported textual LRAT directly. The resulting uM proof must pass `check-solution` with `challenge proven`. Each theory fragment must conclude its advertised clause with any local assumptions discharged or represented as guards. The fragments alone leave the propositional UNSAT claim open.

A complete Alethe refutation remains an optional interchange target for consumers such as Carcara. Only that target needs to elaborate the final LRAT into Alethe resolution. The examples below explore this optional translation. On the uM route the replay owns the DIMACS mapping and trace together. Its initial clause IDs must refer to the exact input or derived uM theorems with matching atoms and signs. The [source-prefix route](#replaying-a-source-prefix) supplies input theorems from an original QF_LRA challenge for a first fragment. The implemented integer subset is described below. [uM arithmetic replay](https://git.olsak.net/mirek/Micromath/src/commit/e43fd815e257b2405b234774fa4fa02ae89c8d3d/smt/LRA.md)

cvc5 exposes both approaches. In its CaDiCaL proof tracer, clause IDs and antecedents from callbacks are used to reconstruct internal chain-resolution proof nodes when a SAT proof is requested. Its default propositional proof mode is `proof`. The alternative `--prop-proof-mode=sat-external-prove` leaves a step for an external prover, with an option to minimize the emitted DIMACS. This is a precedent for separating the SAT obligation. In Primo’s uM route the LRAT replay actually discharges it. [cvc5 proof tracer](https://github.com/cvc5/cvc5/blob/bb9d18dd6e77a336ec16aec01356b5559db75466/src/prop/cadical/proof_tracer.cpp) · [cvc5 proof options](https://github.com/cvc5/cvc5/blob/bb9d18dd6e77a336ec16aec01356b5559db75466/src/options/proof_options.toml)

## What must cross the format boundary?

“Checked” below means that Carcara accepted the particular hand-written example linked on this page. The other mappings are design obligations. The last section describes the subsequent experimental QF_LIA implementation.

| Current artifact or replay operation | Alethe representation and remaining work | Evidence |
| --- | --- | --- |
| Version, logic, typed signature, quoted names | Select the reader by version. Write the logic, uninterpreted sorts and function declarations or arithmetic and Boolean constants in the SMT-LIB problem. Preserve distinct sorts and symbol identity. For experimental sort erasure, use the exported signature and record the choice as provenance. | Bool and Int constants exercised. Full signature round-trip open. |
| Input CNF, including Tseitin clauses, Boolean argument proxies and lowered equality or ite definitions | Assert each exported clause, with a matching top-level proof assumption. For multiple literals use an SMT-LIB disjunction and Alethe’s `or` rule to obtain a clause. A singleton is an asserted literal. An empty clause becomes an assertion of `false`, from which the empty clause must be derived. An empty CNF contributes zero assumptions. | Nonempty clauses and units checked. Test false, Boolean constants, duplicates, tautologies and auxiliary-name collisions. |
| Retained theory conflicts and propagation reasons | Derive the clause of the **complements** of the signed premises. Complementing a negative premise yields its positive atom. Only input assertions may be introduced as top-level assumptions. A theory clause must have its own justification. | Polarity exercised in the integer example. |
| v1 ground UF conflicts | Reconstruct the equality explanation and emit reflexivity, symmetry, transitivity, congruence and Boolean reasoning as needed. The v1 list contains the inconsistent facts, without equality paths. Cover predicates, Boolean arguments and Boolean equality as well as object-valued functions. | Rules available. The object-equality export below covers nested object functions, equality paths and nullary Boolean auxiliaries. The v56 typed route also checks predicate congruence over object arguments. The v57 source route checks Boolean arguments using equivalence clauses and congruence. |
| v2 real inequalities and exact Farkas weights | Use `la_generic` on the complement clause with exact coefficient arguments aligned to its literal order. Preserve strictness when the weighted bound is zero. Omit unused zero-weight entries from the arithmetic step and weaken back to the full retained clause if necessary. | The real writer and reader below cover signed strict bounds, fractional weights and weakening. |
| v3 named integer premises, cuts and final contradiction | Give each derived inequality a step ID. For a cut with divisor *d*, prove the implication from the referenced rows by weighting the negation of the rounded conclusion by *d*. Integer strengthening closes the gap. Resolve the implication with the available rows, respecting their scope; discharge local assumptions to obtain the conflict clause if using a subproof. Preserve sharing of prior steps. | Three-cut parity example checked. The experimental exporter and reader below implement this conversion. Broader qualification is tracked separately. |
| none, CORE, MUS and coefficient minimization | Emit proofs for the selected lemmas and their actual weights. Activation variables and optimization queries are private. The UNSAT proof need not establish subset minimality. | Same selection can feed both outputs. |
| Propositional UNSAT, including Boolean-only cases | Generate a trace for the exact Boolean abstraction of the exported clauses and proved theory lemmas. Replay LRAT directly in uM. For optional complete Alethe output, translate supported additions into resolution steps. Require a final empty clause. | Actual three-addition trace translated by hand and checked below. Automatic generation of a complete Alethe SAT suffix remains open. |
| Upstream hybrid LIA splits (integration work) | Bind each new SAT atom to the ground integer comparison when it is created. Resolve on that comparison or discharge the branch assumption. A learned failed-choice clause requires a derivation. | Parity proof uses a comparison absent from the input. The late-split fixture generates two new comparisons and a failed choice. Its two retained clauses close the prepared challenge in uM. |

The existing formats also leave source preprocessing, clausification and the optional sort-erasure transformation uncertified. Proving the original SMT-LIB assertions UNSAT would require a separate connection to those assertions. Keep that claim separate from verifying the exported CNF. The three format contracts give the supported input fragments and the single-query restrictions. [UF v1](../reference/qf-uf-conflicts.md) · [LRA v2](../reference/qf-lra-certificates.md) · [LIA v3](../reference/qf-lia-certificates.md)

For a v3 cut, write the weighted premise sum as $d S \le B$, where $S$ has integer coefficients after exact division. Negating the conclusion gives $S \ge \lfloor B/d\rfloor+1$. Multiplication by $d>0$ contradicts the premise sum because $d(\lfloor B/d\rfloor+1)>B$, including for negative $B$. The final v3 `contradiction` may reference any available row of the form $0\le b$ with $b<0$, including an original premise. Close that row by arithmetic and derive the empty clause in its scope. The hand-written parity example combines the last sum and contradiction into one arithmetic lemma.

## Optional complete Alethe output from LRAT

Use a fresh propositional solve after lemma selection, as in the uM replay route. Two maps belong to this replay and must agree with the exact DIMACS passed to CaDiCaL. Each DIMACS variable maps to a signed SMT atom or declared Boolean auxiliary. Each initial DIMACS clause ID maps to an Alethe clause already justified by an input assertion or a theory derivation. If the abstraction emits dedicated units for SMT `true` and `false`, justify their IDs by Alethe’s truth and falsity rules. Preserve duplicate clause IDs even if they reuse one proof. A trace from the main SMT search can have different clauses, atoms and numbering.

For a reverse unit propagation (RUP) addition of clause *C*, assume the complements of its literals and replay the ordered hints to a conflict. Walk the needed propagation reasons backwards from that conflict, resolving away propagated literals. The resulting subclause can be weakened to *C*. Handle duplicate literals and ordering explicitly where the checker needs contraction or reordering. Keep a reason for every unit used, including previously derived global units. If the complements already clash because *C* contains opposite literals, derive the tautological clause by excluded middle and weakening. If opposite globally derived units already exist, resolve them directly to finish. A deletion retires a trace ID for future replay; it adds no Alethe inference. Validate the trace references and emit step IDs in dependency order. A translator can stream the output while retaining the active clause and reason tables; peak memory and proof expansion need measurement.

This targets the text LRAT subset uM already accepts. Its reader rejects negative RAT hints and fresh SAT extension variables. Its CaDiCaL invocation includes `--lrat --no-binary --no-factor`. General RAT steps certify redundancy and can add clauses that do not follow from the previous clauses by resolution. A translator must reject an unsupported trace or regenerate it under a supported configuration. A fresh SMT comparison already mapped before the replay is an ordinary input atom of that replay.

### Checked Boolean example

DIMACS variables 1 and 2 denote *p* and *q*. The four initial clauses contain all four sign combinations. CaDiCaL produced these additions:

```text
5 1 0 1 3 0
6 2 0 5 2 0
7 0 5 6 4 0
```

Resolving clauses 1 and 3 on *q* yields unit *p* (ID 5). Resolving 5 and 2 on *p* yields *q* (ID 6). For ID 7, resolve 5 with 4 to get ¬*q*, then resolve with 6 to obtain the empty clause. This last addition illustrates why copying the LRAT hint list as the premises of an Alethe resolution step is insufficient: the translator must recover pivots and a valid resolution order.

The trace was generated with CaDiCaL checkout `7b99c07f`. Carcara 1.1.0 (`5d817d8`) reported `valid` on the hand translation and on the earlier parity proof, with default checking and no bypass flags. The files are small enough to inspect directly. {download}`DIMACS <../examples/alethe/square.cnf>` · {download}`LRAT <../examples/alethe/square.lrat>` · {download}`Boolean problem <../examples/alethe/square.smt2>` · {download}`Boolean proof <../examples/alethe/square.smt2.alethe>` · {download}`Integer problem <../examples/alethe/parity.smt2>` · {download}`Integer proof <../examples/alethe/parity.smt2.alethe>`.

```sh
cd docs/examples/alethe
cadical -q -n --lrat --no-binary --no-factor square.cnf regenerated.lrat
carcara check square.smt2.alethe square.smt2
carcara check parity.smt2.alethe parity.smt2
```

## Designing for source preprocessing

Keep a stable proof reference for each CNF clause entering the Boolean refutation. The prepared route references assumptions of the exported statement. The [source-prefix route](#replaying-a-source-prefix) reconstructs selected input clauses from the original assertions. This lets the SAT suffix use the same interface in both cases. Plan for source assertion IDs, typed before/after terms, dependencies on equalities or other assertions, and the definitions and scopes of fresh names. Record these when the transformation runs if they cannot be recovered afterwards. The provenance can be kept as IDs and reconstructed on demand.

The table records the initial design. The sections below describe the QF_LRA cases implemented through v17.

| Transformation | Obligation from the original assertions | Candidate Alethe/uM route to qualify |
|---|---|---|
| Boolean rewriting and clausification | Derive the clauses used by SAT, including the root clause. | Connective-specific rules such as `and`, `or`, `equiv_pos1`, and resolution. Lift a proved subterm equality through its enclosing term with `cong` and compose rewrites with `trans`. |
| Substitution using an asserted or learned equality | Retain a proof of the equality and use it in the affected assertions. | Congruence and equality reasoning. A contextual rewrite needs its premise in scope. |
| Tseitin names, Boolean proxies, and term-valued ite lowering | Give each fresh name a scoped definition or expand it to its defining term. Justify every defining clause used. | For a fresh name standing for `ite(c,s,t)`, recover the two guarded equalities from the conditional’s semantics. Boolean ITE clause rules alone do not prove these equalities at an arbitrary result sort. Test freshness and typing in both consumers. |
| Theory simplification, early contradiction and equisatisfiable transformations | Provide a checked rewrite, consequence, or extension argument appropriate to the pass. A preprocessor that returns false must derive false from the source. | Qualify arithmetic normalization and integer lowering per operation. Experimental sort erasure needs its own signature-change argument or a source-proof mode that preserves sorts. |

cvc5 provides an architectural precedent. Its preprocessing passes track reasons for replacements and additional formulas, and a lazy proof generator assembles the needed derivations. The Alethe specification supplies congruence, transitivity, connective-specific clausification and rules for reasoning under contexts. Coverage still needs checking per rule and consumer. In cvc5’s published 1.4.2 Alethe example, the step rewriting `ite(d,c,false)` to `and(d,c)` is printed as a `hole`, while the subsequent congruence, transitivity and resolution steps are explicit. For Primo, that rewrite needs an explicit derivation acceptable to uM. [Barbosa et al., §5.1](https://gereon-kremer.de/static/2022-ijcar-cvc5-proofs.pdf#page=11) · [cvc5 Alethe example](https://cvc5.github.io/docs/cvc5-1.4.2/proofs/output_alethe.html) · [Alethe specification](https://alethe-proofs.github.io/specification.pdf)

## Acceptance checklist for an exporter

- [ ] Rebuild clauses and signs from the frozen exported statement and retained lemmas; test empty input clauses, reordered and duplicate literals and nontrivial theory-atom bindings.
- [ ] For optional complete Alethe output, translate a real RUP trace automatically, exercise deletions, unit dependencies and weakening, and reject stale IDs, malformed hints and unsupported additions.
- [x] Verify a mixed proof where LRAT references a derived UF, LRA or LIA clause by its DIMACS ID, for each implemented fragment. Require uM’s kernel verdict. For the optional complete Alethe file also require Carcara’s fully checked verdict without allowed-rule overrides or holes.
- [x] Exercise a solver-generated post-clausification split, a failed choice and both polarities in a globally UNSAT instance.
- [x] Translate a retained integer theory clause from Alethe into uM and close the Boolean refutation through direct LRAT replay. Require a matching challenge and the kernel verdict `challenge proven`. Include a Boolean-only case with zero theory lemmas.
- [x] Check the [Real equality fixture](#replaying-a-source-prefix) against the original source with the SAT input IDs and literal signs preserved. The uM prover projects each requested order bound from the source equality and checks the negative unit against the source.
- [x] Compare output size, peak memory and checking time against v3 on the same core and statement for the five QF_LIA baseline inputs.

## Sources and implementation status

The LRAT paper defines ordered hints and the distinction between RUP and RAT. [Cruz-Filipe et al., *Efficient Certified RAT Verification*](https://arxiv.org/abs/1612.02353)

The proposed Alethe rules come from the specification (rules 6–13, 24–28 and 32–34). The format paper explains its clausal proof structure and variable proof granularity. The Boolean translation above is a worked feasibility example. The existing conflict formats remain the baseline for comparison. [Alethe specification](https://alethe-proofs.github.io/specification.pdf) · [Schurr et al., Alethe](https://arxiv.org/abs/2107.02354) · [Carcara checking outcomes](https://ufmg-smite.github.io/carcara/checking.html) · [uM replay contract](https://git.olsak.net/mirek/Micromath/src/commit/e43fd815e257b2405b234774fa4fa02ae89c8d3d/smt/README.md)

## Experimental integer theory export and replay

On the certificate branch, `--export-alethe-fragment FILE` selects the single-query
QF_LIA route. The prepared SMT-LIB statement records each asserted clause in
order, with a zero-based `input.N` comment. The `:primo-input-refs` metadata request makes the downstream challenge builder register the asserted expression under `prepared-clause.N` in the challenge namespace. The SAT replay assigns its own clause IDs. A preprocessing contradiction
can therefore yield a challenge consisting of a false assertion. The sibling
`FILE.alethe` contains one top-level `lemma.N` for each selected conflict, in
selection order. Zero selected theory lemmas produce an empty sidecar.
Use `--export-cnf-reduction` to choose `none`, `core` or `mus`.

The [conflict collector](https://github.com/MikolasJanota/primo/blob/docs/qf-uf-conflict-format/src/smt/cnf_export.cpp) in `CnfConflictCollector::reconstruct_lia` passes the verified integer witness
and its original signed premises to the selected writer.
The [Alethe writer](https://github.com/MikolasJanota/primo/blob/docs/qf-uf-conflict-format/src/smt/alethe_lemma.cpp) replays the cuts in dependency order and retains the
printed rows for the current lemma. For a cut with divisor *d*, its
`la_generic` implication lists the complements of the contributing rows
followed by the rounded inequality. Its weights are the positive source
multipliers followed by *d*, each written as a Real decimal such as `2.0`. Integer strengthening of the negated conclusion
establishes the implication. Resolution with the referenced units produces
the new row. For example, from $2x+2y\le3$, divisor 2 gives $x+y\le1$.
Negating that conclusion gives $x+y\ge2$. Multiplying by 2 gives $2x+2y\ge4$, which contradicts the premise.

An anchor delimits the local assumptions. Another arithmetic step contradicts
the final impossible row, and resolution yields the empty clause. The
`subproof` step discharges each assumption in order and includes a trailing
`false`. A `false` step and, for negated assumptions, `not_not` steps let the
last resolution produce precisely the complemented premises. The writer
uses rules 4, 5, 7, 10 and 11 of the [Alethe specification](https://alethe-proofs.github.io/specification.pdf).
The temporary clause and proof spools live until publication at the end of
the UNSAT query. Reconstruction limits apply to both export formats.

From Primo's root, with the downstream checker built and `cadical` on PATH:

```sh
um=contrib/src/micromath-primo-memory
build/primo --quiet --export-alethe-fragment prepared.smt2 --export-cnf-reduction core \
  docs/examples/alethe/parity.smt2
"$um/build-axioms" --fragment finitary axioms.umd
"$um/smt/build-lia-challenge" axioms.umd prepared.smt2 challenge.umd
"$um/smt/prove-lia" challenge.umd prepared.smt2.alethe solution.ump --alethe
"$um/check-solution" challenge.umd solution.ump
```

The [downstream reader](https://github.com/MikolasJanota/primo/tree/docs/qf-uf-conflict-format/contrib/patches/micromath/alethe-lia-v10) accepts this canonical naming and step order. It
compares signed literals and local references structurally, reconstructs the
weighted cuts with uM's existing integer normalizer, and compares each claimed
rounded row with the recomputed polynomial. It translates each closed lemma
to a `LiaConflict`. The propositional prover reconstructs its source clause
theorems from the challenge, assigns SAT numbers and initial clause IDs,
proves the theory conflicts selected by its LRAT dependency scan, and passes
the resulting theorem handles to direct LRAT replay. The kernel verdict
applies to the exported statement. Derivations connecting its assertions to
the original source remain open.

### Paired LIA replay

On 3 December 2026 both readers proved all five prepared challenges at Primo
`5cc1c68f` and uM `6c421fa0`. The two medium ring inputs each had 180
prepared clauses and 1,567 retained lemmas. For the exponents 10 and 14,
respectively, Alethe sidecars were 16.69 and 17.01 MB. The complete v3 files
were 2.42 and 2.46 MB. The Alethe prover peaked at 437.5 MiB on both inputs,
compared with 71.75 MiB for v3. Prover times were 13.46 and 13.85 seconds
with Alethe and 11.84 and 12.24 seconds with v3. Both routes generated the
same proof byte count per case. These are single-run stage measurements on
two previously verified inputs under the 5 GiB per-process address limit.

Carcara accepted the completed parity proof. uM rejected independently
corrupted weights, references and signs. Removing one retained branching
lemma made the abstraction SAT. The Boolean-only proof used zero lemmas.
On 1,000 generated inputs, 591 UNSAT challenges passed kernel replay and
409 SAT answers agreed with Z3. The [qualification record](../evidence/alethe-lia-baseline.json)
gives the input and binary hashes, ordered-clause checks, per-stage measurements,
fuzz seeds and SLURM jobs.

## Generated integer split atoms

The integrality branch uses ordinary splitting on demand as described in
the [hybrid integer branching design](lia-hybrid-branching.md). At the creation
of a comparison, the component solver copies the term ID and signed SAT
literal from the clausifier into the certificate collector. The binding
remains available to retained-lemma reconstruction after the SAT session.
A temporary choice lives in the SAT assumption stack. Failed-choice blocking
clauses follow from the permanent input and theory clauses, so the final LRAT
run can rediscover them without adding a choice to the SMT-LIB statement.

The [late-split fixture](../examples/alethe/late-split.smt2) bounds an integer
$y$ by $1\le 3y\le2$. A separate half-integral lower bound on $x$ exercises
failed-choice recovery before the global contradiction. With private branch
factor, patching and Gomory cuts set to zero, cube search off, and integer
bound rounding and primitive rows disabled, both polarities of the generated
comparison $y\le0$ occur in the retained clauses. The source reference for
each of the four original assertions remains available in the challenge.

SLURM job 486550 verified the late-split regression and both medium rings
after the upstream merge. It retained 2,223 and 2,377 theory clauses on
the exponent-10 and exponent-14 cases respectively. Each pair matched
before kernel replay. The [integration record](../evidence/alethe-integer-splits.json)
includes stage measurements, the split options, the independent fuzz array,
and the full check and sanitizer jobs.

## Real weighted clauses

Alethe rule 11 takes one Real multiplier per literal. The QF_LRA
reconstruction already returns a verified vector of exact, nonnegative
rational weights for the selected signed facts. The writer must negate each
fact, retain its index, and place the positive-weight literals in one
`la_generic` step. A zero-weight strict premise cannot supply strictness to
the sum. Omit those unused premises from the arithmetic proof. Rule 33
can append their complements and rule 34 can recover the original literal
order. For each lemma this takes linear passes over its facts and temporary
space proportional to their printed size. These operations apply to affine
Real inequalities. Equality atoms are lowered before reconstruction.

The downstream reader must check the step names, the single backward
reference on each structural step, the literal prefix for weakening,
and the permutation with multiplicities for reordering. Preserve all final
signed literals in the theorem guard while summing only the nonzero
contributors. Require complete variable cancellation and either a positive
constant or strictness with zero constant. Test strict zero bounds, exact
fractional weights, unused strict premises, and malformed weights or
references. The integer strengthening part of rule 11 applies only on the
integer route. [Alethe specification, rules 11, 33 and 34](https://alethe-proofs.github.io/specification.pdf)

For real arithmetic the export accepts QF_LRA and affine Real inequalities.
The real reader keeps the parsed file in memory and checks
one clause at a time. When weakening is present, it matches literal
occurrences before reconstructing weights in the final order. This match
can require quadratic time in the width of that clause.

```sh
build/primo --quiet --preprocessing-mode=off --export-cnf-reduction core --export-alethe-fragment statement docs/examples/alethe/real-strict.smt2
"$um/build-axioms" --fragment finitary axioms.umd
"$um/smt/build-lra-challenge" axioms.umd statement challenge.umd
"$um/smt/prove-lra" challenge.umd statement.alethe solution.ump --alethe
"$um/check-solution" challenge.umd solution.ump
```

## Ground object equalities

Use the proof-path construction in Primo's [EUF design](../implementation/euf.md)
with Alethe rules 22–24 and 112. For each selected lemma, keep a forest of
equalities on its ground subterms. Each directed edge has a unit proof in
the current assumption scope. Connect asserted positive equations first.
For two applications with the same symbol and equal corresponding arguments,
recover the ordered argument paths and use congruence to connect their
results. A reverse edge needs symmetry. A longer path needs transitivity.
When a negative equality's endpoints become connected, resolve it against
the path proof. Discharge every fact and simplify the resulting clause to its
exact signed literals. The simple closure scans pairs again after successful
merges and adds at most one forest edge per merge. It targets the native
uM object-function fragment, with Boolean auxiliaries in the prepared CNF.
Test nested congruence, symmetry, shared arguments, transitivity, signed
conclusions and failure on a changed reference. The reader must validate
the proof in its scope before passing the conflict to the native uM prover.


For QF_UF, `CnfConflictCollector` replays each selected numeric clause on
the ground equality forest. `EqualityProof` owns the union-find and proof
edges for that clause. Each search starts with a fresh forest.
The prepared signature may contain nullary Booleans and object functions
over a single object sort.
In the following commands, `statement` is the output of
`primo --export-alethe-fragment statement --export-cnf-reduction core source.smt2`
and `um` names the recovered v12 checkout.

```sh
"$um/smt/translate-alethe-uf" statement statement.alethe checked.primo
"$um/build-axioms" --fragment equality axioms.umd
"$um/smt/build-challenge" axioms.umd checked.primo challenge.umd
"$um/smt/prove-cnf" checked.primo boolean.cnf boolean.lrat --cadical cadical
"$um/smt/prove-lrat" challenge.umd checked.primo boolean.lrat solution.ump
"$um/check-solution" challenge.umd solution.ump
```

The Python reader checks every equality inference, all references, and the
scope and signs of the final conclusion. It passes the exact ordered input
clauses and conflicting facts to native uM, which checks every conflict by congruence, then constructs kernel theorems for the
clauses used by the direct LRAT trace. Input ordinal
`N` maps to the native symbol `cl(N+1)`. The original source-to-CNF
derivation remains open. See the [v12 recovery and handoff](https://github.com/MikolasJanota/primo/tree/integration/alethe-real-uf/contrib/patches/micromath/alethe-real-uf-v12).

### Prepared EUF replay without a version-1 file

Follow the {download}`v40 recovery instructions <../../contrib/patches/micromath/uf-alethe-v40/README.md>`
and set `um` to that built checkout. Start from the same prepared statement
and its Alethe theory lemmas. Use a fresh directory for these outputs.

```sh
"$um/build-axioms" --fragment equality axioms.umd
"$um/smt/build-challenge" axioms.umd statement challenge.umd --prepared
"$um/smt/translate-alethe-uf" statement statement.alethe solution.ump --replay challenge.umd --cadical cadical
```

The challenge builder reads only the prepared declarations and assertions.
The Python reader checks each scoped equality derivation and writes the
signed Alethe conclusions to a temporary file. The native tools `prove-cnf` and
`prove-lrat` read those clauses on standard input. Each builds its own `Primo` term table and
checks the complementary facts by congruence closure. Only the prepared
assertions define the challenge. The reader publishes the solution only when
`check-solution` returns success and prints exactly `challenge proven`.

This removes the intermediate `.primo` file. The sidecar omits the Boolean
refutation, so the driver still calls CaDiCaL and replays LRAT. The kernel
is unchanged. This path does not certify preprocessing or clausification
of the original SMT-LIB assertions.

### Complete Alethe for a prepared EUF statement

Use the {download}`v41 queue <../../contrib/patches/micromath/uf-complete-v41/README.md>`
and set `um` to the built checkout. From the Primo root with CaDiCaL and
Carcara on PATH, run the following in a fresh output directory by setting
`out` to its absolute path. Set `primo` to the solver executable.

```sh
"$primo" --quiet --preprocessing-mode=off --export-alethe-fragment "$out/statement" docs/examples/alethe/uf-equality.smt2
python3 scripts/complete_uf_alethe.py "$out/statement" "$out/statement.alethe" "$out/full.alethe"
"$um/build-axioms" --fragment equality "$out/ax"
"$um/smt/build-challenge" "$out/ax" "$out/statement" "$out/challenge" --prepared
"$um/smt/translate-alethe-uf" "$out/statement" "$out/full.alethe" "$out/proof.ump" --complete --replay "$out/challenge"
```

The {download}`Python producer <../../scripts/complete_uf_alethe.py>` closes the clause set with CaDiCaL. Following the
[LRAT design](#optional-complete-alethe-output-from-lrat), it traverses
unit reasons backwards from each conflict, keeping only pivots still
present. It emits binary resolutions and can reuse a stronger subclause.
The output replaces its destination only after Carcara reports `valid`.
RAT additions, extension variables and constants inside disjunctions are
outside this subset. An assertion of `false` has a separate closing rule.

The {download}`complete uM reader <../../contrib/patches/micromath/uf-complete-v41/0002-Check-complete-prepared-EUF-Alethe-proofs-without-SA.patch>` checks the ordered assertion list, disjunction
expansions, scoped equality lemmas and every named binary resolution.
It requires a unique signed pivot, the ordered residual with duplicates
removed, and a final empty clause. It converts each ordinary resolution to two private LRAT hints for
`prove-lrat`. For an empty input clause the reader checks the false rule
and closing resolution against the first false assertion. That assertion
already closes the native proof, so the hint file stays empty.
Replay needs neither CaDiCaL nor an external
trace. The prepared statement is still the trust boundary. This does
not prove the original preprocessing or clausification.

### Original EUF assertions with conjunctions

The {download}`v42 queue <../../contrib/patches/micromath/uf-source-v42/README.md>`
adds a restricted source mode. Use its rebuilt tools for both commands
that read the original statement. Set `um`, `out` and `primo` as above.

```sh
src=docs/examples/alethe/uf-source/nested.smt2
"$primo" --quiet --preprocessing-mode=off --export-alethe-fragment "$out/prepared" "$src"
python3 scripts/complete_uf_alethe.py "$src" "$out/prepared.alethe" "$out/source.alethe" --source
"$um/build-axioms" --fragment equality "$out/ax"
"$um/smt/build-challenge" "$out/ax" "$src" "$out/source.ch" --source
"$um/smt/translate-alethe-uf" "$src" "$out/source.alethe" "$out/source.ump" --source --complete --replay "$out/source.ch"
```

In this {download}`example <../examples/alethe/uf-source/nested.smt2>`,
one assertion groups three clauses. The
{download}`complete proof <../examples/alethe/uf-source/nested.alethe>`
projects the disjunction at index 0 and the two disequalities under
index 1. Two congruence lemmas rule out the alternatives. The producer
uses the fragment for its lemmas and constructs Boolean premises directly
from the source. Carcara checks the result against the original file.

In the {download}`uM source reader <../../contrib/patches/micromath/uf-source-v42/0003-Derive-EUF-clauses-from-original-assertion-conjuncti.patch>`,
`source_tree` assigns a named root to each original assertion.
It preserves each nested conjunction as a balanced tree. The Python
reader checks the exact parent, child and zero-based index of every
`and` step. Independently, `project` in `smt/prove-lrat.c` descends the
challenge definitions with `meet_descend_both`. It retains each leaf
theorem under the original guard, the conjunction of all source assertions,
for SAT import. The unchanged kernel checks the negation of that guard
in the encoded challenge. We trust the challenge builder to translate the
SMT-LIB input faithfully.

Use one QF_UF query with declarations before assertions and at most
one object sort, declared first if present. Use binary ground object
equalities and nullary Boolean variables. Both `and` and `or` require
at least two operands. Source assertions can
be signed literals, flat disjunctions of literals, `false` or nested
conjunctions of these forms. The producer needs enough matching theory
lemmas to close this source abstraction. Version 42 does not derive general
Tseitin clauses, expand definitions, lower ITEs, or certify preprocessing.

### Boolean gates in original EUF assertions

Use the {download}`v43 queue <../../contrib/patches/micromath/uf-gates-v43/README.md>`
with the same commands and set `src=docs/examples/alethe/uf-gates/mixed.smt2`.
In the {download}`input <../examples/alethe/uf-gates/mixed.smt2>`,
`p` and `(xor p q)` force `q` false. The implication therefore requires
the true branch of the Boolean conditional. This forces `a = b`,
contradicting the disequality of their images under `f`.
In the {download}`proof <../examples/alethe/uf-gates/mixed.alethe>`,
step `g14` contains `(not (not q))`. Steps `g14.nn1` and `g14.nn1.r`
justify replacing that literal by `q` before propositional replay.

The v42 signature and projection restrictions still apply. At a literal
position v43 also admits a signed gate. Gates take signed literals as
operands, so they can nest. The supported gates are binary `and`, `or`,
`=>`, `xor` and ternary Boolean `ite`. Projected conjunctions and top-level
clause disjunctions still accept more than two operands. Use at most
one explicit `not` per literal. Embedded constants, Boolean equality,
object-valued conditionals, definitions and preprocessing remain outside
this fragment. Missing theory lemmas can still prevent closure.

The design follows {download}`Replay::boolean <../../src/smt/alethe_replay.cpp>`.
The producer’s {download}`gate_rows <../../scripts/complete_uf_alethe.py>` visits operands first
and emits one set of Tseitin clauses per distinct gate spelling.
Each formula itself names its SAT variable in the proof. The uM reader
reconstructs every signed row, including unused rows, and checks the
references for double-negation elimination. Its private stream contains
gate rows followed by EUF clauses. The native reader obtains projected
inputs directly from the original statement. SAT numbering places
those inputs first, then the gate rows and finally the EUF conflicts.

The trusted challenge builder translates the original formulas without
reading the proof. It expands XOR to a disjunction conjoined with the
negation of the corresponding conjunction. It expands a conditional to
the disjunction of its two guarded branches. During replay the native
`Primo` structure owns the array of `PrimoGate` descriptors until
`primo_free`. Operands refer to atoms or earlier gates. For each needed
gate row, {download}`prove_gate in the uM patch <../../contrib/patches/micromath/uf-gates-v43/0004-Prove-signed-Boolean-gate-clauses-during-original-EU.patch>`
uses `boolean_tautology`
to prove the clause with the operand atoms treated as opaque. Only
then can the SAT replay import it as a global fact. The number of rows
is linear in distinct gates. Repeated printing of subterms and linear
descriptor searches can be quadratic in their respective inputs.

### Boolean equality and constants in EUF source proofs

Use the {download}`v44 queue <../../contrib/patches/micromath/uf-boolean-v44/README.md>`
with the original-source commands above. Set
`src=docs/examples/alethe/uf-boolean/equivalence.smt2`.
In this {download}`example <../examples/alethe/uf-boolean/equivalence.smt2>`,
the first assertion forces `p` true and `q` false. Equating a
three-operand conjunction with a three-operand disjunction then forces
`a = b`. The second assertion says their images under `f` differ.
The {download}`proof <../examples/alethe/uf-boolean/equivalence.alethe>`
uses `equiv_pos1` through `equiv_neg2` in steps `g1`–`g4` for
`(= q false)`. The equality of objects remains an atom for congruence
closure. The readers reject equality between an object and a Boolean.

The {download}`producer <../../scripts/complete_uf_alethe.py>` follows
{download}`Replay::boolean and Replay::add <../../src/smt/alethe_replay.cpp>`.
The {download}`uM reader and prover <../../contrib/patches/micromath/uf-boolean-v44/0005-Check-Boolean-equivalence-constants-repeated-signs-a.patch>`
check the following extensions to v43.

* Binary Boolean equality is encoded as the conjunction of the two
  implications. The four signed clauses constrain both truth values.
* Embedded `true` and `false` have checked unit clauses. An assertion
  or projected conjunct equal to `false` is already an empty input
  clause and needs no gate of its own. Each nested
  `and` or `or` with $n\ge 2$ children has $n$ indexed clauses and one
  full clause. The native prover uses balanced trees. Repeating the
  gate in each step can take quadratic space even with atomic children.
* Repeated literal negations are eliminated in pairs by `not_not` and
  resolution. The trusted challenge builder reduces signs by parity.
  The prover retains the written negation depth of each operand in
  the `PrimoGate` key. In the
  {download}`Boolean-only example <../examples/alethe/uf-boolean/signs.smt2>`,
  `(and p q)` and `(and (not (not p)) q)` have the same meaning but
  distinct internal SAT identifiers. The formulas name them in the
  {download}`proof <../examples/alethe/uf-boolean/signs.alethe>`.
  Each gate owns its operand and depth arrays until `primo_free`.

The historical v44 fragment required nullary Boolean declarations. It
excluded predicates with arguments and functions taking Boolean arguments
from both Primo export and uM replay. Use binary equality, implication and XOR.
In v44, object-valued conditionals, definitions and preprocessing remain
unsupported. A gate proof can also exceed the uM Boolean prover's
search budget. Run the {download}`qualification script <../../scripts/qualify_alethe_fragments.py>`
in a SLURM allocation with a fresh output directory.

```sh
python3 scripts/qualify_alethe_fragments.py --logic uf --boolean-uf \
  --solver "$primo" --um "$um" --reference "$Z3" --cadical "$CADICAL" \
  --carcara "$CARCARA" --seed 202612460 --count 50 --out "$out/boolean"
```

### Object-valued conditionals in EUF source proofs

Use the {download}`v45 queue <../../contrib/patches/micromath/uf-ite-v45/README.md>`
with the original-source commands above and
`src=docs/examples/alethe/uf-ite/choice.smt2`.
The {download}`example <../examples/alethe/uf-ite/choice.smt2>`
asserts `p` and denies that `f(ite(p,a,b))` equals `f(a)`.
In the {download}`proof <../examples/alethe/uf-ite/choice.alethe>`,
`choice0.true` derives the clause
$\neg p \lor \operatorname{ite}(p,a,b)=a$. Resolving it with `i0`
gives the branch equality. Congruence and `i1` give its negation.

Primo's {download}`term lowering <../../src/smt/preprocessing.cpp>`
replaces each distinct object conditional with a fresh constant,
even with optional preprocessing off. The
{download}`proof producer <../../scripts/complete_uf_alethe.py>`
visits the original terms in postorder and reconstructs the
{download}`fresh names <../../src/smt/frontend.cpp>` while skipping
declared symbols. It substitutes the conditional itself into lemma
formulas. For each arm it follows
{download}`Replay::real_ite <../../src/smt/alethe_replay.cpp>` at the
object sort. It assumes the signed guard, equates the guard to the
corresponding truth value, uses congruence and `ite_simplify`, then
discharges the assumption. Carcara checks the resulting proof against
the original input. A mismatch in lowering order can prevent closure.

The {download}`uM implementation <../../contrib/patches/micromath/uf-ite-v45/0007-Check-object-ite-selections-against-original-EUF-ter.patch>`
checks both scopes including the unused arm. In source mode the trusted
challenge builder represents each declared Boolean variable by equality
of its underlying value to true, so the guard can be proved to be a
proposition. Rebuild source challenges with the matching tools.
The challenge contains the original conditional with its guard and
both branches. No fresh object or branch equation is added as a premise.

For congruence closure only, the native reader assigns a separate
nullary symbol to each distinct choice. The `Primo` instance owns
its `PrimoChoice` array through `primo_free`. Each record stores the
signed guard and its negation depth, both branch term IDs and the
number of gates built so far. Replay builds those gates before the
choice, which allows nested choices and guards containing equalities.
For a needed branch clause, `prove_choice` proves selection under the
guard with `ite_same_then` and `ite_diagonal`, using `ite_swap` for
the false arm. It converts the result to a guarded equality and checks
the signed clause before SAT import. Linear lookup of choices can cost
quadratic time in the number of occurrences.

Use `--object-ite-uf` in place of `--boolean-uf` in the qualification
command. The single object sort, restrictions on function signatures
and matching theory lemma requirement still apply. Optional
preprocessing remains disabled.

### Original-source coverage on SMT-LIB QF_UF (v45)

The v45 {download}`corpus audit <../../scripts/uf_source_audit.py>`
runs after ordinary solving with optional preprocessing off. It attempts
a proof for each UNSAT answer. It removes `set-info` commands and a final
`exit` for the producer and uM challenge, preserving all logical commands.
Carcara must also accept the complete proof against the unmodified file.
A verified result requires successful uM replay and a separate
`check-solution` invocation. The SAT pass checks models with Dolmen.
The {download}`summary <../evidence/data/uf-source-corpus-v45.json>`
counts the first failed stage per proof attempt. Solver timeouts never
enter that denominator.

With a 120-second solve limit, Primo `aea6098d` returned 3,142 SAT
and 4,252 UNSAT answers. All 3,142 models passed Dolmen. The other
109 files timed out, all labelled UNSAT. **21 proofs passed both
checkers** out of 4,252 attempts and 4,361 files labelled UNSAT.

| Stage | Passed | First failure |
| --- | ---: | --- |
| Fragment export | 109 | 4,070 sort checks, 62 signature checks, 6 interrupted reconstructions, 5 timeouts |
| Complete Alethe and check with Carcara | 25 | 79 unsupported gates, 3 abstractions without a refutation, 2 memory errors |
| Replay and check with uM | 21 | 3 replay timeouts, 1 Boolean proof budget exhausted |

The {download}`signature scan <../../scripts/uf_source_signatures.py>`
covers all 7,503 files, including timeouts. Among the 4,361 inputs
labelled UNSAT, 29 declare a function with a Boolean argument and
173 declare a non-nullary predicate. Twenty-one have both features.
The {download}`exporter <../../src/smt/cnf_export.cpp>` checks the
number of declared object sorts before either signature restriction,
so its first diagnostic can hide a second limitation.

All 3,859 quasigroup inputs labelled UNSAT declare `U` without another
occurrence of that name. In a separate {download}`probe <../../scripts/uf_source_probe.py>`,
removing only that declaration allowed fragment export on four examples,
one each from qg5, qg6, qg7 and loops6. All four then reached the
unsupported Boolean gate check in
{download}`gate_rows <../../scripts/complete_uf_alethe.py>`. Their assertions use
`let`, which the v45 producer could not expand. These modified inputs
are excluded from coverage.

### Shared let bindings in EUF source proofs

Use the {download}`v46 queue <../../contrib/patches/micromath/uf-let-v46/README.md>`
and the original-source commands above. Set
`src=docs/examples/alethe/uf-let/scope.smt2` and add
`--uf-reader "$um/smt/build-challenge"` to `complete_uf_alethe.py`.
The {download}`example <../examples/alethe/uf-let/scope.smt2>`
binds `x` to `a`. An inner frame introduces `x=b`, `y=x`, `q=p` and
`p=(not p)` simultaneously. Every right-hand side sees the outer
scope, so the {download}`proof <../examples/alethe/uf-let/scope.alethe>`
uses `(ite p a b)`. Sequential binding in the written order would
give `(ite p b b)`. The binding of `q` comes before the new `p`,
but `y` would already see the new `x`.

The {download}`shared implementation <../../contrib/patches/micromath/uf-let-v46/0008-Share-arithmetic-binding-scopes-with-original-EUF-le.patch>`
extracts binding checks, lookup and frame construction from the
arithmetic reader into `smt/source-bindings.inc`. Both readers check
all right-hand sides before calling `bind_values`. Each frame owns a
linked array of `Local` records. Duplicate checks take quadratic time
in the frame width and lookup scans active bindings. Arithmetic keeps
its own exact-value cache. EUF resolves Boolean and object terms using
application nodes that borrow tokens until the assertion callback
returns. A term with `let` is limited to 1,000,000 expanded term nodes
and depth 1,024. Other parser and proof resource limits still apply.

When source assertions contain `let`, the producer and translator run
`build-challenge --expand-lets` to obtain the assertion stream. The
translator looks for `build-challenge` beside its own script.
Carcara checks the proof with
`--expand-let-bindings` against the original statement. The native
challenge builder and replay reader each elaborate the original input.
Use `--let-uf` for the generated qualification. The
{download}`v46 receipts <../evidence/data/uf-let-v46.json>` also
record successful replay on the four modified quasigroup examples.
With the v46 exporter the original files still fail the sort check.

### Unused sort declarations in EUF proofs

The {download}`QF_UF exporter <../../src/smt/cnf_export.cpp>` preserves
every object sort in the prepared Alethe statement. For example,
a function from `U` to `I` keeps both sorts even when no assertion
mentions it. The front end checks application arguments and equality
operands against the original sorts. During export, `append_signature`
borrows the `core::SymbolTable` and writes declarations to the
`smtlib::ConflictSpool` owned by `export_cnf_once` and borrowed by the
collector. This takes time linear in the signature text.
The CLI reserves `--experimental-export-erase-sorts` for CNF export.

Primo’s fragment signature check accepts predicates over object sorts.
It rejects functions with Boolean arguments, including unused declarations.
For those inputs use the v57 uM command `--complete-source` described
in the [frontend guide](../implementation/frontend.md).
See {ref}`predicate congruence <predicate-congruence-in-source-uf-replay>`. The {download}`CLI tests <../../tests/cnf_export_cli.py>`
check cross-sort congruence and preservation of the previous output pair
on a type error or an unsupported signature.

**Historical v47 behavior.** The {download}`v47 queue <../../contrib/patches/micromath/uf-sort-v47/README.md>`
supports spare sort declarations with one active object sort.
The {download}`shared native reader <../../contrib/patches/micromath/uf-sort-v47/0009-Accept-spare-sorts-in-source-and-prepared-EUF-signat.patch>`
indexes declared sort names until the first assertion or final query.
It copies the first non-Boolean result sort for use through replay.
Since predicates with arguments are unsupported, any supported
function with an object argument also has an object result. The
reader checks all argument sorts against that result. Spare sorts
add no symbols to the challenge. The translator projects the signature
to one sort for its proof-term checks and legacy serialization.

The four quasigroup examples now pass both Carcara and uM with
both declarations intact. The
{download}`corpus driver <../../scripts/qualify_uf_qg.py>` checks
each input hash against the v45 records before invoking the exporter.
It uses the same metadata handling and final original-file check as
the v45 audit.

### Reflexive equalities in the source abstraction

An equality like `(= a a)` is true in EUF. Primo can simplify it before
collecting any conflict. The source abstraction can still give the
corresponding propositional atom either truth value. When CaDiCaL
reports SAT, retry once only if at least one reflexive object equality
from the assertions already has an atom number and lacks a positive
unit clause. Keep the first refutation unchanged when it succeeds.

Collect syntactically identical object operands during the existing gate
walk, deduplicating by printed equality. For each missing unit, append
one numbered EUF lemma after the fragment. Assume the disequality,
prove reflexivity by `refl`, resolve to contradiction and discharge the
assumption. Remove the double negation and false literal as for any
other scoped lemma. The unit uses the original atom number. Rebuild
the LRAT trace from the extended clause list. Each added EUF lemma has a constant
number of steps and copies its equality a constant number of times.
This gives no size bound on the new propositional refutation.
Boolean equivalence stays on the gate path. Carcara checks the complete
proof and uM independently proves the equality clauses before SAT import.

The {download}`diagnostic <../../scripts/diagnose_uf_closure.py>`
compares reflexivity and symmetry with both core reduction and all
exported lemmas. On `qg5/iso_brn188`, `qg5/iso_brn153` and
`loops6/iso_icl096`, reflexivity sufficed in both configurations.
Symmetry alone left the abstraction satisfiable. The diagnostic adds
clauses only to test this hypothesis. The
{download}`producer <../../scripts/complete_uf_alethe.py>` must prove
the units for certification. Use `--reflexive-uf` for generated tests.

### Original EUF proofs after Basic or Auto preprocessing

Preprocessing can solve an equality and discard it, or close the whole
goal before SAT. An empty fragment in that case supplies no evidence
about the original assertions. To check the original statement, use the
{download}`source proof producer <../../scripts/complete_uf_alethe.py>` with
`--refine-with` and the same Primo executable. From the repository root,
set `um` to the v47 checker directory, `primo` to the solver executable
and `out` to an empty directory. Put CaDiCaL and Carcara on PATH.
For this UNSAT example, run

```bash
src=docs/examples/alethe/uf-equality.smt2
"$primo" --quiet --preprocessing-mode=basic --no-uf-symmetry-breaking \
  --export-cnf-reduction=core --export-alethe-fragment "$out/prepared" "$src"
python3 scripts/complete_uf_alethe.py "$src" "$out/prepared.alethe" "$out/source.alethe" \
  --source --uf-reader "$um/smt/build-challenge" --refine-with "$primo"
"$um/build-axioms" --fragment equality "$out/ax"
"$um/smt/build-challenge" "$out/ax" "$src" "$out/source.ch" --source
"$um/smt/translate-alethe-uf" "$src" "$out/source.alethe" "$out/source.ump" \
  --source --complete --replay "$out/source.ch" --cadical /nonexistent
"$um/check-solution" "$out/source.ch" "$out/source.ump"
```

For other inputs, continue past the first command only for UNSAT.

The producer first tries the existing source clauses, Boolean gates,
choice clauses and retained theory lemmas, including the reflexivity
retry above. If the abstraction is still SAT, it makes one additional
Primo call. This implements proof reconstruction from source clauses.
It does not record a proof of each preprocessing transformation.

* The producer keeps the signed clause rows, SAT numbers and object
  equalities by spelling for this call. In the extra query, keep object
  equalities and represent each other SAT variable by a fresh Boolean.
  Its meaning for this search is constrained by the existing clauses.
  Replace each distinct object conditional by a fresh object constant.
  The choice clauses already connect that constant to the selected arm.
* Ask Primo to solve these clauses with optional preprocessing and
  symmetry breaking off. Request core reduction and use the existing
  {download}`ground equality writer <../../src/smt/alethe_equality.cpp>` to
  obtain the missing conflicts. Restore conditionals in the lemma
  formulas. Substituting terms for fresh constants in a universally
  valid EUF lemma preserves validity. Offset proof IDs and references
  separately so a source symbol named `lemma.0` remains unchanged.
* Import the scoped lemmas with the existing SAT numbering. Discard the
  old trace and run CaDiCaL again. Only the final LRAT derivation closes
  the proof. Unknown atoms, unsuccessful refinement or a failed Carcara
  check prevent publication. Recovery uses temporary files and a 120 s
  limit per external command. Reprinting repeated terms can expand the
  query substantially. A second search can be as hard as solving the
  original problem, especially when no theory lemmas survived.

The {download}`qualification driver <../../scripts/qualify_alethe_fragments.py>`
accepts `--preprocess-uf basic` or `--preprocess-uf auto` alongside
`--unused-sort-uf`. It compares the preprocessed and Off answers with
the configured reference (for example, Z3) and checks UNSAT proofs
against the original assertions. Controls
cover early closure, two conflicts under a disjunction and preservation
of the previous proof on a satisfiable input. The
{download}`QG driver <../../scripts/qualify_uf_qg.py>` accepts
`--preprocessing basic` or `--preprocessing auto`. Both drivers default
to Off and disable symmetry breaking for the new modes. The existing
source fragment restrictions still apply. No symmetry-breaking step is
certified by this procedure.

### Conditional equality proofs from preprocessing

For QF_UF, try recording equality implications during preprocessing.
This can avoid the extra Primo search above even when preprocessing
closes the goal before SAT. With the same variables and a fresh output
directory, use these first two commands, then run the same uM checks.

```bash
src=docs/examples/alethe/uf-equality.smt2
"$primo" --quiet --preprocessing-mode=auto --no-uf-symmetry-breaking \
  --export-cnf-reduction=core --export-alethe-fragment "$out/prepared" \
  --export-preprocessing-lemmas "$src"
python3 scripts/complete_uf_alethe.py "$src" "$out/prepared.alethe" "$out/source.alethe" \
  --source --uf-reader "$um/smt/build-challenge"
```

The second command still uses CaDiCaL and Carcara. Omitting
`--refine-with` makes an insufficient set of lemmas visible as a
completion failure. The flag on the first command requires Alethe
fragment export. Use this extended fragment for source replay. Its
extra scopes need not correspond to clauses in the prepared core.

The design reuses the LRA branch paths and substitution traversal in
{download}`preprocessing.cpp <../../src/smt/preprocessing.cpp>` and
{download}`source_facts.cpp <../../src/smt/source_facts.cpp>`.
The collector owns the query's
{download}`SourceFacts <../../src/smt/source_facts.hpp>`. Each implication owns a
vector of premise term IDs and one conclusion ID in the same term
manager. A future theory can reuse this representation for conditional
ground equalities. It must supply evidence for any additional theory
rules. Only QF_UF enables this export today.

* For each non-Boolean equality that `EqualityBridge` derives from a
  disjunction within its size limits, it recovers one path per arm. It looks up the
  original equality for each undirected edge to preserve orientation.
  For example, the arm containing `b = a` and `b = c` can justify
  `a = c` only under those two premises. The Boolean proof accounts
  for the choice of arm.
* When forced equalities contradict a disequality, the incremental
  congruence closure explains the equality. Temporary reason numbers
  index the local list of positive units. Only term IDs survive.
* For a non-Boolean equality rewritten to another equality or to
  true by solved constants, `SourceFacts::record_solved`
  collects the definitions used in the atom. Under those equalities,
  the old atom implies the new one and conversely. If the new atom is
  true, only the implication back to the old atom is needed.

Recording takes space proportional to the stored premises and
conclusions, plus temporary path and rewrite data. Path search can
visit the whole arm graph for each shared pair. After core reduction,
{download}`CnfConflictCollector::reconstruct <../../src/smt/cnf_export.cpp>`
continues the lemma numbering and runs the ground equality writer
separately on each set of premises with its conclusion denied.
Failure to derive a contradiction prevents export. The counter
`:export.preprocessing-lemmas` counts these additional proofs
separately from retained theory conflicts. The original assertions,
Boolean clauses and scoped lemmas must still yield a checked refutation.
There is no general guarantee that these three sources cover every
simplification. Symmetry breaking remains outside this procedure.

**Retrospective on equality diamonds.** Janota and Olšák,
[LLM2SMT, §3.2, pp. 3–4](https://arxiv.org/pdf/2603.06931),
explain why missing endpoint equalities can force a lazy solver to
enumerate all $2^d$ branch combinations in a chain of $d$ diamonds.
Primo already derives those equalities during preprocessing. The proof
problem arises when the prepared goal is false and the fragment loses
the reasons. A second search without the endpoint equalities faces the
same problem. Recording two conditional proofs per diamond lets the
Boolean proof establish each endpoint equality locally. One final
transitivity argument contradicts the endpoint disequality. This counts
equality lemmas for the chain, without bounding the size of the complete
serialized proof or counting other preprocessing steps.

In the {download}`checked proof of eq_diamond3 <../evidence/data/eq-diamond3-v50.alethe>`,
`lemma.0` and `lemma.1` derive the same endpoint equality via
different arms. Each subproof uses `trans` under local assumptions.
The rule `subproof` discharges them. Resolution yields the unit
`(= x1 x2)` at `r12` and the empty clause at `r14`.
This two-diamond example disables solved-constant substitution to
isolate the five equality lemmas. The
{download}`100-input comparison <../evidence/data/uf-preprocessing-v50.json>`
records both lemma counts. Auto with symmetry breaking disabled
certified all 100 original inputs through Carcara and uM without
residual search. Only the Auto run covers the full family end to end.
The run without substitution compares export counts across the family.

Use `--direct-preprocessing` with `--preprocess-uf auto` in the
qualification driver, or `--diamonds --preprocessing auto --direct`
with the QG driver in a SLURM array and the
{download}`v49 manifest <../evidence/data/uf-auto-v49.jsonl.gz>`,
to exclude residual search.

### Historical v12 fragment checks

The v12 reader accepts Alethe rational tokens such as `1/2`. Carcara 1.1.0
at `5d817d8` rejects that spelling during parsing and reports rule 33
(`weakening`) as unknown. The independent fractional check therefore
gives Carcara the weighted arithmetic step with the exactly equal decimal
`0.5`. uM receives the full proof with `1/2`, weakening and reordering.
The generated strict-real fixture goes through both consumers unmodified.


## Integrated qualification

Both routes returned `challenge proven` on all six paired integer cases
in job 486560. Each medium statement contained 180 prepared clauses. The
table gives one prover-stage observation per route. Sidecar and native
sizes use decimal MB. Peak resident memory uses MiB. The process address
limit was 5 GiB.

| Ring exponent | Matched lemmas | v3 file / Alethe sidecar (MB) | v3 / Alethe peak RSS (MiB) | v3 / Alethe prove time (s) |
| --- | ---: | ---: | ---: | ---: |
| 10 | 2,223 | 3.42 / 22.67 | 99.3 / 588.4 | 16.83 / 19.21 |
| 14 | 2,377 | 3.57 / 23.39 | 101.5 / 593.7 | 18.22 / 20.51 |

The two routes produced the same raw uM proof size for each ring. The
Alethe route used more prover memory and took longer in this sample. Both kernel stages took approximately four seconds. The
[qualification record](../evidence/alethe-theory-fragments.json) gives
the measured binary hashes, kernel verdicts, reference commands, fuzz
inputs by seed, and per-stage measurements.

Across the three 1,000-case fuzz gates, all 2,139 UNSAT cases were
kernel-verified and all 861 SAT answers agreed with Z3. The UNSAT counts
were 591 for integers, 800 for reals and 748 for object equalities.
The UF fixture checked nested congruence, symmetry and transitivity.
The reader rejected a bad premise reference and an unused reflexivity
step on an undeclared term. The real fixture also rejected an invalid
reordering reference.

## Source-prefix implementation checklist

The first QF_LRA fragment used the original, single-query SMT-LIB file as its statement. Its initial cases covered arithmetic equality, Boolean clausification and early Boolean contradiction. Later sections describe the extensions. Reynolds et al., *The Cooperating Proof
Calculus*, CAV 2026, §§3.2, 3.4–3.5 (DOI 10.1007/978-3-032-32526-6_9), use
Boolean formulas as SAT atoms and check theory-specific equalities separately.

- Freeze the signed SAT variable to ground formula mapping while Primo's
  clausifier is live. Preserve the order, signs and boundaries of its clauses.
  Reading the literal table and clauses costs linear time in their serialized size.
- In uM, interpret the terms under the declarations of the original challenge.
  Project a source conjunct, or expand a Real equality into the conjunction
  of both order bounds and project the requested bound. A gate clause must be
  valid for its expanded Boolean formula. Attach each used theorem at its exact
  input ID before direct LRAT replay. The SAT premise is the original source
  conjunction for a projection and a global theorem for a gate.
- For an early contradiction derive falsity under the original source guard
  directly. Exercise this path with the SAT executable unavailable.
- Check all three positive results with the uM kernel. Remove the equality,
  negate the formula bound to a gate while preserving its signed clauses and substitute a satisfiable source in the early case
  to test rejection. A producer record alone establishes no theorem.

### Source audit of QF_LRA preprocessing

For one declared QF_LRA rebuild query, the certificate has to connect the **original
assertions** to each prepared input clause used by LRAT, or directly to false if
preprocessing closed the goal. The kernel checks that connection. A passing example
establishes it for the particular proof. To assess a pass, start from its activation
condition, enumerate its possible outputs, and ask which premises the checker needs
for each output. This audit follows the strategy boundaries in Primo `61e0ccf3`
and the source reader and proof producer in uM v20 (`434873b8`). Individual rewrite
rules within a family can still have different coverage.

| Where Primo changes the problem | Evidence available to uM v20 | Obligation or gap |
|---|---|---|
| Source reading, before tactics | uM independently reads the original SMT-LIB. | The readers can disagree before proof reconstruction starts. For example, Primo folds the inner quotient in `(/ x (/ 1 2))` to a nonzero rational, while the v20 reader clears the numeric-literal flag on that quotient and rejects it as the outer denominator. Exercise this at challenge construction. |
| Conditional simplification and lowering | Optional constant-ITE and extended-term simplification precede mandatory lowering. Boolean gates have formula bindings. For a surviving goal, v3 also gives the fresh Real name and its defining conditional. | Check each simplification under its guard, including a branch rewritten by an earlier equality. Fresh Real definitions can be expanded in dependency order. A definition for a later lowering step does not explain an earlier contextual rewrite. |
| Boolean and arithmetic normalization | Initial and final Boolean normalization and initial/catch-up arithmetic normalization can change terms. uM sees the surviving prepared formulas. Initial arithmetic canonicalization is optional. The catch-up stage also lowers Real equality. | Boolean identities, equality as two opposite bounds, and supported affine normal forms have checked routes. Test signs, strictness, coefficient scaling, and uses under implication. The prefix contains no per-rewrite history. |
| Repeated propagation and equality derivation | Boolean units, forced atoms and unit-equality consequences change assertions. The equality bridge can add an equality common to disjunctive branches when the profile selects it. uM can project source facts, prove Boolean consequences and close supported guarded cases. | A surviving consequence can depend on facts obtained in different rounds. Retain the parent facts and branch assumptions for each derived fact. An equality proved only under a guard cannot justify unconditional substitution. |
| Solved constants, Gaussian elimination and ground-unit substitution | Both a normal round and the large-input solve-eqs path can use Gaussian candidates. Primo normalizes pivot rows and subtracts their multiples from other rows. Its substitution result carries variable/definition pairs. v20 can transport an assertion using one directly asserted, Boolean-forced or supported case-derived equality. | The prefix carries neither the source row combination that produced a pivot equality nor the sequence of substitutions applied to an assertion. General multi-row elimination has no producer-supplied derivation. A particular result can still be reproved by another route. |
| Conditional finite-domain and congruence steps | The profile can select at-most-one clauses or equality definitions, and the round can enable ground congruence. At-most-one generation can consume disequalities retained from forced-atom propagation. In-round finite-domain evaluation is disabled by this strategy. | For each *used* added clause, identify the supporting disequalities, equalities or definition. Check the sort and shape guards before counting a generic UF or integer rule toward QF_LRA coverage. The exporter disables symmetry breaking. |
| One-sided Real variables | Automatic QF_LRA rebuild enables monotone elimination. Primo folds eligible atoms according to occurrence polarity and can retain bounds for SAT model reconstruction. | Dropping a conjunct weakens the problem, so its deletion needs no premise in an UNSAT proof. When folding changes a surviving Boolean clause, prove that the original clause implies it. For example, `(x ≥ 0 ∧ p) ∨ q` implies `p ∨ q` by Boolean reasoning alone. The reverse, extending a SAT model with a value for `x`, is a separate obligation. |
| Optional interval bound tightening | Disabled by default. When enabled, it appends improved bounds or false. Its output contains endpoints and strictness, with no derivation linking each endpoint to the row and other endpoints used. | Replay the row, the supporting bounds, their coefficient signs and strictness when a derived bound is used. If conflicting bounds close the goal, retain both derivations. |
| Mixed purification and the clause boundary | The strategy visits mixed purification. In pure QF_LRA export any declared function must be nullary, so there is no UF application to purify. The exporter binds each SAT variable to its prepared formula and can include checked signed theory clauses. | Prove each selected clause at its LRAT input ID. A later theory conflict explains that lemma. It supplies no automatic justification for a prepared input that preprocessing changed. |
| Early false, from any phase | `record_preprocessing_unsat()` takes no proof argument and emits only `(:early-false)` and the empty clause. v20 tries direct source reasoning and can replay a Boolean refutation of the original assertions. | The identity of the closing pass and its premises are lost at this boundary. A Boolean fallback cannot supply missing arithmetic premises when the source's Boolean abstraction is satisfiable. |

The pass order and activation conditions live in the {download}`strategy builder <../../src/smt/preprocessing_strategy.cpp>`.
The {download}`round tactics <../../src/smt/preprocessing_tactics.cpp>`, {download}`row operations and monotone elimination <../../src/smt/preprocessing.cpp>`,
{download}`bound analysis <../../src/smt/preprocess_bound_tightening.cpp>` and {download}`mixed purification <../../src/smt/solver_engines.cpp>`
own the individual transformations. The {download}`source frontend <../../src/smt/frontend.cpp>`
builds the original terms. The {download}`session <../../src/smt/solver_session.cpp>` passes the Real ITE
definition collector into preprocessing. The {download}`CNF collector <../../src/smt/cnf_export.cpp>` writes
the bindings or early marker. On the uM side, inspect `smt/lra-encoding.c` (source reading),
`smt/source-prefix.inc` (input selection and replay), and `smt/source-{substitution,formula,cases}.inc`
(checked reconstruction) at the v20 revision identified in the {download}`run ledger <../run-log.json>`.

For local rewrites, enumerate the patterns in the pass and give each pattern a checked
identity. For instance, the {download}`ITE simplifier <../../src/smt/preprocessing.cpp>` rewrites
`ite(c, ite(c, a, b), d)` to `ite(c, a, d)`. With `c` true both select `a`; with
`c` false both select `d`. That identity can be reused at any occurrence by congruence.
Switch the inner condition to an independent `p` and the identity fails when
`c` is true, `p` is false and `a ≠ b`. This gives a positive and a negative test
directly from the matching condition in the code. A substitution using a source
assertion additionally needs a reference to the proof of that assertion.

**Next implementation slice.** Carry derivations for solved equalities from the point
where Primo constructs them. Start each original assertion with a stable reference. At a
Gaussian pivot, retain the input equalities and exact rational multipliers. At each use,
link the derived equality and the assertion being rewritten to the resulting term. A later
rewrite or early contradiction must be able to refer to those same steps. uM should check
only the dependencies of a used clause or final contradiction.

A small acceptance case follows from the row code. From `x + y = 3` and
`x − y = 1`, addition gives `2x = 4`, hence `x = 2`. Substitution in
`x + z ≤ 5` gives `z ≤ 3`. Check the derived bound under the original three
premises, then close it with `z > 3`. Reuse the claimed bound after removing the
second equality: `x = 0, y = 3, z = 4` satisfies the remaining premises and
refutes the bound. Also guard the second equality with a fresh Boolean. Setting the guard to false
gives the same countermodel. Both changes must invalidate the claimed unconditional
derivation. Check the actual pivot and dependencies in the emitted proof, since an
independent shortcut to false would leave the intended rule untested. Use corpus
replay after these rule and composition checks to measure the remaining gaps.

### Structural Boolean conditional rules

`TermManager::mk_ite` checks the guard and branch sorts. It selects a branch
immediately for a literal guard. For a symbolic guard, the initial
`simplify-extended-terms` tactic rewrites the conditional bottom up when
extended simplification is enabled. The rows below cover the Boolean-result
cases of the ITE arm in `simplify_extended_node`. The first four rules also admit Real
branches. These fixtures instantiate the branches with Booleans. The
subsequent Real-conditional lowering has its own freshness and guard
obligations. See the {download}`term constructor <../../src/core/term_manager.cpp>`
and {download}`structural rewrite switch <../../src/smt/preprocessing.cpp>`.

In the table, `c` and `p` are independent Boolean variables. The expressions
`a`, `b` and `d` are Boolean. Each control changes the source while retaining
the stated result. A valuation refuting the resulting identity makes the
control satisfiable.

| Input | Result | Premise used under the guard | Change in the SAT control |
|---|---|---|---|
| `ite(c,a,a)` | `a` | Both branches have the same term ID. | Change the else branch to `b`. |
| `ite(¬c,a,b)` | `ite(c,b,a)` | Negating the guard interchanges the two selections. | Remove the guard negation. |
| `ite(c,ite(c,a,b),d)` | `ite(c,a,d)` | The then branch is reached with `c` true. | Replace the inner guard with `p`. |
| `ite(c,a,ite(c,b,d))` | `ite(c,a,d)` | The else branch is reached with `c` false. | Replace the inner guard with `p`. |
| `ite(c,true,b)` | `c ∨ b` | The selected then branch is true. | Replace true with `p`. |
| `ite(c,c,b)` | `c ∨ b` | In the then branch the guard is true. | Replace the then occurrence of `c` with `p`. |
| `ite(c,a,false)` | `c ∧ a` | The selected else branch is false. | Replace false with `p`. |
| `ite(c,a,c)` | `c ∧ a` | In the else branch the guard is false. | Replace the else occurrence of `c` with `p`. |
| `ite(c,false,b)` | `¬c ∧ b` | Only the else branch can satisfy the formula. | Replace false with `p`. |
| `ite(c,a,true)` | `¬c ∨ a` | The else branch always satisfies the formula. | Replace true with `p`. |

For each row the {download}`conditional qualification script <../../scripts/qualification/source_prefix/conditional.py>`
asserts the negation of the claimed identity. Job `491703` tested Primo
`48d3f861` with uM v22. All ten automatically exported early contradictions
received independent kernel proofs using v1 source entailment. A second,
manually supplied v4 prefix selected the same original assertion and requested
a `normalize` step to false. The prover consumed that step in each case.
In `smt/source-formula.inc`, uM proves a Boolean selection identity for the
conditional, lifts subterm equations through the surrounding connectives and
checks the resulting Boolean equivalence. On each changed source, Primo and
Z3 returned SAT and the kernel rejected the saved positive proof. The paired
routes distinguish the identity the checker can prove from the evidence the
exporter actually supplied in that job.

Primo `461c857f` can record the predecessor when the conditional rewrite
pass produces a false assertion. In job `491765` each of the ten **automatic**
prefixes selected its original assertion and requested normalization to false.
The prover consumed that fact in every case. The checker verifies the entire
assertion under its original guard. The trace identifies the closing assertion
and its predecessor. It does not encode the sequence of individual subterm
rewrites inside that assertion. The ten changed sources again produced SAT
in both solvers and invalidated the corresponding fixed positive kernel proof.

### One-sided Real elimination in a surviving root

The {download}`monotone eliminator <../../src/smt/preprocessing.cpp>` traverses
assertions with Boolean polarity. For an order atom with a positive occurrence,
a positive coefficient bounds its variable above and a negative coefficient
bounds it below. A negative occurrence reverses both directions. The pass
collects directions over the whole assertion set before replacing a uniformly
signed atom with its favorable Boolean value. Opposing directions
disqualify a variable. Reconstruction separately chooses a Real value
satisfying its original bounds. See [one-sided Real variables](../implementation/preprocessing.md#one-sided-real-variables).

Job `491797` used the surviving root `(A ∧ b) ∨ c`. Four Boolean clauses
force both `b` and `c` false through two independent guards; deleting the last
clause admits a model. After eliminating the sole Real variable, the first
prepared clause is `b ∨ c`. From the original root, either `c` already holds
or its other branch supplies `b`, for either truth value of the underlying
order atom. The uM producer used its guarded-source proof for input zero, and
the kernel checked that implication as part of the proof of contradiction.

| Case and premise | Observed result and proof |
|---|---|
| Upper bound, `A ≡ x ≤ 4` | One variable and one atom folded. Input zero was `b ∨ c`. |
| Strict lower bound, `A ≡ 7 < x` | One variable and one atom folded. The same guarded-source implication justified input zero. |
| Negative occurrence, `A ≡ ¬(x ≤ 4)` | An upper bound under negation pushes `x` up. The solver folded one atom and the kernel checked the surviving root. |
| Mixed polarity, with `A ≡ x ≤ 4` and additional assertion `¬A ∨ z` | No variable or atom folded. The prefix retained `x ≤ 4`, the conjunction gate, and its guarded clauses. |
| Separate upper-bound conjunct alongside `b ∨ c` | The separate bound disappeared. The surviving input zero replayed by direct source projection. |

All five UNSAT inputs received kernel proofs. All five controls returned SAT in
Primo and Z3. In separate job `491812`, Dolmen checked the reconstructed model
against every complete SAT control. The upper, lower and negative branch-root
models set `c` true, so the truth of that root did not require its arithmetic
branch. The separate-conjunct control required the returned Real value to
satisfy `x ≤ 4`. In job `491875` three additional controls forced `c` false,
so each model had to satisfy the upper, strict lower or negated arithmetic
literal in its surviving branch. All three passed Dolmen. The
{download}`per-case evidence <../evidence/data/qflra-one-sided-controls.json>`
contains the assertions, counters, prepared bindings, selected proof traces
and model-validation outcomes.

### Optional interval tightening and the early source prefix

With `--preprocess-bound-tightening`, the pass derives endpoints from
unconditional rows. For example, from `x + y < 5` and `y ≥ 2` it obtains
`x < 3`, which conflicts with `x ≥ 3`. Strictness is necessary at equality:
the closed version admits `x = 3, y = 2`. Removing the lower bound on `y`
or guarding it with a free Boolean also makes the formula satisfiable.
A second example uses `x + y ≤ 5`, `z − y ≤ 2`, `z ≥ 4`, and `x > 3`.
From `z ≥ 4` and `z − y ≤ 2` we obtain `y ≥ 2`, hence `x ≤ 3`,
which conflicts with `x > 3`. In exact
row form their unit-weight sum gives the impossible strict comparison
`0 < 0`.

In job `491839`, both conflicts incremented the optional pass's contradiction
counter. Original-source replay failed for both: the automatic prefix only
contained the early-false marker and the empty clause, and the original
Boolean abstraction was satisfiable. The three changed sources agreed SAT
in Primo and Z3. In job `491841`, separate hand-written prefixes bound the
original comparison literals and supplied the positive unit weight for each
row of the contradictory sum. The uM producer projected the input units from the source and proved a
globally valid signed conflict clause with `la_generic`. LRAT used this
lemma as input four in the strict case and input five in the chain case.
The kernel checked both original challenges. Doubling the
first weight left uncancelled variables and the prover rejected the lemma in
both fixtures. The kernel rejected the saved strict-conflict proof on all
three SAT controls.

The {download}`row and replay receipts <../evidence/data/qflra-bound-proof-controls.json>`
distinguish the weighted proofs from the actual early exports.

The subsequent v23 implementation records support for an optional interval
contradiction. In the {download}`bound analyzer <../../src/smt/preprocess_bound_tightening.cpp>`,
`Endpoint::reason` points into a query-local `BoundReasons` graph. At a
conflict the analyzer collects signed source leaves for both endpoints.
`SourceFacts::record_bound_conflict` requires each signed premise to have a
known fact. The exporter can then reconstruct a weighted conflict from those
rows. In job 492265 the two automatic prefixes had support of three and four
rows. The original challenges passed the kernel. Both zero-weight alterations
failed and six changed SAT challenges rejected the saved proofs. The
[automatic fixtures](../evidence/data/qflra-interval-source-controls.json)
identify the prefixes and proofs. A nonconflicting bound that is used later
still needs its own derivation.

### Original QF_LRA reader inventory

The source challenge represents the negation of the conjunction of the original
assertions. A failure to build that challenge precedes every LRAT or arithmetic
proof step. Compare the source-export entry point {download}`export_cnf_once <../../src/smt/cnf_export.cpp>`,
the {download}`command parser <../../src/smtlib/parser.cpp>` and the
{download}`term builder <../../src/smt/frontend.cpp>` with `lra_encoding_build` and `compile` in uM
`smt/lra-encoding.c`. The table describes Primo `eeacbac8` and uM
`434873b8`. The {download}`run ledger <../run-log.json>` identifies the archived
v20 checkout. Arity counts exclude the operator. That revision imposed a reader
depth limit of 512.

| Input | Primo source export | uM original challenge |
|---|---|---|
| Problem boundaries | Requires one admitted logic and a single final query. QF_LRA source export uses rebuild mode. | Requires QF_LRA before declarations and assertions. A second query or an assertion after the query fails. End of file checks the logic and declaration count but permits an omitted query. Both readers reject commands after exit. |
| Declarations and definitions | Admits nullary Real and Bool declarations. The frontend expands nonrecursive `define-fun` applications. | Collects declaration names and sorts on a first pass, then checks visibility on the second. Admits `declare-const` and nullary `declare-fun`. There is no `define-fun` command arm. |
| Metadata and scopes | The parser ignores validated `set-info` with an optional attribute value. Export rejects `set-option`, push/pop and get-model. | Accepts two operands to `set-info`. The reserved `:primo-input-refs` marker requires `true` before the first assertion. Rejects the same option, stack and model commands. |
| Names and bindings | Resolves nonempty simultaneous `let` bindings in the outer scope. The last duplicate name wins. Accepts annotated terms with valid attributes. | Simultaneous `let` bindings carry compiled values. Accepts an empty binding list and rejects duplicate names. Quoted names can name declared variables. There is no term-annotation operator. |
| Boolean operators | Unary `not`, right-associated implication, folded `xor`, and three-argument sorted `ite`. Accepts empty and singleton `and` and `or`. | Same operators, with at least two operands for `and`, `or`, implication and `xor`. Checks the condition and both branch sorts for `ite`. |
| Equality and order | Expands chained comparisons into adjacent pairs and `distinct` into all pairwise disequalities. With fewer than two operands `distinct` returns true. | Same pair selection for arity two and above. Requires at least two operands for all six comparisons, including `distinct`. |
| Numerals | Decimal digit strings and fractional decimal notation represent exact Real values. The lexer rejects leading zeroes in a multi-digit integer part. Use unary minus for a negative literal. | Builds decimal `digits / 10^places` from integer numerals. Its numeral scanner accepts leading zeroes. A bare undeclared `-1` is an unknown name. |
| Sums and differences | `+` accepts one or more operands. Unary minus negates; n-ary subtraction subtracts each operand after the first. | Same subtraction and negation. Requires at least two operands for addition. |
| Products | Binary. A child must have become a rational literal in the term manager; this includes a folded scalar expression. | Accepts two or more operands when at most one lacks the constant flag. This syntactic flag propagates through products and sums of flagged children. A closed Real `ite` has no such flag. |
| Quotients | Binary. Visits both children first, then requires a nonzero rational divisor. For a symbolic numerator it constructs reciprocal scaling. | Accepts left-associated quotients of two or more operands. The numeric flag marks a numeral or its unary negations, including a let-bound value of that shape. Each divisor must have that flag and pass the zero check. Building a quotient clears the numeric flag. |

#### Source reader after v35

Queue `smtlib-source-reader-v35` updates the shared uM LRA/LIA statement
reader. It expands ordered, nonrecursive `define-fun` declarations with
typed formal parameters. For example, in
`(define-fun f ((|286| Real)) Bool (= |286| 286))`, applying `f` to zero
constructs the equality between zero and 286. The second operand is a
numeral regardless of which names are in scope. A function body can use
earlier definitions and visible globals. A caller's local names bind only
in its argument expressions.

The reader accepts term annotations, valueless `set-info`, quoted Boolean
operators, and CR-only comment endings. It rejects leading zeroes in
numerals. Exact evaluation of a conditional divisor preserves the original
conditional in the kernel challenge and rejects a selected zero divisor.
Source parsing, term evaluation, and expression destruction use explicit
stacks. The proof-expression parser retains its separate 512-level limit.
The downstream reader's finite-valuation and snapshot regression suite is
in `tests/smt/test-lra-encoding.py`. The {download}`versioned reader patch <../../contrib/patches/micromath/smtlib-source-reader-v35/0039-Compile-scoped-SMT-source-definitions-and-preserve-l.patch>` includes the implementation and tests. The {download}`run ledger <../run-log.json>` records qualification. The historical table above records
the behavior of v20.

SLURM job 507776 rebuilt the original challenges for all 458 inputs with a
Carcara-checked public proof. All 435 snapshots that v34 could produce have
the same SHA-256 under v35. The 23 newly readable statements comprise 12 EZSMT
robotics inputs, nine EZSMT blending inputs, and the seven- and eight-clock
induction inputs. The 1,000 seeded comparisons in job 507756 also produced
identical uM snapshots for each original and its explicit expansion.
[Per-input challenge hashes](../evidence/data/qflra-um-reader-v35-challenges.csv.gz)
and [seeded comparison results](../evidence/data/qflra-um-reader-v35-seeds.csv.gz).

Job 507689 replayed the 23 newly readable originals and one Keymaera control.
The standalone kernel accepted the 12 robotics proofs, both clock proofs, and
the control. Each of the nine blending inputs built a challenge and reached
the 600-second proof-elaboration limit before a solution was available for
kernel checking. [Per-input replay results](../evidence/data/qflra-um-reader-v35-replay.csv).

For a diagnostic that distinguishes reader failure from arithmetic proof failure,
declare Real `x` and assert `(not (= (/ x (/ 1 2)) (* 2 x)))`. v20 rejects this input during challenge construction. The inner
quotient denotes exactly $1/2$. The v35 reader accepts this quotient. Replacing the denominator with
`(- (/ 3 2) 1.5)` makes challenge construction fail because its value is zero. Changing the outer multiplier to 3 instead gives a satisfiable assertion
(witness $x=1$) that must defeat a purported refutation. v20 also rejects both modified inputs before replay. The
literal-divisor variant `(not (= (/ x 0.5) (* 3 x)))` keeps the same
countermodel and passes the divisor syntax check. Existing
`tests/smt/test-lra-encoding.py` at uM v20 evaluates translated expressions
over rational assignments, including `(* (/ 2 3) x)` and the left-associated
quotient `(/ (+ x 1) 2 3)`. Neither fixture uses a quotient as a divisor.

### Gaussian row and substitution inventory

Both the large-input solve-eqs leaf and the enabled solve-eqs phase of a
normal QF_LRA round call `substitute_solved_constants`. Gaussian candidates
additionally require the Gaussian option. Ordinary bare-variable candidates
are collected first. The following operations are in
{download}`the solve-eqs implementation <../../src/smt/preprocessing.cpp>`; the baseline prefix has no row-operation record.

| Operation | Premises and conclusion | Baseline evidence and test boundary |
|---|---|---|
| Select a row | `collect_real_equalities` projects a positive Real equality through top-level conjunctions. An equality inside a disjunction needs a separate proof before it can serve as an unconditional row. | v20 can project conjuncts. Guarding the second equation of the worked example tests that row selection keeps this boundary. |
| Construct an affine row | From equality $l=r$, {download}`normalize_atom <../../src/theory/arithmetic/lra_atom.cpp>` collects $l-r$ into a coefficient map and a constant $c$. The row equates the variable part to $-c$. | The checker needs the equality premise and exact normalization of both sides. A change to the sign of the constant changes the row. |
| Normalize a pivot | With $a$ the nonzero pivot coefficient of an equality, divide every coefficient and the right-hand side by $a$. A negative $a$ is valid for equality. | `gaussian_elimination_solves_single_equation_with_coefficient` tests $2x=5$. The baseline unit test checks the substitution result; there is no prefix step to inspect. |
| Eliminate a column | For each other row with coefficient $b$ in the pivot column, replace it by that row minus $b$ times the normalized pivot, including its right-hand side. Revisit already pivoted rows. | `gaussian_elimination_solves_joint_linear_system` uses a system with solution $x=8/5$, $y=3/5$. A proof must identify both contributing rows and their signed weights. |
| Construct a solved equality | A final pivot row $x+\sum_i a_i t_i=r$ yields $x=r-\sum_i a_i t_i$. Candidates are restricted to eligible constants. The Gaussian scan returns no candidates above 128 collected equations or 256 eligible variables. | `gaussian_elimination_bails_out_above_equation_cap` checks the equation limit. The first accepted definition wins. If that is a direct candidate, cite its equality. If it is Gaussian, cite its pivot row. |
| Substitute into a surviving assertion | From the solved equalities and an assertion, use congruence at the replaced occurrences. `substitute_solved_constants` filters cyclic, pending-dependent and excessively large definitions, then rewrites using the accepted map. | v20 has checked transport for some source equalities in `source-substitution.inc` and `source-cases.inc`. The variable/definition pairs alone omit the Gaussian dependencies. The three-premise bound and its guarded and missing-row controls above exercise those dependencies. |

The cited Gaussian fixtures are solver unit tests in
{download}`preprocessing_tests.cpp <../../tests/unit/preprocessing_tests.cpp>`.
At the baseline, the two positive tests check candidate counts and look for a
rewritten ground inequality that folds to true. A rewritten input equation can
also supply true. Checking the returned variable/definition pairs distinguishes
the predicted rational values. Independent qualification still requires a proof of the derived bound using
the advertised row references, rejection of a corrupted multiplier, and a
kernel verdict on the contradiction.

### Deferred symmetry-breaking experiment

A symmetry-breaking constraint can discard source models. A future experiment
could use the generic uM checker to certify a renaming or permutation that maps
each source model to a representative satisfying the extra constraint. Record
the admissible permutations, show that the original assertions are invariant,
and prove that the selected representatives cover every orbit. Then an UNSAT
result for the restricted problem transfers back to the source. CPC §5 reports
that cvc5 disabled QF_UF symmetry breaking in its proof configuration. A
kernel-checked example with a measured comparison would establish what Primo
and uM can do here. This remains an open experiment.

#### Reusing lemmas from one representative

The {download}`finite-domain experiment <../../scripts/qualify_uf_orbit.py>`
uses symmetry only to propose theory lemmas. It asks Primo for anchors
under the extra restriction `x = v0` in a separate query. For each possible
value of `x`, the harness swaps that value with `v0` throughout the anchors
and gives each copy fresh labels. The restriction never becomes a premise.
CaDiCaL must refute the full abstraction of the original assertions with
these lemmas. Carcara checks against the original bytes and uM checks the
original typed challenge. A mistaken permutation cannot waive either check.

SLURM job 588763 verified five function examples (2, 3, 4, 6 and 8 values)
and four pigeonhole examples (2 through 5 values). Leaving out the last
copy prevented completion in all nine. All nine satisfiable controls also
produced no proof. The experiment enumerates one orbit explicitly. Multiple
successive choices could require factorially many copies. It supplies
neither a general coverage proof nor a production symmetry rule.

#### One restricted proof for a transposition

Mirek's two-case argument needs only one proof of the restricted branch.
Let $p$ mean $x=\mathit{one}$ and $q$ mean $y=\mathit{one}$. The constant
`one` is an arbitrary object. The
{download}`original QF_UF input <../../scripts/qualification/uf_swap/original.smt2>`
has two assertions whose conjunction is

$$
F=(p\lor q)\land(\neg p\land\neg q).
$$

The breaker $B=p\Rightarrow q$ occurs only inside the proof. Under the
transposition $x\leftrightarrow y$ it becomes $C=q\Rightarrow p$.

1. The {download}`C experiment <../../scripts/qualification/uf_swap/swap.c>`
   acquires one uM `BooleanLemma` proving $B\Rightarrow\neg F$.
   It treats the occurrence of $\neg p$ as an independent atom $r$.
   The branch therefore has to work even with $r$ true. Without $B$,
   $p=r=\top$, $q=\bot$ satisfies the abstract conjunction. The experiment
   checks that removing the guard defeats the abstract proof.
2. Apply the same retained theorem to $(p,q,\neg p)$ and $(q,p,\neg q)$.
   The second instance proves $C\Rightarrow\neg\sigma(F)$. The v58
   `boolean_lemma_apply` packs arguments and calls
   `proof_template_instantiate`. Release the handle after both applications.
   Their results remain valid in the surrounding scratch scope.
3. Commute the disjunction and the conjunction of negative literals.
   Congruence proves $\sigma(F)=F$ and rewrites the second instance.
   Prove $B\lor C$ propositionally. The final case split treats $F,B,C$
   as opaque and consumes coverage and both implications.
4. Align the original assertion wrappers by checked equations and finish
   with an explicit kernel substitution proving the original challenge.
   The sliced exporter follows the last recorded fact. A proof handle
   alone does not select the export root.

The ordinary run used 3,832 kernel operations to acquire the lemma and
25 and 27 to apply it. These counts exclude symmetry, coverage and final
assembly. The complete sliced certificate has 3,420 steps and 30,115 bytes.
Substitution traverses the statement and its arguments. The proof body
is shared. The experiment uses only the native Boolean prover. It does
not yet parameterize an arbitrary Alethe or LRAT refutation, permute
function declarations or certify Primo's production preprocessing.

To reproduce on a compute node, recover the
{download}`v58 queue <../../contrib/patches/micromath/uf-typed-v58/README.md>`
and build its typed UF tools. Copy `scripts/qualification/uf_swap/*`
from Primo into a fresh copy of that uM build. Set `Z3` to the absolute
path of the reference executable. In the copy run
`make -f Makefile -f swap.mk swap` with the same compiler and linker
settings, then `bash test.sh`. The
{download}`test <../../scripts/qualification/uf_swap/test.sh>` also
rejects a missing swap, a satisfiable challenge and replay of the valid
certificate against that different challenge.

#### Sharing a Boolean lemma in Alethe

The {download}`44-line Alethe proof <../../scripts/qualification/uf_swap/swap.alethe>`
uses the same two QF_UF assertions. It shares a smaller fact than the
native experiment. Write $R(p,q)=((p\lor q)\land(p\Rightarrow q))\Rightarrow q$.
The quantifiers occur only in the proof. The
[Alethe specification](https://alethe-proofs.github.io/specification.pdf)
gives the relevant rules in entries 18, 21 and 81.

* The anchor fixes two fresh Boolean variables. Steps `s1` through `s11`
  prove $R(p,q)=\top$ without using an input assumption. The closing
  `bind` lifts this equality under universal quantification.
  `qnt_simplify` reduces the quantified constant on the right. Equality
  reasoning gives the unit theorem `lemma`.
* Steps `i0` and `i1` use `forall_inst` with the two equality atoms in
  opposite orders. Each instance still has a negated universal premise.
  Both resolve against `lemma`. Reconstructing the two orders of the
  source disjunction and projecting the negative literals yields the
  negations of both guards. Steps `ca`, `cb` and `end` use coverage.
* Run {download}`check-alethe.sh <../../scripts/qualification/uf_swap/check-alethe.sh>`
  with Bash from the fixture directory on SLURM with `CARCARA` set.
  Job 591732 passed strict parsing and checked the elaborated proof
  with Carcara 1.1.0 at `819f309`. Swapping only the arguments of `i1`
  failed at `forall_inst`. Removing a resolution premise failed at `s5`.

This construction establishes a reusable statement under fresh variables.
It gives no permission to rename a ground conclusion while retaining
assumptions about the old constants. Any dependency moved by the
permutation must be discharged, parameterized or independently justified.
The v58 native reader does not implement this quantified proof fragment.
The native and Alethe certificates were built independently.

#### Replaying both Alethe examples in uM

The {download}`v59 translator <../../contrib/patches/micromath/uf-typed-v59/README.md>`
now takes the very same `swap.alethe` and `exclusion.alethe` files that
Carcara checks. The universal statement serves as a proof-local schema.
uM proves its Boolean body once without ground assumptions and applies
it in both argument orders. The two applications together cost 33 kernel
calls in each example. The counts below include the rest of the replay.

| Input proof | Schema preparation calls | Total kernel calls | Exported steps | Bytes |
|---|---:|---:|---:|---:|
| `swap.alethe` | 2,972 | 13,345 | 4,173 | 36,670 |
| `exclusion.alethe` | 2,892 | 16,480 | 6,064 | 53,300 |

SLURM jobs 598521 and 598522 produced identical certificates in ordinary
and sanitizer builds. Both also checked a compound argument and a second
anchor, and rejected 18 negative controls including an escaping premise,
a changed challenge and an incorrect substitution. See run-log entry
`2026-12-23-uf-boolean-lemmas`. Those measurements used hand-written input proofs.

#### Connections to certified SAT symmetry breaking

[Resolution with symmetry](https://ac.tuwien.ac.at/files/pub/Szeider07c.pdf)
distinguishes global invariance from invariance of the premises actually
used by a derivation. For the example above, abstracting the small
propositional dependency is enough. For a general branch, preserving
explicit dependencies is the central obligation.

Two SAT approaches address adding constraints that can discard models.

* [Bogaerts et al.](https://jakobnordstrom.se/docs/publications/CertifiedDominanceSymmetryBreaking_JAIR.pdf)
  justify dominance breaking with a witness and an order. This is useful
  when several lexicographic constraints interact.
  [Anders et al.](https://doi.org/10.1609/AAAI.V40I17.38426) encode orders
  with auxiliary variables to avoid large integer coefficients.
* [Substitution redundancy](https://www.cs.cmu.edu/~mheule/publications/SRcheck.pdf)
  justifies adding a clause by mapping models of the current formula
  that falsify the clause to satisfying
  assignments for the strengthened formula. Anders, Codel and Heule
  apply it to [orbitopal fixing](https://arxiv.org/abs/2601.16855)
  and [stabilizer-based cuts](https://doi.org/10.4230/LIPIcs.SAT.2026.4).
  A SAT permutation alone leaves open whether the transformed assignment
  respects UF congruence. For Primo, an explicit source permutation and
  checked equality reasoning can establish the required transfer.

#### Matching Primo's value restrictions

In {download}`preprocessing.cpp <../../src/smt/preprocessing.cpp>`,
`UfSymmetryBreaker::break_symmetries` checks invariance for the input
and for constraints from earlier groups. This check guides the solver.
A proof still needs to establish each required equality. The fixture
above lacks explicit pairwise disequalities and does not trigger this pass.

For a group of distinct values, consider the ordinary restrictions
$t_i\ne v_j$ with $j>i$ in emission order, starting at zero. Exchange
$v_i$ and $v_j$. The fixed term $t_i$ stays fixed. Earlier rows exclude
both values and the earlier exclusions in this row mention neither.
Coverage now needs the premise $v_i\ne v_j$ from the input, since
$t_i\ne v_i\lor t_i\ne v_j$ is not a propositional tautology.
A certificate could discharge the exclusions in reverse order using
this premise and proved invariance at each step.

The optional value-precedence mode also emits guarded clauses. The same
argument does not apply directly. For example, after $t_0\ne v_1$,
exchanging $v_0,v_1$ to handle a later guard need not preserve that
earlier restriction. The experiment leaves this case open.

#### Checking a single two-value exclusion

The {download}`two-value input <../../scripts/qualification/uf_swap/exclusion.smt2>`
has $p=(a=t)$, $q=(b=t)$ and three assertions

$$
p\lor q,\qquad(p\Rightarrow q)\land(q\Rightarrow p),\qquad a\ne b.
$$

Primo with Basic preprocessing and UF symmetry breaking reports one
constraint both with and without value precedence. The
{download}`control <../../scripts/qualification/uf_swap/coincident.smt2>`
omits the disequality. It has the model $a=b=t$ and gets no breaker.
The counter checks how many constraints Primo generated. The certificates
below are independent of the solver trace.

Choosing $t\ne b$ leaves a branch refuted by the domain and the forward
implication alone. The shared theorem $R(p,q)$ above states exactly
that these premises force $q$. Swapping the arguments gives $p$ using
the reverse implication. Both instances are needed. Equality symmetry
turns $b=t$ into $t=b$, and transitivity gives $a=b$. This contradicts
the last original assertion. Equivalently, that assertion supplies
coverage $\neg p\lor\neg q$. No breaker is assumed in the challenge.

The {download}`Alethe proof <../../scripts/qualification/uf_swap/exclusion.alethe>`
uses the same quantified lemma as the Boolean example. Independently,
`swap ex.umd ex.ump --exclusion` uses one retained uM lemma with two argument orders.
The closing Boolean proof treats the two implications as opaque atoms
and uses checked `eq_symmetry` and `eq_transitivity` instances. Both
fixtures share `instantiate_pair`. Its counters start after statement
construction. The older 3,832-operation measurement above included
two operations for constructing the statement.

In the fresh build described above, after `bash test.sh`, run
{download}`exclusion.sh <../../scripts/qualification/uf_swap/exclusion.sh>`
with Bash and absolute paths in `Z3`, `CARCARA` and `PRIMO`. The fixture
requires three assertions in this order. Missing the third stops the
generator at the count check. Separately, the standalone checker must
reject the original proof on the satisfiable challenge. The test also
checks the swapped arguments in both proof routes. This is a small
example of the coverage argument, without a general symmetry exporter.

(producing-a-two-value-exclusion-proof)=
#### Producing a two-value exclusion proof

The [opt-in exporter](../reference/options.md#two-value-uf-proof) takes the three original assertions in any order. Write
$P=(a=t)$ and $Q=(b=t)$. Require $P\lor Q$, the conjunction of the two
opposite implications, and $a\ne b$. Run {symproofsource}`UfSymmetryBreaker <src/smt/preprocessing.cpp#L5341-L5391>` on the
original typed roots. Accept exactly one group with two values, one
fixed term and one exclusion involving that term and one of the values.

For an exclusion of $b$, prove $Q$ first. This refutes the proposed
restriction. The same closed Boolean proof with exchanged parameters
proves $P$. Orient the two equality proofs to derive $a=b$ and resolve
against the input disequality. Neither the detector's invariance test nor
the exclusion is a proof premise. The exporter uses a fixed number of
steps after detection, with output size linear in the printed names.

{symproofsource}`construct_symmetry_alethe <src/smt/alethe_symmetry.cpp>` uses
one query-local `Frontend`. The term manager owns the three roots and
the detected restriction. The exporter examines child IDs only after
detection finishes. It checks both implications by ID and takes their
projection indices from the input. The binder names avoid declarations.
The emitter constructs the closed schema once and writes two
`forall_inst` steps. The {symproofsource}`checked driver <src/cli/checked_alethe.cpp>`
runs Carcara on the original snapshot before publishing. For the exclusion
fixture, the {ref}`v59 translator <restricted-boolean-lemma-replay>`
can consume the published file with `--bool-lemmas`. Its separate reader
limits include 2048 declarations, including unused ones.

This specialized proof does not replay a SAT trace. It handles one
unconditional exclusion with equalities written value first, and the
disequality in either order. The earlier Boolean swap fixture lacks
an explicit disequality, so it does not trigger this exporter. The separate
{ref}`multi-group exporter <lifting-restricted-sat>` handles a different row shape.

#### Nested substitutions of object values

This experiment tests Mirek's discharge argument on independent pairs.
For each group write $p_i=(a_i=t_i)$, $q_i=(b_i=t_i)$ and $r_i=(t_i=u_i)$.
A row asserts the domain $p_i\lor q_i$, both implications to $r_i$
and $a_i\ne b_i$. Let $H$ assert all rows and deny the conjunction of
the $r_i$. Let $G_0=H$ and $G_i=G_{i-1}\land\neg q_i$.

Build a single proof of $\neg G_k$ using only $p_i\Rightarrow r_i$
of the two implications in each row. Exchanging the two values turns
this premise into $q_i\Rightarrow r_i$.
For each decreasing $i$, keep that theorem and specialize it with the
two object projections exchanged. Prove row invariance by congruence,
commutativity and equality symmetry. Lift it through the conjunction
to recover the same $G_{i-1}$ on both sides. The two refutations imply
$p_i$ and $q_i$ under this guard, contradicting $a_i\ne b_i$ by equality
transitivity. Keep just the proof of $\neg G_{i-1}$ across the scratch reset.

The {download}`native experiment <../../scripts/qualification/uf_swap/nested.h>`
uses v59's existing `proof_template_instantiate`. The declarations of
each row are ordered $a_i,b_i,t_i,u_i$. All are object constants.
The typed challenge builder assigns them projections of the kernel
argument $X$. Repack the same balanced pair tree with two leaves
exchanged and leave $Y$ fixed. The original theorem handle supplies
the identity case. The substitution rule refers to that theorem and
specializes its statement without replaying the derivation. The fixture
checks the resulting theorem shape before using it. The scratch reset
retains the new refutation, while the proof recorder keeps dependencies
for the final slice.

The statement grows linearly with the number of groups. Repeated
traversal of conjunctions, transport of the guard and tuple substitutions
still cost work at each discharge. The measured step counts are consistent
with quadratic growth over these sizes. Expanding both uses as a tree
would produce $2^k$ leaves.

| Groups | Substitution calls to kernel | Exported steps | Certificate bytes |
|---:|---:|---:|---:|
| 1 | 53 | 5,702 | 50,264 |
| 2 | 191 | 6,592 | 59,597 |
| 3 | 409 | 7,692 | 71,123 |
| 4 | 700 | 8,926 | 82,751 |
| 8 | 2,650 | 15,602 | 146,522 |
| 16 | 10,262 | 36,522 | 348,191 |
| 32 | 40,302 | 107,706 | 1,040,106 |
| 64 | 159,582 | 365,594 | 3,582,176 |

The second column counts all kernel calls during swapped specialization
before slicing. At 64 groups the sliced proof retained 206,401 steps
from the original restricted branch, 97,364 from the 64 specializations,
60,075 from the remaining discharge work and 1,754 from setup and closure.

SLURM jobs 601028 and 601029 checked ordinary and ASan/UBSan builds.
In a SLURM compute job, use a private v59 build with the equality tools.
Copy the contents of
`scripts/qualification/uf_swap`, build `make -f Makefile -f swap.mk swap`
and run {download}`bash nested.sh <../../scripts/qualification/uf_swap/nested.sh>`
with absolute paths in `PRIMO` and `Z3`. Each size checks the original
challenge, omits the final swap as a negative test and separately
checks rejection against a satisfiable input in which a second
$p_1\Rightarrow r_1$ replaces $q_1\Rightarrow r_1$. See run-log entry `2026-12-23-uf-nested-substitutions`.

Basic preprocessing in Primo reported one exclusion per group for
every multi-group input and zero for the single-group control.
The fixture chooses its own exclusions and constructs the restricted
refutation directly in uM. These measurements establish reuse for
independent pairs. They do not cover one domain with many values,
nested Alethe translation or extraction from the SAT proof.

(lifting-restricted-sat)=
#### Lifting the restricted SAT refutation

For the independent rows above, name the retained equality $p$, the
excluded equality $q$, the consequence $r$ and the domain $D=p\lor q$.
Order Boolean slots by input row and map each detector exclusion to
its row by object IDs. Write $T$ for the conjunction of consequences.
Start with a flat conjunction $G$ of triples $D,p\Rightarrow r,\neg q$.
The smaller branch omits redundant implications and disequalities.
Ask CaDiCaL once about the corresponding clauses and the denial of $T$.
Keep its LRAT dependencies. Lift input clauses to tautologies with
the extra literal $\neg G$ or $T$, propagate those literals through
resolution, and close the first Boolean schema $G\Rightarrow T$.

To discharge a row, replace its last conjunct by $q\Rightarrow r$.
For this substitution, list slots in retained, excluded and consequence
order regardless of their order in the domain. Under the new guard,
instantiate the old theorem at $(p,\bot,r)$
and $(q,\bot,r)$ for that row only. The first old guard follows if $p$
holds and the second follows if $q$ holds. Resolve against the domain.
Setting the unused argument to false is a substitution into a universally
proved Boolean theorem. It never changes an object equality in the input.
Each later schema cites only the preceding universal unit. Finally
substitute the ground equalities and project the original assertions.
No general permutation rule, extra premise or modified challenge is needed.

The {nestedproofsource}`NestedProof emitter <src/smt/alethe_symmetry.cpp>`
owns row choices, ground spellings and the preceding universal statement
for one export. It reads immutable term IDs after detection. Its branch
table maps LRAT IDs to step names and two flags for the extra literals.
The {nestedproofsource}`driver <src/cli/checked_alethe.cpp>` supplies
the same external SAT callback used by arithmetic export. This is a
specialized reconstruction of the selected clauses. Ordinary DPLL(T)
search is unchanged. The {ref}`command <two-value-uf-proof>` requires
2 to 16 independent pairs for this form.

With $k$ rows there are $k+1$ schemas, $2k$ local applications and
one ground application. The projection steps grow quadratically.
Repeating the guards in full can cost cubic text space. There is no
support here for a single domain with more than two values or arbitrary
guarded symmetry constraints. The
{download}`SLURM checks <../../scripts/qualification/uf_swap/check_nested.sh>`
count SAT invocations and test corruptions against strict Carcara and
the {download}`v60 translator <../../contrib/patches/micromath/uf-typed-v60/README.md>`.
See run-log entry `2026-12-23-uf-nested-export`.

For a shared three-value domain, follow the
{ref}`adjacent-exchange examples <uf-exchange-examples>`. They use a
separate test driver. Carcara accepted the original-input proofs, but
the v60 translator rejected them before kernel checking.

### Preprocessing in the public native Alethe exporter

The public QF_LRA exporter now uses Auto. The {ref}`frozen-cohort replay <native-auto-frozen-replay>`
records the promotion evidence. At the pilot revision `80f907b0`, the public
exporter forced preprocessing off before the solve.
SLURM job 507925 compared that release with a build using the solver's normal
`Auto` preprocessing. With preprocessing off, Carcara and the standalone uM
kernel accepted proofs for the Gaussian fixture and for two composed constant
substitutions. With `Auto`, the exporter stopped on both UNSAT inputs with “candidate clauses
are propositionally SAT”. Removing one necessary equality from each input
produced SAT in both builds.

The existing source-prefix route checked the same assertion sets with preprocessing
in uM v35, including dependency and mutation controls (job 507926). The prefix
fixture for composed substitution additionally declares an unused Boolean guard.
In the composed fixture, the prefix uses the two source equalities to
substitute first one variable, then the other, into the same inequality.
Its `use` row links the normalized result to prepared clause 0.
{download}`AletheProblem <../../src/smt/alethe_problem.hpp>` carries the original
syntax, variable bindings, definitions, clauses and arithmetic lemmas.
At the pilot revision, selected `SourceFacts` and their clause uses traveled through
the prefix writer. The native writer needs these dependencies to derive the prepared unit
from the original assertions. The Gaussian fixture also requires the exact
row multipliers. {download}`Inputs, prefixes and paired outcomes <../evidence/data/qflra-native-preprocessing-pilot.json>`.

#### Strategy guards for the native Auto development configuration

The query uses rebuild mode. In
{download}`prepare_and_execute_preprocessing_strategy <../../src/smt/preprocessing_strategy.cpp>`,
the declared QF_LRA logic activates one-sided Real elimination for Auto.
Collection disables symmetry breaking before strategy selection. The following
guards explain which transformations need witnesses. A configured phase can
return its input without producing a single proof obligation.

| Stage | Guard in the native Auto configuration | Obligation when the result is used |
|---|---|---|
| Source and conditionals | Boolean normalization and extended-term lowering run before profile selection. The default also enables constant-ITE and extended-term simplification, including distribution of equality over an ITE. | Project from the original occurrence. Justify the distributed branches and preserve the guard and source term of each surviving Real definition. |
| Profile selection | The default legacy selector uses assertion count and term limits. The optional structural selector counts implicit conjunct occurrences and inspects clause shape and finite-domain choices. Its symmetry-dependent finite-domain basic path cannot fire during export. | Select witnesses from the strategy actually executed. |
| Ordinary rounds | The active profile controls round count. The stages include equality bridging, Boolean and forced-atom propagation, solved constants with Gaussian elimination, and unit equality propagation. | Keep the original premises or earlier facts for each rewrite, including a consequence reused in a later round. |
| Large input | Above the limit on assertions (legacy) or implicit conjunct occurrences (structural), the strategy skips the loop. With solved-constant substitution enabled it still invokes `large-input-solve-eqs`, using the same Gaussian option and witness collector. | Certify the pivot and each substitution consumed by a prepared unit. |
| Finite-domain constraints | Single-assertion and strong profiles enable at-most-one generation when choices have proven distinct values. Auto equality definitions require an additional switch that defaults to off. Integer numeral distinctness does not apply to Real terms. | Retain distinctness premises for a used clause. The post-AMO generator can also consume previously forced equalities and disequalities from model reconstruction. |
| Catch-up and final rewriting | Catch-up normalization lowers Real equalities. The strategy then performs enabled monotone elimination, mixed purification and final Boolean normalization. The arithmetic signature check admits only constants, so UF application purification has no input. | Derive each surviving bound or clause at its actual polarity. Dropped bounds require separate SAT model-extension checks. |
| Optional tactics | Interval tightening, proportional-atom canonicalization, guarded Real equality lowering, both ordinary and guarded ground-unit substitution, and ground-congruence definitions default to off. The integer strategy requires a different declared logic. | Qualify enabled optional arithmetic rewrites separately. |

Generate the promotion cohort with
`python3 scripts/qualification/source_prefix/native_auto_manifest.py`. The
script joins the first 1,000 native results, the 753-input ledger and the later
recheck receipts by original path. Its 577 rows identify previously published
Carcara-checked proofs. The `require_kernel` column marks the 544 originals
with a standalone kernel acceptance. Each row includes the source SHA-256.

#### Native replay implementation checklist

Barbosa, Fleury, Fontaine and Schurr, *The Alethe Proof Format*,
§5.2 specifies the arithmetic, congruence and equivalence rules used here.
Primo maps a prepared arithmetic unit to those rules as follows.

- Keep the assertion occurrence in the source syntax DAG. The original
  operand order can differ from the term manager's canonical order.
- Subtract one from each prepared LRAT input clause ID to look up its clause use.
  Follow predecessors with an explicit stack and visit each shared fact once.
  The traversal target is linear in reached facts and premise edges, excluding
  syntax processing. For a substitution, replace
  occurrences of the equality's left side in its predecessor. A congruence
  step at each changed application lifts the equality to the formula.
  Boolean equivalence transfers its truth. Arithmetic implication must still
  justify any difference between the resulting syntax and the prepared unit.
- For a Gaussian equality, rule 11 accepts a negated equation in its conclusion clause.
  The corresponding premise is the positive equation. Prove each direction of the pivot bound with the recorded
  row weights, reversing their signs for the opposite direction. Recover
  equality with the existing disequality split.
- Check the composed pilot with each defining premise removed or guarded.
  Mutating a necessary Gaussian coefficient must invalidate its arithmetic
  proof. The standalone kernel and Carcara must both accept the originals.

#### Native replay of selected preprocessing facts

For an UNSAT query, the CNF collector transfers its typed `SourceFacts` graph
into `AletheProblem`. The terms remain owned by the frontend. Prepared replay
starts at a selected unit or the recorded closing fact. Its explicit stack visits
predecessors before users and its step cache lets later units cite existing
derivations. A source leaf refers to its original assertion occurrence. Projection
walks the original conjunction, preserving the sign of the selected formula.

The composed pilot uses congruence and Boolean equivalence to transport the
asserted inequality through both equalities. The Gaussian pilot uses signed
half-weights in opposite directions to derive the pivot equality before
substitution. Carcara checked both proofs against the original inputs in job 508156.
The standalone uM kernel accepted both challenge solutions. Carcara and the uM
elaborator rejected proofs with a corrupted substitution step or pivot weight. All five satisfiable premise controls returned SAT.
{download}`Pilot hashes and proof sizes <../evidence/data/qflra-native-auto-508156-pilots.json>`.

A solved equality can also rewrite an arithmetic atom inside a disjunction.
For native Auto collection, `SourceFacts::AtomRewrite` keeps the old and new
term IDs and the ordered defining equalities for that substitution. An equality
with a recorded derivation can be cited directly. Other equalities remain
conditions that the Boolean proof must establish. The Alethe
writer temporarily assumes each equality, applies congruence to the atom,
and discharges the assumption. A selected Boolean proof can use this
implication once it derives the equality. In job 508669, both disjunctions
contained `x + z ≤ 5`, with opposite signs for their other literal. With
`x = 2` and `z > 3`, Carcara checked the refutation and the kernel accepted
its solution. Guarding `x = 2` made the input satisfiable. Deleting the
discharged congruence step invalidated the original proof.

When a substitution leaves a single variable with nonzero coefficient, the
collector keeps the absolute coefficient used to isolate its bound. Job 508677
checked the two transports for `x + y + 2z ≤ 7` with `x = 2` and `y = 3`.
The proof uses weights (1, 2) to isolate `z ≤ 1` and (2, 1) to recover the
prepared syntax. Changing the first weight pair to (1, 1) invalidated the proof.
{download}`Original control verdicts and proof hashes <../evidence/data/qflra-native-auto-508677-controls.json>`.

An early closure can bypass LRAT when the graph supplies a root. Some early
contradictions at this pilot revision had no recorded root, and some selected
mixed clauses lacked premises for their rewritten atoms. The pilot retained
Off for public export until the later Auto qualification.

### Query-local preprocessing facts

Primo records original assertion occurrences in command order. Side assertions
introduced by the frontend do not consume an occurrence number. The query's
{download}`SourceFacts <../../src/smt/source_facts.cpp>` owns a graph of term IDs,
predecessors and rational coefficients. Occurrence numbers start at zero.
Repeated occurrences keep their positions in the source challenge. Each new direct occurrence becomes the lookup result for that
term. Earlier graph nodes retain their original occurrence numbers.

Primo chooses format v4 before LRAT selection, when a prepared unit matches
a recorded derived fact or the early empty clause has a recorded justification. Earlier versions describe inputs that uM reconstructs without
this graph. In v4 the new `facts` section follows `cnf` and precedes any
retained `theory` lemmas. Fact IDs start at one and refer to earlier rows.
`use` associates a zero-based prepared input ordinal with a fact. The ordinal
of the empty clause for a preprocessing contradiction is zero.

In the {download}`Gaussian qualification fixture <../../scripts/qualification/source_prefix/gaussian.py>`,
$x+y=3$, $x-y=1$ and $x+z\le5$ imply a bound that contradicts the fourth
assertion $z>3$. The following obligations explain the first prepared unit. The last two rows distinguish the convenient endpoint
$z\le3$ from the literal $(z+2)\le5$ that actually entered SAT.

```lisp
(facts
  (source 0) (source 1) (source 2)
  (linear (= x 2) (weight 1 (/ 1 2)) (weight 2 (/ 1 2)))
  (substitute (<= z 3) 3 4)
  (normalize (<= (+ z 2) 5) 5)
  (use 0 6))
```

A `source` row projects the indicated occurrence from the balanced conjunction
in the original challenge. The v4-aware challenge builder records the
assertion count. The proof follows the appropriate left and right conjunction
edges under the original guard. A `linear` row names equality facts and the
signed multipliers selected by the solver. uM scales and adds both sides
under that guard, then proves polynomial identities for the claimed variable
and definition. A multiplier that changes the resulting polynomial makes
the identity check fail. Dependent equations can admit more than one valid
combination. This rule verifies the combination supplied by Primo. The construction
uses rational congruence, equality transitivity and affine normalization.
It introduces no new kernel inference or axiom.

A `substitute` row cites a formula and the equality used inside it. The left operand of that equality must be a declared
Real variable with an occurrence under a supported operator. uM replaces it
in the indicated direction, proves congruence, and normalizes the result.
A `normalize` row applies supported affine and Boolean normalization and
a bounded Boolean equivalence check. A `close` row applies that check to
the conjunction of its two premises and false. For a selected
input with a `use`, the cited derivation must succeed and conclude the selected
literal or contradiction. Earlier Boolean, case and theory proof paths remain
available for inputs without an annotation.

The v22 producer handled single-variable substitution in a surviving
arithmetic bound, or one rewritten to false. The source assertion and all
row premises must already have graph references. Every replaced occurrence
must use the same known definition and the changed term must lack an existing
fact. The arithmetic canonicalizer can record a new, locally equivalent assertion whose
input already has a fact. For a frontend-folded false assertion, a separate
normalization row cites its original occurrence. At an early return Primo can cite a derived false or two complementary
facts, including a non-strict bound and the reverse strict bound. A v4 early
prefix requires a use for input zero and checks it directly. It emits
only fact rows reachable from annotated inputs. The checker validates references
and syntax, then constructs the transitive dependencies required by LRAT.
Rows from distinct selected inputs may be replayed more than once. Recording
depends on export mode. Ordinary solving does not allocate maps of proof weights.
General guarded projection, chains involving unrecorded rewrites and certificates
for all early contradictions remain open. The local rule basis is the Gaussian
inventory above and Reynolds et al., §§3.4–3.5, on congruence, arithmetic
scaling and polynomial normalization.

### Replaying a source prefix

For a single QF_LRA query, build the challenge from the **original** SMT-LIB
file. Run the following in the v15 uM checkout with Primo on the search path.

```sh
primo --quiet --preprocessing-mode=off --export-source-prefix proof.prefix problem.smt2
./build-axioms --fragment finitary axioms.umd
smt/build-lra-challenge axioms.umd problem.smt2 challenge.umd
smt/prove-lra challenge.umd proof.prefix solution.ump --source-prefix --cadical /path/to/cadical
./check-solution challenge.umd solution.ump
```

In `primo-source-prefix-v1`, the first formula under `bindings` denotes SAT
variable 1. Negative literals negate the corresponding formula. The first
`clause` under `cnf` is LRAT input 1 (printed as `input.0` in the prover log).
The collector in {download}`src/smt/cnf_export.cpp <../../src/smt/cnf_export.cpp>` asks `BooleanClausifier::sat_variable_terms` for an owning
snapshot of term IDs and serializes the formulas before that clausifier goes
out of scope. The uM prover compiles them in the original declaration
environment, writes the listed integers to CaDiCaL, and supplies a checked
theorem for each initial clause selected by the resulting LRAT trace.

For example, the source conjunction can contain both `(= x y)` and
`(not (<= x y))`. The real-equality bridge rewrites the first assertion to
the conjunction of the forward and reverse order bounds. Projecting the forward
bound supplies the positive unit clause. In the Boolean fixture the gate
denotes `(and a b)` and its negative literal together with positive `a` forms
a globally valid clause. The uM prover uses the Boolean library to justify
that clause independently of the source assertions.

The artifact `(primo-source-prefix-v1 (bindings (:early-false)) (cnf (clause)))`
requests a proof of contradiction from the source conjunction. Primo always emits
v1 on this path, even if lowering collected Real definitions earlier. uM first
tries bounded direct Boolean refutation, normalization of Boolean structure
and affine comparisons, and substitution of a directly asserted binding.
These attempts can finish without a SAT executable. The v20 source-CNF
fallback described below uses CaDiCaL when these attempts leave the
contradiction unproved.
On the ordinary export path without Real auxiliary definitions Primo emits version 1 for zero retained theory clauses and version 2 for a nonempty set. Version 3 records fresh Real definitions. The source reconstruction
can also fail on an otherwise valid Primo export when a needed clause uses an
unsupported transformation or exceeds the Boolean proof budget. A successful
source certificate requires the final kernel verdict `challenge proven`.

The reproduction script is {download}`scripts/qualify_source_prefix.py <../../scripts/qualify_source_prefix.py>`. The {download}`v15 recovery instructions <../../contrib/patches/micromath/source-prefix-v15/README.md>` identify the matching checker, including its `smt/LRA.md` guide and `smt/source-prefix.inc` implementation.

### Joining a Real theory clause to the source prefix

The design uses the Alethe specification, rules 11, 33 and 34. A positive
combination of the negated clause literals must cancel all variables and yield
a contradiction, including a positively weighted strict premise for a strict
zero sum. Weakening may add literals and reordering permutes their positions.

- Retain the query's actual SAT variable bindings. After optional core or MUS reduction (default `none`),
  append each retained conflict in order with its signed DIMACS clause and its
  closed Alethe derivation. Ordinary CNF inputs precede all theory inputs.
- At import, check every signed conflict literal against the conclusion at
  the same position in the original declaration environment. The prefix owns
  its SAT IDs and the arithmetic checker owns a separate literal table.
- After LRAT planning, use a source projection or Boolean theorem for a
  required ordinary clause and a global rational theorem for a required
  conflict. The checker must retain the witness symbols through replay.
  Scanning the signed clause mappings costs linear time in their output size.
- Require the original-source kernel verdict for a refutation using both
  mechanisms. Reuse an identical SAT suffix on a weakened source and test
  rejection of wrong weights and disagreement between the two literal tables.

The v2 document adds a `theory` section after the ordinary `cnf`. Each
`lemma` starts with its signed `clause`, followed by the Alethe steps for
that clause. The checker validates every included witness at import and builds
the global arithmetic theorems requested by LRAT. The version-1 reader in
the v13 queue remains suitable for files with the v1 header.

For example, the source assertions `x = y`, `y ≤ z` and `z < x` require
both parts. The source equality supplies `x ≤ y`. Summing the three bounds
with unit weights gives the strict contradiction `0 < 0`, which proves the
clause denying their conjunction. The mixed fixture has four ordinary clauses,
including the reverse bound from the equality, followed by that theory clause
at LRAT input 5. The companion disjunctive fixture needs two arithmetic
clauses. Both fixtures replay a fixed DIMACS and LRAT file under the original
guard, the conjunction of the original assertions. Removing the source equality or changing a multiplier must invalidate
reconstruction. The initial theory fragment is restricted to affine Real
inequalities. Additional source preprocessing can still exceed the supported
source projections and Boolean proof budget.

The {download}`collector <../../src/smt/cnf_export.cpp>` reconstructs theory clauses and the {download}`format writer <../../src/smtlib/conflict_spool.cpp>` serializes them. The {download}`v14 checker change <../../contrib/patches/micromath/source-prefix-v14/0015-Check-retained-Alethe-arithmetic-clauses-inside-an-o.patch>` implements v2 import and replay in `prefix_read` and `prefix_prove`.

### Equality substitution under QF_LRA preprocessing

The design follows the fixed-head congruence, symmetry and reflexivity rules
in Reynolds et al., *The Cooperating Proof Calculus*, §3.4. Primo's
{download}`substitute_solved_constants <../../src/smt/preprocessing.cpp>` can remove a defining equality during basic
preprocessing. With source assertions `x = y` and `x ≤ z`, for example, the
prepared input can contain only `y ≤ z` in place of these two assertions.

The checker recovers the equality and the assertion being rewritten under the same
original source conjunction. Match
the prepared target against a source clause, keeping unchanged subterms and
substituting one source equality in a consistent direction at changed leaves.
Lift those equalities through the common operators, then use the resulting
equality of formulas to transport the source assertion. For a positive asserted equality, the proof log gives the two source clause
indices. For a Boolean-forced equality it gives the rewritten clause index and
the equality’s index in the checker’s Boolean table. For example, `b ∨ x = y`
and `¬b` together prove `x = y` under the source guard. A SAT input ID acquires a theorem
only after this derivation succeeds. The fixed replay rejects removal or guarding of a necessary equality when the remaining source no longer implies it.


### Boolean definitions, Real conditionals and affine comparisons

The {source}`clausifier <src/smt/clausifier.cpp>` binds each SAT variable to its prepared formula. The sign of a clause literal determines whether the checker uses that formula or its negation.
For example, lowering a Boolean conditional can introduce separate gates for
`p ∧ q` and `¬p ∧ ¬q`. uM proves the gate clauses globally and checks the
rewritten root clause against a particular original assertion. Proving a
Boolean contradiction directly uses the conjunction of all original assertions.

A Real-valued conditional takes a different path. During {download}`lower_extended_terms <../../src/smt/preprocessing.cpp>`, the {download}`tactic context <../../src/smt/tactic.hpp>` borrows a pointer to a query-local vector owned by the {download}`export collector <../../src/smt/cnf_export.hpp>`. Each entry pairs the fresh constant’s ID with the ID of its defining conditional. The term manager owns both terms throughout preprocessing and export. At export, v3 lists definitions in dependency order before the
first SAT binding. For a nested conditional a definition can use an earlier
fresh name. These definitions consume no SAT IDs. The remaining formulas and
clauses use the same numbering and signs as v1/v2. During import each new
name must be fresh in the challenge environment and its definition must already
type-check as a Real conditional. The checker interprets each use as that
expression. In particular `c ⇒ v = a` follows from the semantics of
`v = ite(c,a,b)`. Its two order bounds may be used separately in LRAT.
The uM normalizer can use the resulting conditional as a rational variable
after proving that rational coercion fixes its value.

For affine normalization uM rewrites a non-strict comparison to
`a − b ≤ 0`, collects like terms with its exact rational calculator, and
decides constant bounds. Strict comparisons use the negation of the reversed
non-strict comparison. A positive change of scale requires a proved implication
in both directions, using the scale factor and its reciprocal. For example,
`2x + z ≤ 2y + z` yields the same normalized bound as `x ≤ y`. A global
tautology or an equivalence with a source clause supplies the ordinary LRAT
input. For an early-false export whose direct Boolean proof fails, this normalization can expose a contradiction under the original guard. A pass that simply drops a one-sided
Real constraint only needs the surviving clauses for the UNSAT proof.

The checker builds these equations on demand. A substitution match has a
4,096-visit budget per candidate and a 512-level recursion limit. The formula
pass expands up to 4,096 nodes and 256 levels per formula, leaving residual
subterms as Boolean atoms; Boolean proof search has its own budget. Arithmetic
proof cost also depends on coefficient size. In v15 substitution uses one
direct or Boolean-forced equation per transported assertion, in either
orientation. One side must match a declared Real constant, and the matcher recurses only through its supported operator heads. More complicated chains, new operators and other unrecognized
source derivations can still fail reconstruction. The source certificate is
complete for an individual input when the independent kernel accepts the
whole proof. Optional integer lowering, UF sort erasure and symmetry breaking
belong to other fragments or future experiments.

The substitution and gate proofs use the CPC fixed-head congruence and Boolean
reasoning described above. Rational normalization, conditional selection and
both scaling implications use the existing uM arithmetic library. The
{download}`qualification script <../../scripts/qualify_source_prefix.py>`
fixes the DIMACS and LRAT, removes or guards required facts, and corrupts
fresh names and definitions. The {download}`v15 checker queue <../../contrib/patches/micromath/source-prefix-v15/README.md>`
identifies the exact implementation and its recovery procedure. {download}`Patch 0016 <../../contrib/patches/micromath/source-prefix-v15/0016-Derive-Boolean-conditional-and-affine-preprocessing-.patch>` contains the substitution matcher, conditional and affine normalization, and checked source entailment.

### Qualification on generated and real inputs

With Primo `c3a6e99f` and uM `c768efc3`, the kernel accepted all 15 native
fixtures and one additional fixed-trace proof exercising weakening and
reordering. Removing a necessary premise invalidated both the saved proof
and a fresh attempt to prove the same obligations. Another 11 controls
altered a prefix or its theory evidence and the prover rejected each one.
Of 1,000 generated inputs, Primo and Z3 agreed on 498 SAT and 502 UNSAT
answers. All 502 UNSAT proofs passed the independent kernel.

On the nine declared UNSAT instances in `benchmarks/seeds/qf_lra_real`,
Primo and Z3 agreed on every answer. Five proofs reached the kernel and
passed. For the four gasburner instances the prover stopped at a needed
source clause. With automatic preprocessing, the first missing clause in
`prop3-1` was the unit `(not (< x_4 60))`. In `prop3-2` through `prop3-4`
it was `(<= x_4 x_1)`. The {download}`first gasburner input <../../benchmarks/seeds/qf_lra_real/gasburner_gasburner-prop3-1.smt2>` shows the original disjunction and its arithmetic branches. Disabling the repeated preprocessing round changed
which clauses needed justification and still left all four proofs open.
The {download}`run ledger <../run-log.json>` lists the exact obligations,
settings, negative controls and SLURM jobs.

### Closing the gasburner source clauses

The v16 uM prover closes the four open automatic-preprocessing proofs above
and their four counterparts with the repeated round disabled. For each
needed SAT input it first tries the existing proofs. If they fail, it can
select an original arithmetic conjunct and split its disjunction.
For example, one branch supplies `x₄ = 0` and `x₁ = 0`; another supplies
`x₄ = x₂` and `x₁ = x₂` after simplifying the affine operands. Each
branch establishes `x₄ ≤ x₁` through its own intermediate value. A guard
can use one separately asserted signed Boolean variable from the source
conjunct. The kernel checks the combination of both branches under the
original assertions before LRAT uses the resulting clause.

In a generated variant the preprocessor also used a common equality to
rewrite a **different** assertion. The v17 prover matches the source and
prepared assertion, derives both orientations of the order bound, and
transports the source assertion using the resulting equality. Weakening one
branch, or retaining only one direction of the equality, can admit a model.
The fixed controls check for that model with Z3 and require rejection of
both proof generation and the saved proof.

The {download}`v16 guide <../../contrib/patches/micromath/source-prefix-v16/README.md>` documents the first change. The local v17 queue includes the file inventory and the delta from v16. Both additions are bounded proof
searches. The {download}`qualification script <../../scripts/qualify_gasburner_prefix.py>`
fixes the DIMACS and LRAT, and the {download}`run ledger <../run-log.json>`
records the individual verdicts and proof sizes.

| Frozen input | uM v15 | uM v16 | uM v17 |
|---|---|---|---|
| Four gasburner cases, automatic and off (8 proofs) | Stopped on a needed clause in each run | Kernel accepted 8/8 | Kernel accepted 8/8 |
| One bound follows in both arms of a disjunction | Stopped at input 0 | Kernel accepted | Kernel accepted |
| Equality learned in both arms rewrites a separate assertion | Stopped at input 0 | Stopped at input 0 | Kernel accepted |

Each of the eight exported prefixes is byte-identical to the corresponding
v15 failure artifact. The {download}`revision comparison <../../scripts/slurm_compare_source_case_provers.sbatch>`
ran the older provers against the same challenge, DIMACS and LRAT as the v17 run.
In the default configuration the kernel now accepts all nine declared UNSAT
real seeds. In the 1,000-case fuzz gate, 509 SAT verdicts agreed with Z3 and
all 491 UNSAT verdicts agreed and had kernel-accepted source proofs.

### Ground comparisons and substitution in early contradictions

The local v19 uM producer reconstructs ground folds from the original QF_LRA
assertions. For example, an assertion of `(= 1 0)` yields an equation from
that predicate to false. The equation and the assertion establish the
contradiction requested by `:early-false`. CPC §3.12 describes ground
evaluation as a single equation. Alethe rules 84 (`eq_simplify`) and 90
(`comp_simplify`) give the corresponding
numeric equality and order reductions. Here the producer builds the equation
with uM's existing rational and Boolean theorems. In particular the challenge
encoding shares the values zero and one with false and true, so a gate imported
as Boolean equivalence uses its Boolean theorem. An original order atom can
activate the rational normalizer even when the problem declares no Real variable
and the certificate contains no theory lemma.

A source such as `(and (= t 0) (not (<= t 1)))` needs two premises.
Under the original assertion guard, uM projects the equality and the signed
bound. It uses congruence to transport the bound to `(not (<= 0 1))`,
then uses the ground equation to derive false. The same derivation works
with a reversed binding after equality symmetry. An equality inside a
disjunction supplies no such projection. The regression with
`(or (= t 0) (= t 2))` admits the model `t = 2` and must reject the
early-contradiction claim.

This fallback tries one directly asserted variable-to-numeral binding at a
time. It considers strict and non-strict bounds of either polarity whose two
operands become ground, including supported sums, products and quotients.
`prefix_ground_contradiction` shares a budget of 65,536 inner clause and
operand visits across the search. Each candidate uses the existing bounded
formula normalizer and congruence reconstruction. In the earlier group of 13
failed early contradictions, the two MetiTarski proofs used the binding step.
Three SAL windowreal proofs closed during formula normalization. Eight inputs
in that group still lack a derivation.
The {download}`regression driver <../../scripts/qualification/source_prefix/ground_rewrites.py>`
replays the controls and selects those 13 by failure class from the frozen
evaluation CSV. The {download}`run ledger <../run-log.json>` records the revisions
and outcomes.

### Reconstructing early contradictions from the original Boolean clauses

The SAL train-gate-controller inputs `tgc_io-safe-1` and `tgc_io-nosafe-1`
exercise a limitation of direct Boolean proof search. On both inputs v19
reported an unsupported shape in its direct attempt and exhausted its Boolean
proof budget after normalization. Both v1 prefixes carry the early-false
marker and one empty clause. Both original challenges have Boolean
refutations using zero arithmetic conflict lemmas. In each proof LRAT selects
13 clauses from the source assertions and 30 clauses from Boolean gate
definitions. The selected inputs suffice to derive the empty clause.

The v20 uM producer reuses its ordinary checked source clausification and LRAT
replay when the earlier proof attempts fail. This follows the division between
CNF proofs and Boolean resolution in CPC §§3.2–3.3. The producer constructs SAT variables for atoms and Boolean gates from
the original challenge. It proves each required assertion clause under the
source guard and each required gate clause as a Boolean theorem. The exported empty clause serves only as a request.
A satisfiable Boolean abstraction can leave a theory contradiction unresolved.
The {download}`TGC regression driver <../../scripts/qualification/source_prefix/tgc_replay.py>`
checks that deleting the safety property leaves a satisfiable formula, that
the kernel rejects the original proof on that weakened challenge, and that
the producer rejects an UNSAT exit accompanied by an empty LRAT file.

### Projecting a substitution premise from an original conjunction

In the two reduced negative-unit cases, the equality and the inequality are
children of one assertion. A source ordinal alone names their conjunction.
Primo can identify the children while it still has both the original syntax
and the term built from it. Follow positive written `and` nodes with at least two operands. For each child
record the left/right path in the original reader's tree (split an interval
of length n at floor(n/2)). Bind the path to the TermId returned when that
exact child finishes translation, before its enclosing constructor can fold
constants or discard duplicates. Stop when a path exceeds 4096 edges. The query owns the
paths until prefix emission. Traversal visits the written conjunction spine,
and temporary path storage is proportional to the sum of path lengths over
all enumerated source occurrences. The query keeps one path per admitted
projected TermId. Only reachable paths appear in the prefix.

A project row must cite an earlier theorem under the original assertion guard.
For each direction the proof producer must expose a binary Boolean meet and
derive the selected child under that same guard. At the leaf it must prove any
normalization to the printed target before substitution can consume the fact.
This specializes the Boolean reasoning in the cooperating proof calculus,
section 3.2, using the existing meet-elimination theorems. Neither the kernel
nor the source challenge needs another axiom. Check the two reduced negative
units, inspect selected facts, and corrupt an edge, a leaf and a premise.


The row syntax is `(project conclusion earlier-fact path)`. Facts have
one-based IDs. The unquoted path has 1–4096 letters from L and R. Only a
projection reachable from a clause use selects v5. See the [frontend
translation](../../src/smt/frontend.cpp), [fact writer](../../src/smt/source_facts.cpp)
and [uM prover patch](../../contrib/patches/micromath/conjunct-projection-v23/0027-Check-supplied-Boolean-conjunction-paths-in-v5-sourc.patch).

A written `let` contributes no Boolean edge. Both readers evaluate its
parallel bindings in the outer scope and return the body in the extended
scope. Visit the body at the same path. When that occurrence is a bound name,
follow its right-hand side in the scope that preceded the declaration.
Unused bindings supply no premises. A shared written right-hand side needs
one derivation, so visit its syntax once. Cap outward scope lookups at
100,000 per original assertion. Reaching the cap skips additional alias
expansion. This is proof enumeration, separate from normal term translation.
The frontend still records each conjunct's actual scoped translation. An
unused binding that contains a false equality must leave a satisfiable body
satisfiable. A nested binding that shadows a symbol must name the inner value
in the projected target.

### Several solved Real constants in one comparison

The solved-definition pass rejects a definition containing any other candidate
variable. For the accepted definitions this makes simultaneous substitution
equivalent to a sequence of single equality rewrites. During source export,
collect every replaced variable in the signed comparison and require a checked
equality for each. Replay the pass's own term reconstruction one definition at
a time, in stable variable order. Admit the sequence only if its final TermId
matches the actual pass result. For each changed intermediate, add a substitution fact or reuse an earlier
fact with that conclusion. Export only dependencies of used facts. The
single-variable path takes the pass's actual result directly. The uM producer checks each step with its existing congruence and
normalization operations under the original guard.

For a comparison containing k accepted definitions, reconstruction takes at
most k additional walks over the intermediate terms. Limit this proof-only
expansion to eight definitions per comparison. Ordinary solving uses its
single memoized walk. The [composition fixture](../../scripts/qualification/source_prefix/composed_substitution.py)
removes or guards each of two independently necessary source equalities.
Its malformed-prefix control gives the second substitution the equality used
by the first. In the positive case the replay log must show the second
substitution consuming the first. The [path fixture](../../scripts/qualification/source_prefix/conjunct_projection.py)
exercises the original conjunction, folded and nested forms, and lexical
scope.

### Residual clauses on the original challenge

The [reduction manifest](../evidence/data/qflra-v23-reductions/manifest.json)
records the source and reduced file hashes, the comparison with Z3, and the
first selected clause that v23 could not derive. The ddSMT runs used a
bounded search. Row 193 still exhibits a disjunction of two equality gates,
each written as opposing non-strict inequalities. Its source permits the
equalities in branches. Treating either branch as an unconditional equality
would be unsound. On rows 205 and 272 the first unsupported clause is a
positive comparison. Row 266 selects a bound on a generated Real ITE. The
first rejected clause locates the missing proof, but does not establish
which preprocessing pass introduced it. Reduced row 132 now checks with
the scoped source facts. See the [reduced inputs](../evidence/data/qflra-v23-reductions/manifest.json)
and the [per-input proof ledger](../evidence/data/qflra-original-proof-coverage.csv).

The [source-CNF replay](../../scripts/qualification/source_prefix/source_cnf_replay.py)
runs Primo with optional preprocessing off and exports an Alethe sidecar.
uM reads the original challenge, reconstructs the Boolean CNF and checks the
weighted arithmetic conflicts needed by the SAT refutation. Only a separate
successful kernel verdict on the original challenge enters the ledger.
A generated Real ITE name can prevent the arithmetic reader from reading
even an unused lemma. The [source-only filter](../../scripts/qualification/source_prefix/source_only_clauses.py)
drops whole lemma groups whose clause contains the generated-name spelling.
It keeps the remaining clauses, weights, weakening and permutation steps and
renumbers identifiers and their references together. A proof still needs a
refutation with the remaining groups. Missing conflicts can leave this
Boolean abstraction satisfiable.

#### Original comparison identities in a theory sidecar

The source-CNF prover splits supported Real ITE operands first. A binary
Real equality whose operands need no further ITE splitting gives it two
non-strict order atoms. Primo can fold a closed comparison while translating the input,
so its Alethe sidecar can omit the corresponding arithmetic fact. For a
signed comparison, write its exact affine form as `a.x <= b` or `a.x < b`.
When all coefficients vanish, emit a unit clause if that signed premise
contradicts rational order. For two premises with opposite proportional
coefficient vectors, use positive multipliers that cancel the coefficients.
Emit the negations of the premises if their combined right-hand side is
negative, or zero with a strict premise. These are instances of the weighted
linear rule already used by the Farkas exporter. The kernel checks the
concrete terms and coefficients. A syntactic match alone supplies no premise.

The [qualification producer](../../scripts/qualification/source_prefix/source_order_clauses.py) visits numeric terms in original assertions and
the two directions of Real equality. It evaluates parallel let bindings in
the enclosing scope. It groups signed rows by normalized coefficient vector
and considers pairs only in opposite groups. It keeps up to 4,096 distinct order atoms,
limits each expanded numeric expression to 256 nodes, and stops after
200,000 candidate pairs or 12,000 emitted clauses. The parser and recursive
walk still visit the input beyond those enumeration budgets. Unhandled terms and budget exhaustion
can leave missing clauses. Admission requires an independent proof of the
unchanged original challenge, followed by a changed-source negative control.

The [standalone fixture](../../scripts/qualification/source_prefix/source_order_controls.py) reproduces the terms, mutation and independent checks. SLURM 492767 required the new clause to close a constant strict comparison
and a scaled two-row conflict. Removing all offered clauses left the Boolean
problem satisfiable. Changing strictness made each original SMT problem
satisfiable, and reuse of the proof failed. Changing a positive multiplier
from 1/2 to 1/3 failed cancellation. In job 492731 the producer added
comparison clauses to 80 remaining original inputs. All 80 Boolean
abstractions were still satisfiable with the offered clauses. This generator
is a qualification experiment. See the [fixture receipts](../evidence/data/qflra-source-order-controls.json).

### Earlier v24 default result and open obligations

At Primo `71135a19` with downstream uM `a5bb7b04`, the default
source-prefix route checked **201 of 395** original UNSAT inputs in SLURM
492732. All 184 baseline inputs are included. The remaining 194 consisted
of 139 unsupported selected clauses, 51 proof-stage timeouts and four early
exits whose original Boolean abstraction was satisfiable. Dolmen separately
validated all 105 original SAT models on the same solver binary (492542).

At this v24 checkpoint, across configurations and prior revisions, **315 distinct
original UNSAT inputs** have a kernel-checked proof. All four early
contradictions have original-statement proofs through a supplemental route.
Their direct default derivations are still open. On the other 80 original
inputs the arithmetic sidecars and added closed or two-row comparison
clauses still left a satisfiable Boolean abstraction. The reduced disjunctive
equality, positive bound, and conditional-bound examples above identify
specific selected clauses for further proof production. Proving conjoined
premises in a fixed scope does not discharge a premise available on just one
branch. Optional nonconflicting interval bounds and the remaining unverified
inventory entries also remain open.

The [coverage CSV](../evidence/data/qflra-original-proof-coverage.csv)
gives the frozen source SHA, job, outcome and checked proof SHA by route.
`default` denotes the v23 alias array. `v24_default` denotes job 492732.
The [native replay receipts](../evidence/data/qflra-native-cnf-routes.csv)
record which alternate sidecar was used. The {download}`uM responsibility ledger <../../contrib/patches/micromath/QF_LRA-ledger.md>`
records the ownership choice for the optional Real definition input.

### Reproducing all 315 proofs on one build

Job 492819 reproduced **315 of 315 selected proofs** using Primo
`8c790d6c` and uM `a5bb7b04`. For each original input the
[confirmation driver](../../scripts/qualification/source_prefix/confirm_routes.py)
checked its path and SHA against the frozen manifest, selected a previously
successful route, exported new evidence, built the challenge from the
original SMT-LIB file and required the independent kernel verdict. The
315 include all 184 baseline inputs. The frozen default benchmark above
used a 30-second proof limit. This confirmation allowed 120 seconds for
proof production and 30 seconds for each other stage.

| Route chosen for confirmation | Original inputs |
|---|---:|
| Default source prefix, successful in the frozen v24 array | 201 |
| Original CNF with the preprocessing-off arithmetic sidecar | 60 |
| Same original CNF and sidecar, with fresh Real definitions | 42 |
| Default source prefix selected from the longer-timeout run | 9 |
| Source prefix with optional preprocessing off | 3 |

The [confirmation receipts](../evidence/data/qflra-confirmed-originals.csv)
locate the retained challenge and proof for each input under the cluster
workspace `primo-qflra-native-final-20261206/results`. Job 492820 passed
the two source-order fixtures, all 54 C++ tests and the Python suite (564
tests, two skipped). Of the 80 outstanding inputs, the frozen default run
rejected a selected source clause on 66 and reached its proof timeout on 14.

### Seeking missing arithmetic conflicts in the smallest original inputs

The smallest open input after job 492819 was `sal/pursuit/pursuit-safety-2.smt2`
(5,500 bytes). Start with the original Boolean CNF, Primo's preprocessing-off Alethe sidecar
and the closed and two-row order clauses. Import the Real ITE definitions
from the corresponding prefix. Seek an assignment satisfying this enlarged
Boolean abstraction. Registration can introduce additional branch atoms. For a registered comparison A,
append the globally valid Alethe conflict clause A or not A to a diagnostic
sidecar. In the native prover's DIMACS output its two literals identify the
variable and sign used for A. Check that they are opposites. This map is
local to that encoding. Give the signed comparisons from a SAT assignment
to Primo's existing [exact multiplier reconstruction](lra-conflict-certificates.md).
A valid witness cancels every variable and contradicts the right-hand bound,
including the strict zero case. Its positive-weight premises yield a clause
that excludes that assignment. Substitute the newly learned clause into
the next Boolean search. Bound the number of assignments and the sizes of
candidate sets. An assignment consistent on the available comparisons
establishes no UNSAT result.

Final replay uses the original challenge, the same Real definitions, the seed
sidecar and the learned Alethe clauses.
Discard the SAT model, the diagnostic clauses and their numeric IDs. uM
must generate a proof which the standalone kernel accepts. A satisfiable
source control must reject the old proof. The mathematical operations here
are the existing weighted conflict rule and lazy Boolean/theory check.

The maintained driver defaults to 512 learned clauses. It checks a
180-second search budget between SAT iterations. An individual assignment
has 30 seconds, weight reconstruction has 45 seconds, and capture and final
proof production each have 120 seconds. Kernel checking has 30 seconds.
A `verified` receipt requires the positive original-kernel verdict. The
changed-source experiment is a separate control.

The first prototype in SLURM 492962 checked original index 193, then
492963 checked the next ten original inputs in byte-size order. The
prototype used a 550-second loop budget, with a 110-second outer limit per
input in the second job. Its diagnostic wrapper copied the CNF and
returned status 10. The maintained wrapper forwards the actual SAT command.
Both use real CaDiCaL assignments for arithmetic refinement. Job 492965
replaced the final disjunction of equalities in index 193 with true and
updated the input's expected-status annotation. Primo and Z3 both returned
SAT, and the independent kernel rejected the original proof on this
changed challenge. The first control run, 492964, left the expected status
as UNSAT and Z3 reported a stale annotation.

The first eleven [size-ranked pilot receipts](../evidence/data/qflra-smallest-pilot.csv)
record original sizes, proof hashes and learned clause counts. The
[maintained driver](../../scripts/qualification/source_prefix/refine_source_cnf.py)
takes the original source, output directory, Primo, the `primo_source_witness`
executable, the uM build directory, the finitary axiom file and CaDiCaL.
Build the numeric adapter as an extra CMake target in the qualified SLURM
workspace. It invokes the existing exact multiplier solver on normalized
signed rows. Only the final independent uM replay decides acceptance.

SLURM 493088 reran the maintained driver on the first eleven originals with
Primo `db0cc059` and uM v24. All eleven proofs passed the independent
kernel. The [per-input receipts](../evidence/data/qflra-smallest-confirmed.csv)
identify the original, challenge, sidecar and proof by SHA-256. The 180-second
budget starts before export and capture and is polled between SAT iterations.

### Guided search on the original Boolean clauses

The maintained driver can use Primo's own QF_LRA search to select arithmetic
conflicts. `PRIMO_SOURCE_GUIDE=1` enables this mode in the size-ranked SLURM
array. It first captures the native DIMACS clauses and reads the comparison
registrations as above. It writes one SMT-LIB assertion per clause, omitting
the registration tautologies. Each registered variable denotes its source
comparison. Other DIMACS variables become fresh Booleans. The query also
contains the seed conflict clauses. Primo runs with optional preprocessing off
and exports the arithmetic conflicts it found while solving this query.

An exported atom can express the same signed half-space as an original
comparison with different syntax. For a nonconstant affine row
`a·x ≤ b` or `a·x < b`, choose the first variable in name order with
nonzero coefficient and divide the whole row by the absolute value of
that coefficient. Index the coefficients, right-hand side and strictness
together. Negation reverses the signs and exchanges strict and non-strict
bounds. When two keys match, the two positive reciprocal scales give the
weights for the two implications between their literals. The driver
renumbers each exported lemma group and its local premise references before
appending these implications. The [guidance implementation](../../scripts/qualification/source_prefix/source_cnf_guidance.py)
owns the temporary query, row index and name translation.

If the strengthened Boolean abstraction still admits an assignment, the
driver can select a smaller set of arithmetic facts for multiplier
reconstruction. Discard the seed, guide and marker suffixes. For each non-tautological native
clause, including encoding and gate clauses, skip it if an unmapped literal
already satisfies it. Otherwise retain its only true comparison when unique. Greedily cover the
remaining clauses with true comparison literals. Try the full assignment
when the smaller set yields no witness. The numeric adapter checks exact
rational constraints. The cube, the guidance query and its UNSAT answer
are disposable search data. Final proof production starts from the full
original challenge and independently checked Alethe conflict clauses.

For the three largest originals, the first 4,096 registered atoms left the
guidance query satisfiable. Before export, `PRIMO_SOURCE_CORE=1` can name
the assertions of a single query and ask Z3 for an UNSAT core. Only names
from that request may select assertions. Primo searches the selected
assertions, preserving their source order. The captured CNF and the final
challenge still come from the full input. In the successful runs Z3 chose
five assertions per file, from 199, 566 and 199 original assertions
respectively. These cores are search hints. Checking the proof on the
original file discharges the obligation without relying on Z3's answer.
Both guidance modes are opt-in qualification tools. The array permits 100
seconds for the guide export and 60 seconds for an optional core request.
Its model-refinement loop allows 2,500 learned conflicts and polls a
420-second budget measured from the beginning of the driver. Exported
conflicts and matching implications are counted separately from the 2,500.
A guide-only proof can finish before the loop starts. The greedy cover is
a search heuristic. Ambiguous bare signed numeral spellings that also name
a declared Real variable cannot supply matching implications.

The changed-source control in job 492965 checks the qualification boundary.
Job 493250 also doubled one weight in `lemma.405`, the first learned conflict
of the maintained run on index 193. The v24 producer rejected it because the
weighted variables did not cancel. This control tests the arithmetic check.
It does not establish that LRAT needed this particular lemma.


The registration pass accepts a positive `--max-term-nodes` value (array
environment `PRIMO_SOURCE_MAX_TERM_NODES`). Its default is 256. Count an
expanded candidate's comparison operator, arithmetic operators and leaves,
so `(< x y)` costs three nodes. Traversal still visits subterms of larger
expressions. Changing this limit affects registration. The seed order-clause
generator retains its own 256-node limit. Registration still caps the total
at 4,096 atoms and at 128 branch combinations per expression. Only the
caller and available resources bound an increased node limit.

For `miplib/vpm2-5.smt2`, the auxiliary query with 256-node registration
returned SAT. Job 493394 let registration consider candidates up to 4,096
nodes. The resulting guide supplied a proof for the complete original input.


### Qualification of all 500 frozen original inputs

Every original UNSAT input has a standalone kernel-checked proof. All 184
inputs verified at the v20 baseline are present among the 395. Separately,
Dolmen accepted all 105 original SAT models in SLURM 493174. The reports
are [per-input proof receipts](../evidence/data/qflra-frozen-unsat-proofs.csv)
and [per-input model receipts](../evidence/data/qflra-frozen-sat-models.csv).

The Primo binary and its multiplier adapter were built at `db0cc059`.
The maintained Python qualification implementation is `54aed170`.
The producer and standalone checker come from uM v24, `a5bb7b04`.
The original manifest, executable identities, limits and trial history are
in the {download}`run ledger <../run-log.json>`. These are proof and model
correctness results. They carry no runtime comparison or default promotion.

The first 315 proofs were regenerated in job 493176 using their recorded
routes. For the other 80 originals, choose the following settings for
`scripts/qualification/source_prefix/refine_by_size.sbatch`. Rank is by
original file size in the frozen 80-input manifest.

| Outstanding ranks | Arithmetic proof search |
|---|---|
| 1–11 | Default model-directed refinement |
| 12–74 and 76–77 | `PRIMO_SOURCE_GUIDE=1` |
| 75 | `PRIMO_SOURCE_GUIDE=1 PRIMO_SOURCE_MAX_TERM_NODES=4096` |
| 78–80 | `PRIMO_SOURCE_GUIDE=1 PRIMO_SOURCE_CORE=1` |

The [standalone replay](../../scripts/qualification/source_prefix/check_frozen_proofs.py)
reads the original manifest and the proof directories, checks each source
and proof hash, builds a new challenge from the full original file,
compares its hash with the producer's and requires the standalone
`check-solution` verdict. An earlier complete replay, 493398, used proof
directories from the size-ranked pilots and 493176. The final per-input
ledger identifies both the producer directory and independent replay
directory relative to `primo-qflra-refine-20261206/results`.

The exact route settings above were rerun in array 493411. The standalone
check of that array and the 315 regenerated proofs is recorded under 493435.

The direct default result remains 201/395 at the frozen 30-second proof limit
in job 492732. The original-CNF procedures provide an alternative for a
specific UNSAT input. A claim about a particular preprocessing rule still
requires a fixture in which that rule's evidence is emitted and consumed,
and a negative control. Direct default explanations for four early
contradictions, evidence for nonconflicting optional interval bounds, and
the remaining entries in the per-rule audit are separate implementation work.

### Nested conditionals and equality by cases

An empty input clause can be the only surviving clause after preprocessing.
When that clause has no recorded closing fact, the native writer reconstructs
the conditional obligations from the original assertions. It follows intermediate
equalities into nested Real ITEs. The inner guard can differ from the outer guard.

The equality bridge skips disjunctions with over 64 branches or over 200,000
branch/pair checks. For each Real equality it emits, it records a
path through the direct equations in each branch that needs transitivity.
During native collection, each branch owns an adjacency list alongside its
union-find. A breadth-first search recovers one witness per shared pair in that
branch. The query owns the resulting term IDs in `SourceFacts`. Each
`eq_transitive` clause contains the negated path equations and the positive
endpoint equality. SAT resolution combines those clauses with the original
Boolean facts. The final proof emits
only clauses reached by the refutation.

On SLURM, job 509190 checked 16 original UNSAT fixtures with Carcara and the
standalone uM kernel. Each changed input was SAT in Primo and Z3. Carcara
rejected each original proof on its changed input, and the kernel rejected its
solution on the changed challenge. Reversing the nested definitions or removing
a necessary transitivity step also failed Carcara and uM elaboration on the
original. Job 509188 exercised large-input solve-eqs with 10,001 extra
Boolean assertions, two Gaussian candidates and one large-input solve-eqs invocation
under the legacy selector.
The original challenge passed both checkers.

(native-auto-frozen-replay)=
### Replaying multi-premise resolution on the frozen QF_LRA cohort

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

### Written pivots and translated clauses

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

### Full QF_LRA evaluation with Auto preprocessing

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

### Three satisfiable local proof obligations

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

### Selecting source assertions after the compact term limit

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

### LassoRanker term-limit qualification, December 18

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

### Arithmetic witness reconstruction on vpm2-10, December 18

On `miplib/vpm2-10.smt2`, ordinary Auto solving had reported UNSAT
in 16.68 seconds. Export stopped during witness reconstruction after
82.81 seconds. The release repeat in job 527639 took 82.00 seconds
and stopped at the same stage. Core selection exhausted its five-second
budget and left 54,365 conflicts, including 52,403 with 85 premises.
In a GDB sample of the construction worker, 279 of the 434 stacks
after 25 seconds included a private tableau pivot.

The [adjacent-witness check](lra-conflict-certificates.md#rechecking-an-adjacent-witness-in-native-auto-export)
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

### Why the nine blending proofs time out during elaboration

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

### Qualification of adjacent witness reuse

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

### Sharing arithmetic proofs during elaboration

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

#### Results at the 600-second limit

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

### Exact products in downstream uM v38

Primo still exports the same Alethe files. The downstream elaborator
now reuses proofs of exact rational multiplication while checking an
Alethe body. The standalone checker and challenge builder are byte
identical to those used for v37. This change leaves the proof rules
and the kernel's acceptance criterion unchanged.

#### Which theorems survive a clause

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

#### Where reuse might help next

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

#### Elaboration after the empty clause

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

#### Comparison with v37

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

### Investigating the last kernel timeout on vpm2-10

The original `miplib/vpm2-10.smt2` challenge and its 161,843,354-byte
Alethe proof are fixed throughout this experiment. Job 529701 counted
177,614 commands, including 21,842 uses of `la_generic` and 137,284
resolution steps. The 20,188 native arithmetic steps form one contiguous
block from command 29,345 through 49,532. Another 128,082 commands
follow. The suffix in a name such as `lemma.31451` identifies the
captured conflict. To measure progress, count commands in the block
instead of treating the suffix as a row number.

#### Two opportunities for reuse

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

#### Measuring the two operations separately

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

#### Where the time goes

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

#### Correctness checks

Job 529706 passed the normalization, LRA, encoding and clause tests.
Job 529703 ran normalization, clauses and the `uart-15` control under
AddressSanitizer with leak detection disabled. Job 529704 rejected the
altered coefficient at `primo!e2e!s7629` because the weighted variables
did not cancel. With both tables enabled, the standalone kernel accepted
all 1,500 generated UNSAT proofs in job 529705. These checks cover one
real timeout and the controls. The other 646 real proofs were checked
with v38.

#### Why three arithmetic commands stand out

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

#### Certification with extended limits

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

### Retrying the 15 missing QF_LRA exports

**Carcara accepted all 15 proofs.** Together with the 647 proofs above,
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

#### What the 90-second limit covers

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

#### Why some successful exports still take minutes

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

#### Reproducing the deadline on the compute nodes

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

#### Independent kernel results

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

### How much of the exported lemmas can share a prefix?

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

### Incremental refutations of local prepared clauses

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

#### Reusing the common clauses in the 15 retried exports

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

### Full QF_LRA comparison of incremental local replay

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

#### Where reuse helped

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

#### Timeouts and independent checks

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

### Default local replay for QF_LRA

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

## Checking n-ary applications on the original files

For checked QF_LRA export, [`src/main.cpp`](https://github.com/MikolasJanota/primo/blob/3b12249c26c2dee34af8a8cae99408dc5b21a44a/src/main.cpp) opens the file in binary mode.
[`src/cli/checked_alethe.cpp`](https://github.com/MikolasJanota/primo/blob/3b12249c26c2dee34af8a8cae99408dc5b21a44a/src/cli/checked_alethe.cpp) takes a byte snapshot of the input stream.
Both source and prepared proof attempts go to Carcara against that
snapshot. The checker expands lets and definitions and allows Int/Real
subtyping. Publication requires exit zero and the single verdict `valid`.
The separate uM builder reads the original assertions and constructs the
challenge from their negated conjunction. Replay must identify each
assumption or prove the change of spelling. The kernel checks the
resulting challenge. Its verdict still depends on correct translation
from SMT-LIB to that challenge.

SLURM job 585133 compared source and proof hashes with the archived
manifests before checking, ran Carcara on the original paths, rebuilt
the uM challenges and checked the input hashes again. All 661 default
and 458 frozen records passed. These overlap in 185 source/proof pairs,
giving 934 pairs on 661 inputs. Every challenge matched a historical
digest for that source. The default triples match earlier kernel receipts.
The frozen proofs have separate v50 kernel results, including nine
retries. This audit reused those kernel results.
See the {download}`per-record audit <../evidence/data/alethe-original-audit.jsonl.gz>`.

The older UF diagnostic and oracle workflows had a different boundary.
[`uf_source_audit.py`](https://github.com/MikolasJanota/primo/blob/3b12249c26c2dee34af8a8cae99408dc5b21a44a/scripts/uf_source_audit.py) removed metadata and the final exit for legacy tools.
Carcara still read the original. [`uf_source_probe.py`](https://github.com/MikolasJanota/primo/blob/3b12249c26c2dee34af8a8cae99408dc5b21a44a/scripts/uf_source_probe.py) also tried dropping
unused sorts in a diagnostic. Such runs cannot establish that both readers
accept the original bytes. Native UF completion and replay use the original
path, as do Carcara and the independent challenge builder. Internally the
translator writes a private projection for Boolean replay after justifying
the changes in the proof. Checks of prepared fragments alone do not qualify
as original-file certificates.

Job 585381 counted applications with more than two operands in assertions
and definitions across 1,753 QF_LRA files. Among the operators surveyed,
632 files used wide `and`, 550 used wide `or` and 554 used wide `+`.
The groups overlap. Existing solver tests included ternary `<=` and
subtraction, but required rejection of a three-factor product.
They did not establish end-to-end proof coverage.

The [v52 test driver](https://github.com/MikolasJanota/primo/blob/5727035d9d940b75e5c35016fb333bd9f06c8126/scripts/qualification/source_prefix/check_nary.py)
pairs SAT and UNSAT at arities three and four. It checks original bytes
after each process. Job 585493 used Carcara 1.1.0 at `819f309` and the
v52 uM reader. Ordinary Primo and Z3 agreed on all 108 cases.

| Logic | SAT without proof | UNSAT accepted by both | UNSAT blocked at Carcara |
| --- | ---: | ---: | ---: |
| QF_LRA | 34 | 22 | 12 |
| QF_UF | 20 | 18 | 2 |

Both logics failed on wide `xor`. LRA also failed on all four ordered
relations and division. The isolated tests in jobs 584865 and 585379
show that this checker rejects `nary_elim` for those operators. The
division example also failed arithmetic checking without elimination.
LRA stops at checked export, before uM replay. Both UF exclusive-or
proofs passed uM alone. The v52 driver exited unsuccessfully on these
14 cases and kept the failure directories. Thirty mutations of proof
steps were rejected. See the {download}`case results <../evidence/data/nary-core.jsonl.gz>`
and record `2026-12-22-nary` in `docs/run-log.json`.

### Stock Carcara with standard assumption spellings

With Primo `d5381dce` and the v53 uM reader, all 14 failures above
are resolved on the **same 108 inputs**. Each input hash matches its
v52 record. Neither the Carcara executable nor the uM kernel changed.
The standard Carcara check used here allows equivalent spellings when
matching assumptions. This result does not cover its stricter
`--elaborated` mode.

| SLURM job | Logic | SAT without proof | UNSAT checked by Carcara and uM |
| --- | --- | ---: | ---: |
| 586056 fixed | QF_LRA | 34 | 34 |
| 586056 fixed | QF_UF | 20 | 20 |
| 586062 generated | QF_LRA | 510 | 490 |
| 586062 generated | QF_UF | 503 | 497 |

The {download}`v53 test driver <../../scripts/qualification/source_prefix/check_nary.py>`
uses arities three through eight for generated cases. It now includes
exclusive or and ordered comparisons and requires proof checking for
division too. This changes the sample relative to v52. All 66 generated
UNSAT division cases passed both checkers. In the fixed suite both
checkers rejected a wrong multiplier in each division proof. Job 586059
also checked three damaged assumptions, requiring Carcara to reject
each at the assumption step.

See the {download}`fixed cases <../evidence/data/stock-nary-matrix.jsonl.gz>`,
{download}`generated cases <../evidence/data/stock-nary-generated.jsonl.gz>`
and the [proof construction](../implementation/frontend.md#matching-the-standard-spelling-of-an-assumption).
The run record is `2026-12-22-stock-nary`.
