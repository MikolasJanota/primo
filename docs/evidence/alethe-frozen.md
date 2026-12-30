# Closing the first 500 Real inputs

The first frozen cohort contained 395 UNSAT queries and 105 SAT queries. The first part follows the independent kernel proofs. The second follows complete Alethe production for the same UNSAT queries. The routes reached full coverage in separate experiments.

## Earlier v24 default result and open obligations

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
equality, positive bound, and [conditional-bound examples](alethe-prefix.md) identify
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

## Reproducing all 315 proofs on one build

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

## Seeking missing arithmetic conflicts in the smallest original inputs

The smallest open input after job 492819 was `sal/pursuit/pursuit-safety-2.smt2`
(5,500 bytes). Start with the original Boolean CNF, Primo's preprocessing-off Alethe sidecar
and the closed and two-row order clauses. Import the Real ITE definitions
from the corresponding prefix. Seek an assignment satisfying this enlarged
Boolean abstraction. Registration can introduce additional branch atoms. For a registered comparison A,
append the globally valid Alethe conflict clause A or not A to a diagnostic
sidecar. In the native prover's DIMACS output its two literals identify the
variable and sign used for A. Check that they are opposites. This map is
local to that encoding. Give the signed comparisons from a SAT assignment
to Primo's existing [exact multiplier reconstruction](../leads/lra-conflict-certificates.md).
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

## Guided search on the original Boolean clauses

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


## Qualification of all 500 frozen original inputs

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

## Nested conditionals and equality by cases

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

`SourceClauses` in `scripts/qualification/source_prefix/complete_source_clauses.py` owns the term and clause tables for one input. Its proof rules follow Barbosa, Fleury, Fontaine and Schurr, *The Alethe Proof Format*, in particular rules 3–7, 9–13, 34, 48–68 and 79. Its backwards selection of positive LRAT dependencies follows the [text LRAT replay design](alethe-format.md#from-primo-to-the-um-kernel). [Alethe specification](https://alethe-proofs.github.io/specification.pdf)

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
