# Which preprocessing steps need a proof?

Suppose substitution removes a variable from every prepared clause. A checker reading the original assertions still needs the equality that licensed the substitution. This chapter inventories those obligations and follows the transition from the first experiments to the native Auto exporter.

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

(cert-source-audit-of-qf-lra-preprocessing)=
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

(cert-original-qf-lra-reader-inventory)=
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

(cert-source-reader-after-v35)=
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

## Preprocessing in the public native Alethe exporter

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

### Strategy guards for the native Auto development configuration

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

### Native replay implementation checklist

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

### Native replay of selected preprocessing facts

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

## Query-local preprocessing facts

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
