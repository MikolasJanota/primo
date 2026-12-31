# Composing UF symmetry restrictions

Start with [the symmetry chapter](../reference/certificate-symmetry.md)
for a worked example of why the proof must cover the excluded choices.

**The composition guard and its paired evaluation are complete.**
The separate [adjacent-exchange examples](#uf-exchange-examples) exercise
an experimental proof writer. The {ref}`v61 replay <uf-object-replay>`
checks these examples through the independent kernel.

The guard is implemented and qualified in `59d81fee`; the
[full SMT-COMP comparison](../evidence/euf-performance-fixes.md#completed-120-second-comparison)
checks 8,424 timing rows and all 4,020 selected SAT models. This page preserves
the repair's original proof and implementation checklist. The comparison is
not a whole-branch comparison against `main`; current integration readiness is
tracked in [the merge checklist](../work/merge-readiness.md).

The follow-up exposed `SEQ/SEQ004_size7.smt2`: both frozen `13230b6d` and prior
candidate `6e53a710` returned UNSAT on this SAT input. The repair and a separately
corrected comparator replace those known-wrong experimental identities.

## Paper basis and implemented subset

Déharbe, Fontaine, Merz and Woltzenlogel Paleo, *Exploiting Symmetry in SMT
Problems*, CADE 2011, §3 Theorem 5 and Lemma 6, §4 Algorithm 1 and Theorem 7
{cite:p}`deharbe2011symmetry`, is the primary basis. The relevant sections were
read before preparing this repair. Algorithm 1 changes its working formula as
restrictions are added; the invariance check for each later constant set must
therefore account for the earlier restrictions.

Primo retains its existing finite-domain candidate recognizer, syntactic
cycle/swap invariance test, fixed terms, and value-precedence or weaker exclusion
restrictions. This repair does not introduce graph-automorphism detection,
moving-term restrictions or a new completeness claim.

## Failure and proof obligation

Let $\varphi$ denote the input conjunction, and let $S$ be the conjunction of
restrictions already generated. An eligible constant permutation $P$ must preserve
both $\varphi$ and $S$. Checking only $\varphi$ can justify each group separately while their
combined restrictions remove every model. Overlapping sets make this visible,
but mere disjointness of the value sets would not suffice when fixed terms
mention constants from another set.

For a concrete SAT example, take three distinct values $a,b,c$ and a function
$f$ whose values on these constants form a permutation with no fixed points.
The cycle $f(a)=b$, $f(b)=c$, $f(c)=a$ is a model. After forced disequalities
simplify the domains, the candidates use the overlapping value sets
$\{b,c\}$, $\{a,c\}$ and $\{a,b\}$. Independently fixing the first value of each
set can impose incompatible two-cycle or repeated-image requirements.

The repair checks the original assertions as before, then checks the already
generated restriction vector against the same cycle/swap permutations. If both
conjunctions are invariant, so is $\varphi\land S$. For the weaker prefix exclusions, Theorem 5 preserves satisfiability.

The default value-precedence clauses need a separate canonical-renaming argument.
In any model of $\varphi\land S$, scan the fixed terms in their `TermId` order and
label the distinct group values by their first occurrence in that sequence.
Ignore term values outside the group and assign unused labels arbitrarily at
the end. The named group values are distinct, so this is a permutation. Changing
only those constant interpretations leaves every fixed term's value unchanged;
invariance preserves $\varphi\land S$. The first occurrence of label $c_i$ has at
least $i$ earlier distinct occurrences, so it cannot occur before position $i$.
For $i>0$, label $c_{i-1}$ occurs earlier. Consequently the renamed model satisfies
both the prefix exclusions and every guarded precedence clause. This proves
satisfiability preservation for the default mode as well.

Induction over accepted groups therefore establishes that the final conjunction
has a model exactly when the input does, in either mode. The separate
checks are a conservative implementation of Algorithm 1's evolving-formula
precondition; they avoid rescanning the original formula merely to append the
small restriction prefix to it.

## Implementation checklist

- [x] [UfSymmetryBreaker::break_symmetries](https://github.com/primo-solver/primo/blob/59d81fee55ae861ea7fe022b5602450013a57cd0/src/smt/preprocessing.cpp#L5202) owns the
  growing [UfSymmetryBreakingResult::constraints](https://github.com/primo-solver/primo/blob/59d81fee55ae861ea7fe022b5602450013a57cd0/src/smt/preprocessing.hpp#L452) vector of stable `TermId`s.
  Each new group must preserve the conjunction represented by that vector
  before any restriction is appended.
- [x] The invariance helper reads the term manager without mutation. No borrowed
  term node or child range survives the later term-constructing emission calls.
- [x] Record a separate rejected-prior-constraints count, published through a
  [typed statistics key](https://github.com/primo-solver/primo/blob/59d81fee55ae861ea7fe022b5602450013a57cd0/src/util/statistics.hpp#L77),
  [published by the tactic](https://github.com/primo-solver/primo/blob/59d81fee55ae861ea7fe022b5602450013a57cd0/src/smt/preprocessing_tactics.cpp#L426).
  Existing rejection totals retain their broad meaning.
- [x] Exercise both value-precedence and weaker exclusions, plus the default
  preprocessing route that exposes reduced overlapping domains.
- [x] Keep a newly written three-value regression and replay the original
  147,946-byte competition input; validate all successful SAT models separately.
- [x] Build, native/ASan tests, fresh generated and real-seed UF gates, lint,
  static review and documentation qualify the exact repaired source before any
  resumed broad benchmark. The known-wrong old baseline cannot qualify as a
  performance comparator without its own correction or replacement.

The additional guard makes at most one extra invariance check per candidate
that passes the original-formula check, over the restrictions accumulated so
far. This retains the existing canonical-key implementation's allocation and
bit-cost limitations. Reduced symmetry coverage is permitted; removing a SAT
orbit is not.


## Qualification and comparison boundary

The {download}`candidate qualification <../../benchmarks/euf-smtcomp2026-20261118/symmetry-candidate-qualification.json>`
binds the helper-built native binary, source, exact option profiles, audit
receipts and model coverage. Native tests pass all 49 groups and 391 Python
tests; ASan passes all 49 native groups. There are 6,978 passes and 22 timeouts
among 7,000 fresh generated cases across the five ground logics, with UF also
checked under strong preprocessing and the weaker symmetry rule. The 129
regression measurements pass. Real-seed mutation checks pass 2,132 of 2,142
inputs; ten native timeouts remain unsolved. Both previously failing inputs
are included among the UF mutation seeds.

A separate targeted generator checks 3,000 cases across the three UF profiles.
All pass against Z3; the new guard activates on all 1,500 SAT cases. Dolmen
accepts all of those models, all eight focused SAT replays, and all 6,901 SAT
models/queries selected by the broader gates: 8,409 total. No wrong answer,
crash, invalid model or unexplained disagreement was found in this scope.
Whole-tree clang-tidy and include-cleaner each cover 141 translation units;
880 and 407 distinct advisories remain, respectively, with no new normalized
diagnostic signatures relative to `6e53a710` and no unused-include gate failure.
These are completed scans with findings, not a warning-free claim.

The old comparison baseline is known wrong and cannot be reused unchanged.
The {download}`correctness-only comparator patch <../../benchmarks/euf-smtcomp2026-20261118/baseline-correctness.patch>`
applies to `13230b6d`. It adds this guard and its tests/counter, plus the same
mixed-component complete-fact filtering repair already present in the current
candidate. It excludes the EUF mechanical optimizations being measured.
The {download}`comparator qualification <../../benchmarks/euf-smtcomp2026-20261118/baseline-qualification.json>`
records its separate helper build, 49 native groups, 369 Python tests and 49
ASan groups. Fresh broader gates yield 6,979 generated passes, 20 timeouts and
one confirmed integer branch-limit unknown; 129 regression measurements pass.
The 2,151 mutants yield 2,149 passes and two native timeouts. Its three targeted
UF profiles pass all 3,000 cases, and its separate model stage accepts 8,558
SAT models/queries including the eight focused replays. No wrong answer, crash,
invalid model or unexplained disagreement was found in this scope.

The {download}`restarted protocol <../../benchmarks/euf-smtcomp2026-20261118/protocol-repaired.json>`
freezes both corrected native identities for the full selection. This compares
the subsequent EUF changes with the corrected `13230b6d` baseline; it does not
measure the entire branch against `main`. Qualification of this repair does not
certify the full branch for merging.

## Proof design for adjacent exchanges

The test driver implements a flat clausal subset of this design. The
[CLI exporter](../reference/certificate-symmetry.md#which-writer-should-i-run)
accepts three patterns, including a projected conjunction with one exclusion. The argument below
uses the evolving formula of §4, Algorithm 1 and Theorem 7, and the generators
of §3, Lemma 6 {cite:p}`deharbe2011symmetry`. Theorem 5 renames a model.
The two applications of a closed refutation below are a separate Primo design.

### Inputs and proof order

At entry to an accepted group, let $\psi$ conjoin the assertions and all earlier
groups' restrictions. Require proofs that $\psi$ entails pairwise distinctness of
the ordered values and that $\psi$ implies its image under each required adjacent
exchange. The detector's cycle and swap tests motivate the latter obligation.
For example, conjugating the first swap by powers of the cycle produces every
adjacent swap. A successful detector comparison alone supplies no proof step.

Index fixed terms and the $d$ values from zero. A fixed term contains none of this
group's values, so the exchanges leave it unchanged. Use the following rows
in increasing $i$ and **decreasing** $j$, for $1\le j<d$.

* If $j>i$, take $B_{ij}$ to be $t_i\ne v_j$.
* Otherwise take $B_{ij}$ to be
  $t_i=v_j\Rightarrow\bigvee_{k<i}t_k=v_{j-1}$ in precedence mode.
  Omit this entry in the weaker mode.

These are the sets produced in {certsource}`preprocessing.cpp <src/smt/preprocessing.cpp#L3142>` by
`add_value_precedence_constraints` and `add_paper_symmetry_constraints`.
In the latter, each fixed term contributes no used values and the loop marks
one additional value per row until exhaustion. Keep the solver order intact.
A proof record should index the query's stable `TermId`s by group and row,
with a prefix length in proof order, and reference the original domain and
disequality witnesses. If `add_unique_symmetry_constraint` suppresses a
duplicate, supply the earlier occurrence when reading this logical prefix.
The term manager must outlive all such references. The order needs $O(md)$
entries for $m$ terms, with up to $O(m^2d)$ guard occurrences if expanded.

### One discharge

Use the [same notation as the certificate construction](../reference/certificate-symmetry.md#from-a-restricted-refutation-to-a-proof-of-the-input).
Number the restrictions of the current group in proof order. At step
$\ell$, let $B_\ell$ be the entry $B_{ij}$ and let $A$ conjoin the
preceding entries of this group. Thus $\varphi_{\ell-1}=\psi\land A$
and $\varphi_\ell=\varphi_{\ell-1}\land B_\ell$, with $\varphi_0=\psi$
at group entry. Let $P_\ell$ exchange $v_{j-1}$ and $v_j$.

Discharge the assumptions of the refutation of $\varphi_\ell$ and
universally quantify the interchangeable object constants of all groups
together. Use one fresh parameter per distinct symbol of its original
sort. Keep functions and predicates fixed. If $B_\ell$ holds, the
identity instance closes the branch. For the exchanged instance we need

$$
\varphi_{\ell-1}\land\neg B_\ell\models
P_\ell[\varphi_{\ell-1}]\land P_\ell[B_\ell].
$$

1. Failure gives $t_i=v_j$. Distinctness gives $t_i\ne v_{j-1}$, proving
   $P_\ell[B_\ell]$ even when the guard is empty.
2. For an exclusion, every $k<i$ has $k<j-1$, so both labels were excluded
   in that row. For a guarded entry, failure excludes $v_{j-1}$ at every
   earlier position. An earlier $v_j$ would violate its exclusion or require
   an even earlier $v_{j-1}$. Thus both labels are absent in either case.
3. Every equality test in earlier rows therefore retains its truth value,
   including tests in guards. In the current row, preceding entries test
   higher values. Their guards mention only earlier positions. This proves
   $P_\ell[A]$. For example, when discharging $(2,2)$, the already discharged entry
   for $(2,1)$ is outside the prefix. Reversing the order at row zero would
   already fail on $t_0=v_2$ since swapping down would violate $t_0\ne v_1$.
4. Use the group-entry invariance proof for $P_\ell[\psi]$. This preserves earlier
   groups **as a conjunction**, even if a swap moves their terms or permutes
   their clauses. Overlapping symbols must share the same substitution.
   Invariance of the original assertions alone would leave a missing premise.

Apply the exchanged instance and resolve the branches. Retain the resulting
closed theorem for the next discharge in reverse order, crossing group
boundaries only after removing the entire current group. This costs two
instances per restriction plus the final specialization. Missing witnesses
or a failed invariance derivation must block this route.

### Bounded check

Run `python3 scripts/check_symmetry_discharge.py`. For two through five
values and one through five terms, it enumerates all sequences of labels
plus one outside class in both modes. It checks each satisfied prefix through
the first failure and reevaluates that entire prefix including the failed
entry after exchange. A separate check enumerates the eight subsets of
three labels excluded at one term by a prior conjunction and tests whether
exchanging the last two labels preserves that conjunction. These small
checks exercise the order and a limited overlap example. They do not
validate the detector, proof serialization or replay.

### Detector records and checker probe

With `UfSymmetryBreakingOptions::record_proof` enabled, the result owns
a vector of `UfSymmetryGroupProof` records. The default leaves the optional
vector disengaged. During recognition two temporary maps retain the
disequality conjunct for each pair in canonical order and the winning disjunction
for each candidate. These are terms from the detector input. A caller
that has already rewritten the assertions still owes a derivation from
the original input. Each group copies the IDs for its terms, domains and
pairwise disequalities. Each `UfSymmetryRestriction` stores the formula,
row, column, guard flag and whether insertion succeeded. Only this record
vector is sorted into proof order, taking $O(r\log r)$ time for $r$
restrictions. The solver keeps its existing order. The preprocessing unit
test reconstructs each recorded formula in both modes.

The files `tests/fixtures/symmetry/specialization.{smt2,alethe}` exercise
a proof-local unary definition, nested discharge inside a sorted binder,
and specialization at a constant whose image under a function has another
sort. Run `carcara check specialization.alethe specialization.smt2` in that
directory. This checks the syntax needed for specialization independently
of the detector. It does not establish native uM replay or connect the
records to a restricted refutation.

### Restricted refutation boundary

The internal `collect_restricted_uf` function passes the same frontend and its
assertion IDs to the detector and to `check_sat_frontend_export_once`. It appends
the unique constraints, disables further preprocessing and runs one UF search.
`CnfConflictCollector` copies signed theory clauses in callback order into
`AletheProblem::uf_conflicts`, checking each variable against the positive
term binding. The stored input clauses come first in `RestrictedUfProof`,
followed by those conflicts. The LRAT callback receives that sequence once
on UNSAT. Only conflict IDs in the returned slice go to `AletheEqualityWriter`.
The explanations use the fresh parameter names described below. Term IDs remain valid
only while the frontend lives.
This costs one additional linear pass over the collected conflict literals
and one copy of their integers. A SAT or inconclusive result must never
produce a refutation. This boundary alone leaves the source-to-clause
derivations, sorted abstraction and discharge to the proof writer.


The predicate test in `tests/unit/alethe_lrat_tests.cpp` uses a choice of
two objects, each satisfying a predicate denied at the chosen term.
It requires a congruence step, checks that deleting all theory clauses
makes the Boolean problem satisfiable, and removes the denial as a SAT
control. This test requires the incremental RUP backend. The public
experimental exporter still uses its existing restricted patterns.

### Checking a restricted clause slice

For the clausal subset, make a single temporary assumption containing the
conjunction of detector inputs and emitted constraints. Index conjuncts
by their signed variable vectors. A positive binding denotes the exact
term, and a negative literal contributes one outer negation. Match the
whole vector, including order and multiplicity. For every cited input,
project its conjunct with `and`, then use `or` or `implies` where required.
Use the selected `lemma.N` references for theory clauses. Finish the
LRAT slice before discharging the single assumption. This yields a
negated guard. It cannot prove the original input until every restriction
is discharged. Require at least two roots and a positive binding
for an implication antecedent used by the `implies` rule. Reject unmatched
cited clauses, including unsupported gates.
This design needs a linear number of variable bindings and clause entries,
plus the ordered map lookup cost and the size of the rendered slice.


For a stand-alone check of the fragment, redirect the output of
`primo_alethe_lrat_tests --print-restricted` to a temporary proof and run
`carcara check --strict-parsing` with that proof and
`tests/fixtures/symmetry/restricted-predicate.smt2`. This fixture explicitly
asserts the restriction. It tests the inner refutation only.

### Abstracting restricted constants

For the closed theorem, collect the union of accepted value IDs in
first-group order. Choose a fresh name at each ID, avoiding the input
signature, and use the constant's declared sort in the binder. Pass the
same name map to the ground printer for guard projections, LRAT variables
and equality explanations. This is simultaneous substitution at constant
leaves. Functions and predicates retain their declared interpretations.
No term node or user symbol is modified. The map needs one entry per
abstracted constant and must remain live through printing.

After closing the guard scope, derive equality of the negated guard with
true. Close the surrounding `bind` scope and simplify the universal closure
of true, as in the existing independent-pair exporter. Specializing the
result at the original constants must recover the exact ground negated
guard. This identity test checks scope and sorts before trying an exchange.

Collection rejects Boolean values and nonconstant parameters. Rendering
requires a nonempty parameter list. The identity instance restores the
original names. Carcara checks the substitution when run on the emitted
fragment. The renderer does not check its own output.

### Clause-level discharge checklist

For clausal inputs the intended implementation follows the preceding
argument one restriction at a time. Keep the base theorem label and
quantified formula. Each new scope binds fresh object parameters, assumes
the shorter conjunction, and obtains its units by projection. An identity
instance and `and_neg` yield the negation of the current restriction.
Use `not_or` and `not_not` to obtain the failed equality and negative guard
literals. For a guarded entry resolve each earlier guard with the proved
absences. For an exclusion use the earlier exclusion units directly.

To prove the current term differs from the predecessor, assume equality,
apply `symm` and `trans` to the two equalities and contradict the distinctness
unit. Close that local scope before using the disequality. In earlier rows,
use an absence unit to reintroduce a swapped guarded restriction with
`or_neg`. For an affected guard with unchanged antecedent, first eliminate
all old guard literals by resolution. Recover the exchanged group-entry
conjunction by matching its projected units, reversing equalities and
reordering disjunctions as necessary. Refuse unmatched images. Apply the
exchanged instance and close the shorter theorem using the same binder
construction. See the Alethe rule catalogue, especially rules 5, 31,
112 and 113 in Barbosa, Fleury, Fontaine and Schurr,
[*The Alethe Proof Format*](https://alethe-proofs.github.io/specification.pdf).

The internal `Exchange` writer in {certsource}`alethe_symmetry.cpp <src/smt/alethe_symmetry.cpp#L446>` implements
this checklist for flat clausal inputs. It borrows the immutable proof
record for one call and indexes its restrictions in prefix order. A
theorem label and quantified formula survive each scope. The writer
currently repeats the prefix in successive formulas and can take quadratic
space in the number of restrictions even for bounded-size clauses.
Duplicate restrictions, unsupported gate clauses and permutation images
requiring general congruence over reordered subformulas are outside this
subset. Use `primo_alethe_lrat_tests --exchange FILE` or `--weak FILE`
to print an unchecked test candidate. Check it against the same file with
Carcara. These test modes use the incremental RUP backend for the LRAT
trace and never install a proof through the public CLI.

Equality reversal applies to standalone equalities and disequalities.
Disjunction reordering requires distinct target disjuncts and matching
literal text. The `--exchange` mode enables precedence and `--weak` uses
exclusions only. Both print `sat` for satisfiable inputs. Only UNSAT
candidates go to Carcara.

(uf-exchange-examples)=
### Running the predicate and shared-domain examples

Start with {download}`predicate.smt2 <../../tests/fixtures/symmetry/predicate.smt2>`.
The assertions give `x` two possible values, `a` and `b`. Both satisfy `p`,
but the last assertion denies `p(x)`. The restricted proof adds
`(not (= x b))`, so `x` must equal `a` and predicate congruence gives
the contradiction. To remove that extra assumption, the writer applies
the restricted theorem first in the original order, then with the values
exchanged. The second instance excludes the remaining case `x = b`.
A third application instantiates the unrestricted theorem at `a` and `b`.

From the repository root, inspect those three applications in the archived
proof without running a solver. The subshell removes its temporary files.

```bash
(
  set -eu
  work=$(mktemp -d)
  trap 'rm -rf "$work"' EXIT
  tar -xzf docs/evidence/data/uf-adjacent-proofs.tar.gz -C "$work"
  cmp tests/fixtures/symmetry/predicate.smt2 "$work/predicate.smt2"
  cmp "$work/predicate-weak.alethe" "$work/predicate-exchange.alethe"
  grep ':rule forall_inst ' "$work/predicate-exchange.alethe" | sed 's/.*:args/:args/'
)
```

```text
:args ( primo!exchange.0 primo!exchange.1))
:args ( primo!exchange.1 primo!exchange.0))
:args ( a b))
```

In {download}`shared.smt2 <../../tests/fixtures/symmetry/shared.smt2>`,
`x`, `y` and `z` each range over the same three values. This time the
denial is `(not (p z))`. Removing it gives a SAT control. For example,
assign all three terms to `a` and make `p` true everywhere.

To generate fresh proofs, use a SLURM compute job in a prepared checkout
at `fcc45cf7` with `build-slurm-rel/primo_alethe_lrat_tests` built with
incremental RUP support. The
{download}`test driver <../../tests/unit/alethe_lrat_tests.cpp>` prints
each candidate. The {download}`qualification script <../../scripts/qualification/uf_swap/check_exchange.sh>`
runs both modes and checks the controls. Export `Z3` and `CARCARA` as absolute executable
paths. Run from the repository root with a fresh output directory.

```bash
(
  set -eu
  out="exchange-${SLURM_JOB_ID:?}"
  bash scripts/qualification/uf_swap/check_exchange.sh "$out"
  grep -c ':rule forall_inst ' "$out/shared-weak.alethe"
  grep -c ':rule forall_inst ' "$out/shared-exchange.alethe"
  cat "$out/sat-exchange.alethe.verdict"
)
```

The last three lines should be `7`, `13` and `sat`. The extra three
precedence restrictions each require two more applications. The script
also expects Carcara to print `invalid` twice, once for a corrupted swap
and once for the original proof checked against the SAT control. A successful
run checks the original inputs with Z3 and the four UNSAT proofs with
Carcara. Continue with {ref}`uf-object-replay` for the kernel check.

### Original-input checks and replay boundary

At `410bf5f4`, the test route produced the following
{download}`original statements and Alethe candidates <../evidence/data/uf-adjacent-proofs.tar.gz>`.
The archive includes SHA-256 digests, application counts and first rejection
messages in `results.json`. For each row, stock Carcara accepted both
candidates against the same original. The input files contain no symmetry
restriction. The predicate case has one restriction and three applications
in both modes, with byte-identical proofs. The other four inputs have
more restrictions with precedence enabled.

| Original | Exclusions only, bytes | With precedence, bytes | First v60 replay failure |
|---|---:|---:|---|
| Predicate, two values | 14,849 | 14,849 | Positive-arity declaration |
| Shared terms, three values | 74,552 | 156,759 | Positive-arity declaration |
| Three terms, two holes | 23,357 | 57,978 | Object parameter |
| Four terms, three holes | 93,596 | 270,079 | N-ary disjunction |
| Five terms, four holes | 279,522 | 835,666 | N-ary disjunction |

The tests in `scripts/qualification/uf_swap/` used `check_exchange.sh`
and `check_pigeonhole.sh`. The v60 Boolean lemma driver then tried to
translate the same proof files against the original challenges. No candidate reached
`check-solution`. In the v60 `smt/prove-uf-lemmas.c`, the declaration loop
expects constants, `value` accepts n-ary conjunction but only binary
disjunction, and `anchor` requires Boolean parameters. Changing those
checks alone would leave typed applications, local assumption discharge
and theorem specialization unjustified. These results do not qualify
the route for public export.

To reproduce the v60 failure, run `replay_exchange.sh` from the same
suite with the two output directories and a fresh destination. Set
`UM` to the absolute path of the typed uM build and `AX` to the equality
axioms file. The script checks every translation before returning failure
if any case lacks kernel acceptance. The script returned 1 and reproduced
the {download}`ten translation failures <../evidence/data/uf-adjacent-replay.txt>`.

The separate {download}`generated results <../evidence/data/uf-adjacent-domains.jsonl.gz>`
cover seeds 373000 through 375999 of `check_domains.py`.
Each of 30 tasks covers 100 seeds.
The test route agreed with Z3 on all 3,000 cases. Carcara accepted all
1,500 UNSAT candidates. The generator varies two to four values, one to
three fixed terms and the use of a function from one object sort to another.
That run had no kernel stage. The v61 rerun checks the same proofs below.
Neither run measures scaling or covers arbitrary Boolean structure.

(uf-object-replay)=
### Checking the object theorems with uM v61

Run this example from the Primo revision containing the v61 queue and
`check_objects.py`. The earlier producer revision lacks that script.
Use the {download}`v61 recovery and build instructions <../../contrib/patches/micromath/uf-typed-v61/README.md>`
to prepare a private uM checkout. On a SLURM compute node, from the Primo
root, export `UM` as its absolute path, `AX` as the generated equality
axioms file and `CARCARA` as the checker executable. This example reads
the archive directly and leaves the certificates and report in a new directory.

```bash
set -eu
out="replay-${SLURM_JOB_ID:?}"
python3 scripts/qualification/uf_swap/check_objects.py "$out"
"$UM/check-solution" "$out/shared.umd" "$out/shared-exchange.ump"
```

Expect `Accepted 10 rejected 9` and then `challenge proven`. For the
three-value example both modes use `shared.umd`, built from `shared.smt2`.
The seven-application proof produced a 186,609-byte solution. The
thirteen-application proof produced a 278,831-byte solution. The two
files prove the same challenge. The rejection tests change a permutation,
guard, congruence witness, scope reference, pivot, sort or discharge.
Two further checks pair the proof and the solution with a changed challenge.

#### What the translator checks

The {download}`v61 implementation patch <../../contrib/patches/micromath/uf-typed-v61/0036-Replay-scoped-typed-exchange-theorems-by-kernel-spec.patch>`
extends the private C helper used by `translate-typed-uf --bool-lemmas`.
The kernel, axioms and challenge builder are unchanged.

1. The typed reader matches the ordered source assumptions. The helper
   checks the challenge's assertion conjunction and records a projection
   for each unit. For a binder, `ObjectSchema` packs object parameters and
   free constants as balanced projections of the kernel input `X`. Function
   data stay in `Y`. For example, exchanging the two parameters of the
   predicate proof leaves `x` and the interpretation of `p` fixed.
2. In a local scope each proved clause has a kernel implication from the
   active assumptions. The helper lifts an outer premise under the stronger
   guard. Closing the scope checks the ordered discharge list and the empty
   clause, then hides the local labels. For a wide `and_neg` step followed
   by unit resolutions, `join_units` combines the projected units into a
   balanced conjunction. When the last conjunct is missing it assumes it
   temporarily and derives its negation.
3. The helper verifies the binder and universal extraction steps against
   the proved body. It retains the closed theorem across two applications.
   The first keeps the parameter order. The second swaps adjacent values
   of the same sort. Each application checks the written substitution and
   the instantiated kernel conclusion. The final application supplies the
   original constants. Scope cleanup releases the previous parameter arrays
   and resets theorem scratch space at each new closure.
4. After the final contradiction the helper derives the original challenge.
   The driver checks the private solution before publication. The
   {download}`regression script <../../scripts/qualification/uf_swap/check_objects.py>`
   calls the independent checker again on the published bytes.

The helper sizes its syntax and row arrays before replay. They live for
one invocation. Limits include 64 MiB per input, eight million syntax nodes,
32,768 commands and 256 literals per clause. Local Boolean reconstruction
has a separate search budget. The object path supports unary congruence
over object arguments, including nested functions and predicates. A typed
declaration alone gives no general replay support for Boolean arguments or
higher arities. The public exporter still has its own input restrictions.

The release and ASan/UBSan builds passed the focused tests and both
older Boolean suites. Leak detection was disabled.
See the {download}`release report <../evidence/data/uf-object-v61.json>`.
The v61 comparison repeated all 3,000 seeds with `REPLAY_OBJECTS=1`. All verdicts
agreed with Z3. All 1,500 UNSAT proof hashes matched the earlier run,
including 754 proofs with a function between object sorts. Carcara and the
kernel accepted each proof through their respective paths. The 1,500 SAT
controls produced no proof. The {download}`per-seed records <../evidence/data/uf-object-v61-domains.jsonl.gz>`
and run-log entry `uf-object-replay-v61` give the reproduction details.
