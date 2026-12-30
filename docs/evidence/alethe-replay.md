# Replaying complete Real proofs in the kernel

The export command produced 395 checked proofs in the frozen cohort. Could an independent kernel check the same proof files? Follow the reader from assumption matching through rational arithmetic and resolution to the {ref}`complete replay <frozen-real-kernel>`.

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
The v27 reader still lacked [scoped discharge](#scoped-boolean-and-equality-inferences).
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

(cert-written-shapes-in-the-default-qf-lra-corpus)=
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


(cert-qualification-of-the-smaller-proofs)=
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
