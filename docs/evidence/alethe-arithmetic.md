# Arithmetic lemmas in Alethe

A Real conflict can close with a weighted sum. An integer conflict may also need rounding and intermediate cuts. This chapter follows both kinds of witness into the prepared statement and compares the two integer encodings on the same six cases.

## Experimental integer theory export and replay

On the certificate branch, `--export-alethe-fragment FILE` selects the single-query
QF_LIA route. The prepared SMT-LIB statement records each asserted clause in
order, with a zero-based `input.N` comment. The `:primo-input-refs` metadata request makes the downstream challenge builder register the asserted expression under `prepared-clause.N` in the challenge namespace. The SAT replay assigns its own clause IDs. A preprocessing contradiction
can therefore yield a challenge consisting of a false assertion. The sibling
`FILE.alethe` contains one top-level `lemma.N` for each selected conflict, in
selection order. Zero selected theory lemmas produce an empty sidecar.
Use `--export-cnf-reduction` to choose `none`, `core` or `mus`.

The [conflict collector](https://github.com/MikolasJanota/primo/blob/3930cab03d920f298a92ea6ee43f19191ce6e028/src/smt/cnf_export.cpp) in `CnfConflictCollector::reconstruct_lia` passes the verified integer witness
and its original signed premises to the selected writer.
The [Alethe writer](https://github.com/MikolasJanota/primo/blob/3930cab03d920f298a92ea6ee43f19191ce6e028/src/smt/alethe_lemma.cpp) replays the cuts in dependency order and retains the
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

The {download}`downstream reader <../../contrib/patches/micromath/alethe-lia-v10/README.md>` accepts this canonical naming and step order. It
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
the [hybrid integer branching design](../leads/lia-hybrid-branching.md). At the creation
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
