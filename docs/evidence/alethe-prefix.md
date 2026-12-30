# Reconstructing clauses from a source prefix

A prefix binds each SAT variable to a formula. Work through the first source projections, then follow equality substitution and conditionals to the point where a missing arithmetic lemma can leave the Boolean problem satisfiable. The commands here refer to the named historical builds.

## Replaying a source prefix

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

## Joining a Real theory clause to the source prefix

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

(cert-equality-substitution-under-qf-lra-preprocessing)=
## Equality substitution under QF_LRA preprocessing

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


## Boolean definitions, Real conditionals and affine comparisons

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

## Qualification on generated and real inputs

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

## Closing the gasburner source clauses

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

## Ground comparisons and substitution in early contradictions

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

## Reconstructing early contradictions from the original Boolean clauses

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

## Projecting a substitution premise from an original conjunction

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

## Several solved Real constants in one comparison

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

## Residual clauses on the original challenge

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

### Original comparison identities in a theory sidecar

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
