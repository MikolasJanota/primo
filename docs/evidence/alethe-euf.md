# Equality proofs from the original assertions

If two objects are equal, applying the same function preserves equality. Turning that observation into a proof requires tracking the exact assumptions, including the gates introduced by clausification. The v45 audit below measured the limits of a separate source reconstruction workflow. Later sections extend the accepted syntax.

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
`N` maps to the native symbol `cl(N+1)`. This v12 route left the original source-to-CNF derivation open. See the {download}`v12 recovery and handoff <../../contrib/patches/micromath/alethe-real-uf-v12/README.md>`.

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
[LRAT design](alethe-format.md#optional-complete-alethe-output-from-lrat), it traverses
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

(cert-original-source-coverage-on-smt-lib-qf-uf-v45)=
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
