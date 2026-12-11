# uM change ledger for Primo's original QF_LRA proofs

## Decisions for Mirek, ranked by impact

**Decision recorded 2026-12-08. Primo produces the Alethe evidence. The intended role of Mirek’s uM prover is to read the complete Alethe file and elaborate it into a proof that the standalone uM kernel checks against the original challenge.** Primo owns proof search, including the choice of arithmetic premises and weights. If the projects adopt an Alethe extension, Primo will emit the extended steps and uM will elaborate them. The current QF_LRA implementation supports the arithmetic fragment described below.

**v30 downstream review.** The [resolution queue](alethe-resolution-v30/README.md)
contains uM revision `eb8d28b`. Its named-step adapter reuses signed LRAT
propagation under the original guard. The patch queue includes offline
recovery. Upstream integration is unconfirmed.
[Scope and controls](../../../docs/leads/alethe-certificate-coverage.md#replaying-named-resolution-with-the-sat-checker)

**v29 downstream review.** The [weighted-clause queue](alethe-weighted-clauses-v29/README.md)
records uM commit `5b433e55`. Primo emits the positional coefficients in
`la_generic :args`. The adapter checks them under the negation of the written
clause and uses the resulting theorem for later resolution. Upstream adoption
is unconfirmed. [Implementation and controls](../../../docs/leads/alethe-certificate-coverage.md#named-weighted-arithmetic-clauses)

**v28 downstream review.** The [cached-rational queue](alethe-cached-rationals-v28/README.md)
contains uM commit `95407793`. It caches numeral reductions, enclosing
congruence proofs and source-to-emitted formula equalities. In SLURM job
499028 the original, byte-identical frozen input 1 proof progressed past its
assumption to resolution with two residual literals. Changing the rational
value still blocked the assumption. Array 499034 advanced all 394 previously
unmatched files to later rules. One of the 395 frozen proofs closed completely.
Mirek can review the bounded prover
cache and the source-projection requirement; upstream adoption remains
unconfirmed. [Implementation and controls](../../../docs/leads/alethe-certificate-coverage.md#caching-rational-spelling-justifications)

**v27 downstream review.** The [default replay queue](alethe-default-replay-v27/README.md)
contains commit `cfe74ad6`. Job 498674 rebuilt the checker from its offline
archive. Carcara accepted both the 113-byte proof and the 604-byte default
proof. The standalone kernel accepted their respective uM solutions against
the same original challenge. Of the 395 frozen default files, one reaches
kernel acceptance and 394 stop at matching a top-level assertion. The
[coverage page](../../../docs/leads/alethe-certificate-coverage.md#default-file-replay-and-the-first-remaining-obligation)
locates the per-file evidence and the numeral-spelling control. Mirek can
review the narrow equality, weighted unit and resolution elaborators. The
next design decision concerns a checked numeral-congruence bridge for
original assumptions. Upstream integration has not been confirmed.

**v26 downstream review.** The [original-unit queue](alethe-original-units-v26/README.md) projects top-level assumptions from the original statement. Jobs 498618 and 498619 cover the three-line proof, assertion lookup and changed-challenge rejection. Mirek can review the prover-side projection and the explicit empty-clause requirement. Upstream integration remains unconfirmed.

**v25 review decision · proof-local definitions (2026-12-11).** The proposed change is
ready for Mirek’s review in the downstream uM prover. Patch 0029 compiles the
ordered nullary Real and Bool definitions written by both Primo emitters.
They name terms over the original challenge’s signature and can be used in a weighted
proof. Compiling a definition adds no premise. The patch changes the
prover's reader and arithmetic coordinate handling. The standalone kernel
and Primo's proof output are unchanged. The [v25 queue](alethe-proof-definitions-v25/README.md)
contains commit `3f8dfc09`. Publication of v25 on Mirek's repository and
upstream adoption have not been observed.

| Impact | What Mirek can decide from this milestone |
|---|---|
| **High · obligation at v25** | A top-level `assume` must match an assertion of the original challenge. For the three-line example, also elaborate `refl` and the final `resolution` by their premise IDs and check the result with the standalone kernel. Later, assumptions inside anchors require a scoped premise and discharge. |
| **Medium · ready for review** | Keep proof-local name resolution in the uM prover. This is a reader change for the proof, independent of support for `define-fun` in the original SMT-LIB statement. Each fresh name is type-checked in order. Two names for the same compiled Real conditional share an arithmetic coordinate. |
| **Evidence** | Job 498534 passed the LRA and LIA suites, including kernel replay of the new definition fixtures. Job 498535 read all 1,286,348 definitions in the 395 byte-identical default proofs and reached the original `assume` in each. None of these proof bodies has a uM replay through this reader yet. In 498536, 100 seeded Primo-generated headers were used in arithmetic witnesses. All 100 independent kernel replays passed and all 100 changed weights were rejected. |

For the 604-byte proof, the v24 reader stopped at line 1. The v25 reader
consumed all three definitions and stopped at the line 4 assumption. The
complete default proofs already have independent Carcara validation.
[Producer contract](../../../docs/leads/alethe-certificate-coverage.md#producer-contract-for-the-um-definition-reader) ·
[Per-original reader results](../../../docs/evidence/data/qflra-um-alethe-headers-v25.csv)

**First whole-file replay, 2026-12-11.** The smallest of the 395 default proof files is 604 bytes, for `keymaera/division_dijkstra-node701.smt2`. In SLURM job `498511`, Carcara validated the exact file against the original input. The uM v24 prover (`smt/prove-lra --alethe`) stopped at line 1. The command there defines a Boolean name for `(= x x)`; the reader reported `step primo!e2e!t2: expected la_generic step`. [Exact default proof](../../../docs/examples/alethe/frozen-automated/0000.alethe)

A three-line proof of the same contradiction uses no definitions. It assumes the original assertion `(not (= x x))`, proves `(= x x)` by reflexivity, and resolves the two clauses. Carcara accepted this file too. The uM reader stopped at its first `assume` with `step src: expected la_generic step`. As a control, the standalone uM kernel accepted the previously saved native proof against a freshly rebuilt, byte-identical challenge. [Three-line proof](../../../docs/examples/alethe/frozen-e2e/0000.alethe) · [Commands, hashes and verdicts](../../../docs/run-log.json)

**Decision for Mirek.** The existing responsibility split puts whole-file Alethe elaboration in the uM prover. A first acceptance test would match the three-line proof's assumption to the original assertion, elaborate `refl` and `resolution`, and require the standalone kernel verdict. The 604-byte default file then exercises proof-local definitions and additional standard rules. Both examples already express the contradiction in standard Alethe.

| Artifact | What crosses the interface |
|---|---|
| **Alethe arithmetic lemma** | Primo supplies a clause of signed Real inequalities and exact rational weights. For example, `x ≤ 1` and `2 ≤ x` cannot both hold. Adding them with weights 1 and 1 gives `0 ≤ −1`. The Alethe rule `la_generic` proves the clause `¬(x ≤ 1) ∨ ¬(2 ≤ x)`. The uM prover reads this supported fragment and can construct the corresponding arithmetic theorem. |
| **Primo source prefix** | On the preprocessing replay route, this separate format connects prepared clauses to the original assertions. It can name a source occurrence, a substitution, or a path into a conjunction. It can also carry Alethe theory lemmas alongside those records. On the original-CNF route, uM builds the Boolean clauses from the original challenge and reads the Alethe lemmas from a separate file. |
| **LRAT trace** | When Boolean replay is needed, CaDiCaL supplies a propositional refutation in LRAT. The uM prover replays it using the justified input clauses and arithmetic theorems. |
| **Final uM proof** | The uM prover emits the proof stream. The standalone uM kernel checks it against the original SMT-LIB challenge. |

All 395 original UNSAT inputs passed that final kernel check. A complete end-to-end Alethe refutation for another Alethe consumer is a separate export target. [Worked arithmetic example and proof formats](../../../docs/leads/alethe-certificate-coverage.md#joining-a-real-theory-clause-to-the-source-prefix)

**Checked Alethe export.** Primo owns proof generation for `--export-alethe`,
including conditional comparison steps and the final Boolean refutation.
Carcara checks the result against the original statements before publication.
This path requires no new uM rule. Mirek can evaluate the generated Alethe as
an interchange format independently of the existing uM proof route.
[CLI contract](../../../docs/reference/options.md#checked-proof-export)


**Independent comparison, 2026-12-08.** Carcara checked one unmodified arithmetic step from each of the 80 archived QF_LRA sidecars and rejected all 80 changed-weight controls. This used revision `819f309` with integer-to-Real subtyping enabled. The ordinary Alethe `la_generic` rule sufficed for these steps. For the next proposed extension, we recommend first comparing a small complete derivation from original assertions in uM and Carcara. That would give Mirek a concrete case for deciding whether the extension belongs in uM or whether Primo can express it with existing rules. [Comparison with cvc5, scope and replay example](../../../docs/leads/alethe-certificate-coverage.md#independent-alethe-checking-on-frozen-inputs)

**Resolved in Primo, 2026-12-09.** Primo’s original-source refinement driver now writes a separate `original-fragment.alethe` containing the definitions of generated Real ITE names. Carcara resolved the names on every frozen sidecar, including the 60 that previously stopped at an undeclared name. Each fragment still needs a derivation of the empty clause. On this route the driver extracts the definitions from Primo’s source prefix and passes them to the uM prover in a file via `--real-definitions`. This fix required no change to uM. [Before/after comparison and complete binding test](../../../docs/leads/alethe-certificate-coverage.md#binding-the-generated-real-ite-names)

**Complete-proof comparison, 2026-12-09.** Carcara checked 15 complete test proofs against original statements. Nine used Primo’s emitted weighted clause. On those nine, uM proved four originals from the clause alone and all nine once Primo-side test fixtures also supplied the needed implications between source and solver comparisons. Existing `la_generic` handled these cases. The experiment supports emitting those implications on the Primo side. [Proofs, controls and scope](../../../docs/leads/alethe-certificate-coverage.md#complete-alethe-proofs-on-15-frozen-originals)

**Expanded Alethe comparison, 2026-12-09.** A Primo-side adapter produced complete proofs on 282 of 395 original UNSAT files, including 33 of the 80 archived sidecars. Carcara checked all 282 with ordinary resolution. Removing the supplied sidecar clauses left 140 checkable originals. Clauses from fresh exports enabled 109 additional refutations, and clauses from archived refinement sidecars enabled 33. Input 201 uses a single clause learned by the Primo-side refinement driver to close the original statement. For Mirek’s review, these proofs supply concrete examples of Boolean resolution, arithmetic and local definitions to elaborate. The 113 open abstractions remain a Primo-side proof-search question. This experiment used the existing checkers and introduced no uM patch. [Proof archive, controls and per-input results](../../../docs/leads/alethe-certificate-coverage.md#automatic-completion-on-frozen-originals)

**Smallest open example, 2026-12-09.** In gasburner input 180 the Boolean abstraction permits $x_3 \le 0$ and $0 \le x_4$ alongside $20x_3 > x_4$. Primo-side search supplied the missing sign implication and two further arithmetic clauses. All three use ordinary Alethe `la_generic`. Carcara checked the complete original proof, and removing any of the three reopened this abstraction. For Mirek, this isolates a producer responsibility: Primo can supply the comparisons and weights. This probe required no new uM rule or checker change. [Small proof and original-input controls](../../../docs/leads/alethe-certificate-coverage.md#one-missing-arithmetic-implication-in-the-gasburner-benchmark)

**Prepared-clause route, 2026-12-09.** For gasburner input 180, Primo-side code now justifies all 142 prepared clauses in Alethe. Primo’s six exported arithmetic lemmas supply the theory clauses for a fresh Boolean replay. Carcara checks the proof against the original assertion. The final resolution uses five of the six lemmas. For Mirek, this is a concrete elaboration example using existing Alethe rules, including a discharged subproof for a prepared clause. This experiment ran Carcara and made no change to uM. [Complete proof, clause bindings and controls](../../../docs/leads/alethe-certificate-coverage.md#replay-of-prepared-clauses-from-original-assertions)

**Recheck of the 113 open originals, 2026-12-09.** The existing Primo-side prepared-clause driver produced Carcara-checked proofs for all 37 v2 inputs, including 34 beyond the three earlier successes. The other 76 supplied v3 prefixes with named Real definitions and stopped at the driver’s import step. The immediate coverage gap belongs to Primo’s prepared-clause adapter. This recheck used the existing Carcara checker. [Per-family results, manifest and proofs](../../../docs/leads/alethe-certificate-coverage.md#recheck-of-all-113-previously-open-originals)

**Named Real definitions in complete Alethe proofs, 2026-12-09.** Primo’s prepared-clause adapter now imports v3 Real definitions. Carcara checked all 20 pursuit inputs and three SPIDER inputs, bringing complete Alethe coverage to 342/395. On pursuit input 200 a selected arithmetic lemma uses a nested conditional. Swapping the branches in its proof-local definition made Carcara reject the proof. The remaining 53 need evidence connecting a selected prepared clause to the original assertions. Primo owns that proof-generation work. This milestone used existing Alethe rules and introduced no uM change or new interface decision for Mirek. [Checked example, remaining families and proof downloads](../../../docs/leads/alethe-certificate-coverage.md#prepared-proofs-with-v3-real-definitions)

**Conditional comparisons closed in Primo, 2026-12-09.** Carcara checked the final 53 complete proofs against the original SMT-LIB files. Complete Alethe coverage is now 395/395 on this frozen UNSAT cohort. Primo’s adapter supplies the branch equality and shows how it changes a comparison using ordinary Alethe congruence and subproof steps. A wrong equality in the SPIDER 203 proof was rejected at congruence. This closes the evidence gap identified above on the Primo side. Mirek can use these proofs as examples when considering uM elaboration of the general Alethe steps. The existing independent uM results for these originals came from its separate proof route. [Worked example, proof archives and replay command](../../../docs/leads/alethe-certificate-coverage.md#comparing-arithmetic-terms-that-contain-real-conditionals)

| Impact | Decision | Recommendation for review |
|---|---|---|
| **High · open** | **Who should maintain the existing Primo source-prefix format?** Patch 0011 handles Real-arithmetic Alethe steps. Patches 0026–0027 handle separate preprocessing records for source references, substitutions and conjunction paths. | Decide whether uM should continue reading those records directly or Primo should take on their translation. The Alethe decision above assigns elaboration to uM for any such steps ultimately expressed in Alethe. |
| **High** | **What must the original challenge reader preserve?** Patch 0025 evaluates denominators built from closed rational arithmetic and its `let` bindings, and rejects zero. Patch 0026 records the number of original assertion occurrences so a proof can identify a written premise even when it is itself a conjunction. | Keep original-statement identification in uM. Review the reader changes separately from the evidence format. A Primo-side translation would need a checked connection to the written input. |
| **Medium** | **Should the prover accept definitions for fresh Real names?** Patch 0028 allows a name in an Alethe conflict to stand for a checked Real conditional. | Keep the optional input if Mirek wants to support it. In the measured comparison, binding definitions checked 42 of 102 affected originals. Filtering the clauses on the Primo side checked 32 of those 42. A Primo-only replacement would need to recover the other ten on that route. |
| **Low · defer** | **Should uM publish a stable map from Boolean variable IDs to arithmetic comparisons?** The current Primo search reads diagnostic CNF markers. | Keep the adapter in Primo for now. A change in numbering can break search, but the final proof uses terms and weights and goes through the independent kernel. |

The allocation, storage and LRAT replay changes in patches 0001–0008 warrant a separate uM engineering review. Their trade-offs concern memory use, allocation failures and replay cost. The [patch inventory](#patch-by-patch-responsibility) links the measurements for each.

On 2026-12-06 the verified v24 commit `a5bb7b041aa210def6958996ce2eecfe71c1f1ae`
was published for Mirek's review. The branch starts from the measured queue
base `e43fd81`. Forgejo reported `main` at `d871177a` before and after branch
creation. Maintainer review and integration are pending.
[Browse the uM review branch](https://git.olsak.net/mirek/Micromath/src/branch/primo/qflra-v24-review).

The [Primo rule inventory](../../../docs/leads/alethe-certificate-coverage.md#gaussian-row-and-substitution-inventory) describes the Gaussian row operations. The [v20 replay audit](../../../docs/leads/alethe-certificate-coverage.md#source-audit-of-qf-lra-preprocessing) describes the reconstruction paths.

## Decision record

| Change | Implemented responsibility | Alternative for assessment | Status |
|---|---|---|---|
| Computed Real divisors, patch 0025 | The uM statement reader keeps the source operation and checks the value of its denominator. Primo already folds the divisor when building its internal term. See the worked example below. | Keep the restricted reader and build a checked source adapter. The adapter would have to prove that replacing the divisor by its literal value preserves the original statement, with an independent representation of the original term. Supplying only Primo's simplified assertion changes what the kernel checks. | Implemented and tested downstream. Mirek's decision is open. |
| Gaussian elimination, patch 0026 | Primo chooses pivots and retains signed combinations of current-goal equalities. The downstream uM prover uses source occurrence references, the supplied coefficients and a checked substitution to construct an ordinary proof. | Keep proof generation on the Primo side by providing a separate producer linked to the uM theorem libraries. It would need to construct and serialize the same kernel proof, track compatible library versions, and preserve the original reader statement. | Downstream implementation and measured boundaries below. Mirek’s decision on the prover interface is open. |
| Earlier Boolean and arithmetic reconstruction | The v20 prover attempts Boolean projection, guarded cases, equality transport, affine normalization and, for an early contradiction, source-CNF replay. | Primo can identify a used assertion, guard or branch at the point it rewrites a clause. The checker would verify the indicated premises and conclusion. Compare proof coverage, rejection controls and resource use for each family before retiring a replay route. | Inherited from the v20 baseline. Retention uses per-input kernel verdicts. |

### Patch 0025 — computed Real divisors

**Source and expected behavior.** With Real `x`, division by `(/ 1 2)`
denotes multiplication by two. Primo folds the inner quotient to a rational
literal. The v20 original challenge builder cleared its numeric-literal flag on
the inner quotient and rejected the outer division. This happened before there
was any proof to replay.

**Implementation contract.** The nonzero check admits the SMT-LIB operation during
translation. The kernel checks a separate proof against the resulting challenge.
The [reader patch](computed-divisors-v21/0025-Evaluate-computed-Real-divisors-exactly-when-buildin.patch) preserves both original rational division symbols. When a divisor requires evaluation, it reads numerals as
exact integer ratios, including decimal powers of ten, and evaluates the
arithmetic in GMP. It tests for zero before division. In a simultaneous
`let`, each binding retains its right-hand side and outer scope until the body
has been compiled. Repeated demands for its exact value share a rational owned
by that binding. The reader releases these values on leaving the scope.
Arithmetic expressions outside a requested numeric computation still build
symbols without requiring the value of the complete expression.

**Cost and boundary.** The extra work depends on the bit lengths of the exact
intermediate numerators and denominators. A symbolic denominator is rejected.
Recognition covers arithmetic built from numerals, sums, differences, products
and quotients and their let bindings. A closed Real conditional is outside
this arithmetic classification. The challenge builders and reader-linked
tests now link against GMP. Patch 0025 modifies the shared reader and two
build files. It also updates the LRA manual and independent expression tests.
It adds no axiom, kernel inference, prefix version or solver option.

**Evidence.** The reader suite evaluates translated expressions using Python
fractions and includes negative and decimal differences, simultaneous binding
with shadowing, and zero produced by cancellation or a nested quotient. In
SLURM job `491547`, Primo exported a proof obligation for the negation of
`(/ x (/ 1 2)) = (* 2 x)`. The uM prover reported checked early source
entailment, and the independent checker reported `challenge proven`. Job `491586`
changed the factor to three. Primo and Z3 both reported SAT, the producer
rejected the original obligation, and the kernel rejected the saved proof
against the changed challenge. The same job required a zero-specific reader
error for the decimal cancellation example. This
example exercises the original reader and existing replay. See the
[run-log entry `2026-12-06-qflra-reader-v21`](../../../docs/run-log.json)
for fresh kernel and fuzz results and the separate Dolmen model job `491548`.
The [per-input record](../../../docs/evidence/data/qflra-original-v21.csv)
covers the frozen 500. Job `491556` verified 186 of 395 UNSAT inputs on its
first pass, including 183 of the 184 previously confirmed. The remaining
historical input, `gasburner-prop3-10.smt2`, hit the 30-second prover limit.
In paired job `491587`, v21 and v20 produced the same kernel-checked proof
in 29.49 and 29.64 seconds of prover time, respectively. Across both attempts
187 distinct inputs have checked proofs, including all 184 historical ones.
The three additional successes have no paired attribution to patch 0025.
Of the 208 open inputs, 152 failed on a selected source clause, 52 timed
out and four exited during proof generation. The dedicated model run passed
all 105 SAT inputs. Job `491557` passed 1,000 generated cases, including
491 UNSAT cases with checked proofs.

### Patch 0026 — source facts and Gaussian substitution

**What Primo knows.** The equation $x+y=3$ and the equation $x-y=1$ are
source occurrences zero and one in the qualification fixture. Primo selects
both and supplies weights $1/2,1/2$. It also supplies occurrence two,
$x+z\le5$, as the assertion to rewrite. The prepared unit sent to SAT is
$(z+2)\le5$. The fourth assertion $z>3$ contradicts this unit. Its presence
makes the annotated unit necessary for the recorded LRAT proof.

**What uM adds.** The statement builder stores one integer per QF_LRA
challenge, the number of original assertion occurrences. The meaning of the
challenge remains the negation of the original conjunction. Because an
assertion can itself be a conjunction, its boundary cannot always be
recovered from the Boolean term alone. The count lets the prover descend to
the correct occurrence in the balanced conjunction. It constructs a theorem
for each used projection. The only other new data live in the prover. They
are the per-replay fact table, predecessor IDs, weights and selected
dependencies. Source projection, rational congruence, affine normalization
and Boolean equivalence produce the proof consumed by the ordinary kernel.
The kernel and axiom files have no modifications in patch 0026.
See the [format and worked prefix](../../../docs/leads/alethe-certificate-coverage.md#query-local-preprocessing-facts).

**What the experiments establish.** In job `491609` the v21 prover stopped
at prepared input zero. Job `491611` checked a manually annotated prefix,
isolating proof construction. In job `491613` Primo emitted the references,
weights, substitution and normalization, and the independent checker accepted
the resulting proof against the original challenge. The producer rejected
a changed weight, a changed endpoint, a different source occurrence, an
out-of-range occurrence, a nonexistent predecessor and an unknown rule. Deleting
the second equation or guarding it made both Primo and Z3 report SAT, and
the saved proof failed on each changed challenge. The same pilot also showed
why a fixture with two opposite Boolean units cannot establish preprocessing
closure when those units survive to SAT. The exact uM source tree later
passed the reader suite and LRA end-to-end proofs in job `491617`.
Job `491619` also rejected a reference to existing later fact five from fact
four. It checked the frontend-folded Boolean contradiction and an arithmetic
contradiction with `--arithmetic-atom-canonicalization` enabled. Each used a
source occurrence and an explicit normalization to false. The [v22 run record](../../../docs/run-log.json)
is keyed `2026-12-06-qflra-source-facts-v22`.

**Frozen corpus.** Job `491622` checked 187 of 395 UNSAT inputs against
their original source, retaining all 187 established with v21. The Gaussian
fixture demonstrates patch 0026 on a selected input. The frozen run added
zero proofs. For 152 inputs the producer identified a selected clause it
could not justify. For four it reported that the original Boolean abstraction
was satisfiable. For 52 it reached its 30-second proof-production limit.
None of these failure stages identifies a missing kernel inference. The
separate model job `491645` passed all 105 SAT models with Dolmen. Job
`491620` passed 1,000 generated inputs, including 491 original-source UNSAT
proofs. The [500 input receipts](../../../docs/evidence/data/qflra-original-v22.csv)
give individual results, timings and proof hashes.

The [152 unsupported selected clauses](../../../docs/evidence/data/qflra-v22-unsupported-clauses.csv)
have different shapes. Of 86 unit clauses, 59 selected a positive
`≤` binding and nine selected a negative one. Forty clauses were disjunctions
of nine or ten positively signed conjunction gates. The remaining 26 had two
or three literals. Every first failure was in a v1–v3 prefix. These are counts
of printed clauses and signs; identifying the missing transformation still
requires tracing its premises. The two signed substitutions below analyze two
members of the nine negative comparison units.

We reran all 52 timed-out prefixes against the identical challenges with
120 seconds for proof production. Nine produced proofs that the independent
kernel accepted. For 23 the producer eventually named an unsupported input
clause. Twenty were still running at the longer deadline. A faster proof
producer could help the first group. For the second group, more time alone
exposed a missing justification. The third group has no final diagnosis.
These results use a separate budget from the frozen 30-second score. See
the [52 timed replays](../../../docs/evidence/data/qflra-v22-timeout-replays.csv)
and SLURM jobs `491698` and `491704`.

**Decision for Mirek.** The proposed interface asks the uM prover to expand
explicit steps. It does not ask uM to discover omitted pivots or search for
a Gaussian elimination order. Keeping that expansion in a Primo-maintained
adapter would transfer maintenance of the expansion and proof-library
integration to Primo. Stable references still need an independently checked
way to find the original assertions. A decision about the original reader’s
occurrence metadata is therefore separate from ownership of the v4 parser
and proof expansion. The pilot measures downstream feasibility. It records
no upstream decision or handoff.

### A signed unit that v22 can already check

Two frozen failures give a small test for deciding where proof work belongs.
In the first reduction the original source asserts a single conjunction of
`s = 0`, `k < 0` and `¬(s ≤ −k)`. Primo exports the prepared unit
`¬(0 ≤ −k)`. The second has `s = 0`, `p < 0` and `¬(p × 1 ≤ s)`.
The selected unit is `¬(p ≤ 0)`. In each case removing the equality makes
the formula satisfiable in Primo and Z3. Writing the conjuncts as separate
assertions leaves the automatically exported v2 prefix byte-for-byte identical
and replay still fails on its second input clause. This distinguishes a
missing witness from an input-layout workaround.

In job `491696` we added explicit v4 references to the equality and the signed
inequality **in the split control**. The prover consumed the substitution for
input one and the independent kernel accepted both original-source challenges
for that control. Existing uM code can therefore perform the signed transport
once Primo identifies those two assertion occurrences. The original frozen
files instead put the premises inside a conjunction. Their source obligations
still require a checked projection to the two subformulas. Primo can keep
the projection path at the point it selects the conjunct. The remaining
interface decision is whether a Primo-owned producer expands that path into
kernel operations or uM accepts a path and performs the expansion. Neither
alternative requires Mirek to implement search for the substituted equality.

There is also a measured Primo-side alternative when an independent proof of
the original problem is sufficient. Job `491738` reran both frozen originals
and both reductions with `--preprocessing-mode=off`. All four received kernel
proofs within the original time and memory limits. For the first reduction
the new prefix retains the two bounds from `s = 0`, the strict inequality on
`k` and the signed bound on `s`. A three-literal arithmetic lemma then closes
the problem. This route uses a different conflict. It establishes the original
UNSAT result and leaves the default substitution’s provenance as a distinct
obligation. The four hashes and timings are in the [run log](../../../docs/run-log.json)
under `2026-12-06-qflra-negative-unit-diagnostics`.

Job `491745` tested that alternative on all 208 default failures, using the
same source files, checker and 30-second per-stage deadlines. It added 22
independent proofs using a different preprocessing profile. Of the remaining
186 attempts, 94 identified an unsupported selected clause and 92 hit the
proof-production deadline. Together the two 30-second profiles verified 209
distinct frozen inputs. The [per-input profile comparison](../../../docs/evidence/data/qflra-v22-preprocessing-control.csv)
records which ones. Disabling optional preprocessing changes the proof path
and carries its own costs. It addresses a subset of the failures without
adding uM operations.

The [reduction and replay receipts](../../../docs/evidence/data/qflra-v22-negative-units/manifest.json)
include both source forms, the generated and annotated prefixes, and the
proof-producer traces. Job `491677` reduced the two inputs under the
[replay predicate](../../../scripts/qualification/source_prefix/unproved_negative_unit.py).
Job `491694` checked the source controls. These two examples do not classify
the remaining selected-clause failures.

### What Primo can supply with the current uM operations

| Proof obligation | What the runs establish | Remaining responsibility |
|---|---|---|
| Signed substitution using separately asserted premises | After a Primo-only change, job `491766` exported both witnesses automatically. Each kernel proof consumed the equality and the signed source assertion. | Primo selects and emits the two dependencies. Selecting subformulas from a single conjunctive assertion remains a separate interface question. |
| Structural Boolean conditional simplification | Job `491765` checked ten automatically emitted closing facts using v22. Both solvers returned SAT on each altered source and the kernel rejected the saved proof. | Primo records which assertion became false. uM already expands the indicated Boolean equivalence. |
| One-sided Real elimination | Job `491797` checked lower, upper and negative occurrences in a surviving root, a mixed-polarity control and a separate deleted conjunct. Dolmen checked all five SAT models in job `491812`. | Primo owns polarity analysis and model extension. The measured surviving root was proved by uM’s existing guarded-source operation. |
| Interval tightening to contradiction | In job `491839` two original Boolean abstractions remained SAT after Primo emitted only an empty clause. In job `491841` the same original challenges accepted manually supplied weighted sums of three and four bound premises. Wrong weights failed. | Primo owns the row, contributing endpoint derivations and strictness. The present uM arithmetic prover can check both examples. Automatic witness export for this optional pass remains open. |

The [rule inventory](../../../docs/leads/alethe-certificate-coverage.md)
describes the exact formulas and negative controls. All four experiments used
the same uM source tree. No further downstream patch was required to run them.
Across the three frozen-input comparisons, source hashes identify **218**
distinct UNSAT inputs with at least one independently checked proof. Of these,
187 passed the default 30-second proof run, 22 additional inputs passed with
optional preprocessing off at 30 seconds, and nine others passed with the
original default prefix at 120 seconds. The latter two sets are disjoint.
The default-profile result at the frozen 30-second limit remains 187 of 395.

## Patch-by-patch responsibility

The rows follow application order from upstream base `e43fd81`. The patch link gives the exact diff. Queue links identify the milestone and its recovery record. Where qualification was measured for a later integrated revision, its result is identified separately. Patches 0018–0024 are preserved in v21. The earlier [run log](../../../docs/run-log.json) records measurements for their respective families. A later successful replay does not measure each intervening patch in isolation.

| Patch and commit | Component | Behavior and ownership question | Qualification |
|---|---|---|---|
| [0001](computed-divisors-v21/0001-Report-allocation-failure-while-reading-SAT-text-inp.patch) `0f8f99ad` | SAT text reader | Reports allocation failure in the text reader for DIMACS, LRAT and SAT models. Only the reader can identify this failed allocation. | [Queue](reader-oom-v1/README.md) |
| [0002](computed-divisors-v21/0002-Report-theorem-array-allocation-failures-during-proo.patch) `e363b097` | Theorem recording | Reports failure to grow a theorem array. A Primo export size estimate cannot identify the failed uM reserve. | [Queue](producer-oom-v2/README.md) |
| [0003](computed-divisors-v21/0003-Stream-LRAT-deletion-IDs-and-reclaim-unpinned-header.patch) `347deb2d` | Final LRAT replay | Streams deletion IDs and releases unpinned headers. Reclamation depends on uM’s live theorem references. | [Queue](replay-reclamation-v3/README.md) |
| [0004](computed-divisors-v21/0004-Resize-the-definition-index-on-insertion-and-rebuild.patch) `550c68f8` | Definition lookup | Resizes the definition index at insertion and rebuilds it from live node pages. This index belongs to uM. | [Queue](definition-index-v4/README.md) |
| [0005](computed-divisors-v21/0005-Retry-failed-geometric-theorem-growth-with-a-smaller.patch) `f5fdf636` | Theorem allocation | Retries failed geometric growth with a smaller reserve. Primo cannot choose how much of a uM theorem array to reserve. | [Queue](array-retry-v5/README.md) |
| [0006](computed-divisors-v21/0006-Limit-geometric-reserve-for-large-theorem-slot-metad.patch) `ecb3aa77` | Slot metadata | Limits geometric reserve in large theorem-slot metadata arrays. This tunes storage overhead without changing an inference. | [Queue](slot-growth-v6/README.md) |
| [0007](computed-divisors-v21/0007-Test-a-smooth-transition-towards-quarter-growth-for-.patch) `cb39c4ad` | Slot growth experiment | Tests a gradual transition towards quarter growth for large arrays. Its own queue preserves the measured candidate. | [Queue](smooth-growth-v7/README.md) |
| [0008](computed-divisors-v21/0008-Test-the-256-slot-crossover-for-smooth-growth.patch) `f7d01659` | Slot growth experiment | Changes the crossover to 256 slots. Compare the v7 and v8 measurements when evaluating the growth policy. | [Queue](go-growth-v8/README.md) |
| [0009](computed-divisors-v21/0009-Translate-scoped-Primo-Alethe-integer-proofs-into-ch.patch) `910b6809` | Scoped integer proofs | Reads the scoped Alethe conflict supplied by Primo and constructs a checked LIA derivation. Primo chooses the conflict and its justification. | [Recovery](alethe-lia-v9/README.md), [v10 qualification](../../../docs/evidence/alethe-lia-baseline.json) |
| [0010](computed-divisors-v21/0010-Read-the-integral-Real-arguments-of-Alethe-weighted-.patch) `6c421fa0` | Numeric arguments | Admits integral Real spellings of Alethe arithmetic weights for the LIA reader. A Primo-side alternative is to standardize the writer spelling within the accepted format. | [Queue](alethe-lia-v10/README.md) |
| [0011](computed-divisors-v21/0011-Check-real-Farkas-proof-steps-and-scoped-object-equa.patch) `8db6255b` | Real and object proofs | Checks Real weighted arithmetic and scoped object-equality explanations before they enter LRAT. Primo supplies the weights or equality explanation. | [Recovery](alethe-real-uf-v11/README.md), [integrated qualification](../../../docs/evidence/alethe-theory-fragments.json) |
| [0012](computed-divisors-v21/0012-Check-declared-object-sorts-and-arities-for-every-eq.patch) `b8a8865a` | Object signatures | Checks declared sorts and arities for equality proof steps. Primo can reject malformed export earlier, while independent replay must still establish typing. | [Queue](alethe-real-uf-v12/README.md) |
| [0013](computed-divisors-v21/0013-Describe-prepared-assertion-references-in-the-arithm.patch) `4e76b0cc` | Prepared references | Documents the identity and scope of prepared assertion references. This documentation commit is distinct from the implementation that was measured. | [Queue](alethe-real-uf-v12/README.md) |
| [0014](computed-divisors-v21/0014-Prove-signed-Primo-clause-obligations-against-origin.patch) `638ab4be` | Original-source clauses | Builds proofs of signed prepared input clauses against the original assertions. Primo supplies the signed clause and variable bindings. | [Queue](source-prefix-v13/README.md) |
| [0015](computed-divisors-v21/0015-Check-retained-Alethe-arithmetic-clauses-inside-an-o.patch) `4001400c` | Mixed LRAT replay | Connects retained Alethe arithmetic clauses to the same original-source replay as propositional clauses. The supplied theory lemma must justify the signed input. | [Queue](source-prefix-v14/README.md) |
| [0016](computed-divisors-v21/0016-Derive-Boolean-conditional-and-affine-preprocessing-.patch) `c768efc3` | Local rewrites | Uses guarded equality transport, Boolean and affine normalization, and Real conditional definitions. Primo could mark used rewrites and their order. | [Queue](source-prefix-v15/README.md) |
| [0017](computed-divisors-v21/0017-Derive-Real-order-consequences-across-guarded-source.patch) `8f810f0e` | Guarded order | Constructs Real order consequences across guarded source disjunctions. Primo could identify the covering cases and the necessary endpoints. | [Queue](source-prefix-v16/README.md) |
| [0018](computed-divisors-v21/0018-Transport-assertions-under-an-equality-proved-in-bot.patch) `f6f7fe78` | Equality by cases | Aligns term occurrences and proves both order directions before transporting an assertion under equality. Primo could supply the equality and the locations it rewrote. | [gasburner jobs 489455 and 489459](../../../docs/run-log.json) |
| [0019](computed-divisors-v21/0019-Probe-case-reconstruction-with-multiple-proved-sourc.patch) `17256d61` | Case-unit probe | Tries multiple proved source units in a case guard. A Primo trace could name just the units used in that branch. | [SAL multi-unit job 490324](../../../docs/run-log.json) |
| [0020](computed-divisors-v21/0020-Probe-order-consequences-across-two-original-conjunc.patch) `cb931a49` | Two-conjunct probe | Tries an order consequence from two original conjuncts. A Primo trace could identify those conjuncts and their shared bound. | [SAL paired-conjunct job 490327](../../../docs/run-log.json) |
| [0021](computed-divisors-v21/0021-Prove-Boolean-equivalent-signed-units-before-adding-.patch) `927956b9` | Signed units | Proves the signed Boolean-equivalent unit before using it in a case guard. A supplied unit reference would still require an independent derivation. | [SAL jobs 490329 and 490330](../../../docs/run-log.json) |
| [0022](computed-divisors-v21/0022-Prove-closed-comparisons-and-transport-source-bounds.patch) `49283f58` | Closed comparisons and bindings | Proves closed comparisons and transports bounds through literal bindings. Primo can emit its substitution map together with the equalities that justify the replacements. | [2026-12-05-qflra-ground-rewrites](../../../docs/run-log.json) |
| [0023](computed-divisors-v21/0023-Replay-source-CNF-when-direct-early-refutation-is-in.patch) `9137d451` | Boolean refutation | Prepares the Boolean encoding before direct early reconstruction. If that reconstruction fails, writes the prepared encoding to CNF and requests an LRAT proof. A Primo derivation of the closing fact could avoid repeating Boolean search. | [2026-12-05-tgc-original-cnf-replay](../../../docs/run-log.json) |
| [0024](computed-divisors-v21/0024-Clarify-the-preparation-and-proof-scopes-of-early-so.patch) `434873b8` | Replay scope | Clarifies which preparation and proof stages the fallback covers. It changes documentation only. | [2026-12-05-tgc-original-cnf-replay](../../../docs/run-log.json) |
| [0025](computed-divisors-v21/0025-Evaluate-computed-Real-divisors-exactly-when-buildin.patch) `470aabfc` | Computed divisors | Evaluates the denominator’s exact nonzero side condition and keeps the original arithmetic syntax in the challenge. The alternative and controls are described above. | [Queue](computed-divisors-v21/README.md) |
| [0026](source-facts-v22/0026-Expand-source-indexed-Real-preprocessing-facts-into-.patch) `27fe5c39` | Explicit proof facts | Retains the original occurrence count and reads source references, signed combinations, substitution, normalization and closure. The independent kernel checks the resulting proof. | [v22 recovery](source-facts-v22/README.md), SLURM `491611`, `491613`, `491617` |
| [0027](conjunct-projection-v23/0027-Check-supplied-Boolean-conjunction-paths-in-v5-sourc.patch) `a26799f6` | Selected conjunction premises | The downstream producer checks the path supplied by Primo and constructs meet eliminations under the same source guard. | [v23 recovery](conjunct-projection-v23/README.md), SLURM checker build and suites `492170` |
| [0028](native-real-definitions-v24/0028-Read-fresh-Real-ITE-definitions-alongside-original-C.patch) `a5bb7b04` | Fresh Real ITE names in original-CNF Alethe conflicts | Primo supplies earlier definitions. The downstream producer checks and binds them with its existing Real ITE reader. | [v24 recovery](native-real-definitions-v24/README.md), SLURM 492653, 492665 and 492704 |

The [v21 queue](computed-divisors-v21/README.md) has all 25 patches in order,
the exact-commit bundle, the v20 and upstream references, and a standalone
recovery archive. Its [path inventory](computed-divisors-v21/inventory.tsv) identifies the Git blob on each side of
the measured v20 delta. The [v22 queue](source-facts-v22/README.md) contains all 26 patches, an
exact-commit bundle, and an independently restorable archive with the base,
v20 and v21 references. No upstream review, handoff or acceptance of either
new patch is recorded.

## Conjunction premises, patch 0027

Two reductions of frozen cases 13 and 56 retain a solved equality and a
negative inequality inside a single top-level conjunction. Splitting them
into separate assertions changes the source ordinals. Primo now identifies
each needed child in the written assertion and records its path, the equality
used for substitution, and the rewritten signed literal. The v5 prefix
preserves the original assertion as the common premise.

| Review item | Downstream implementation |
|---|---|
| Primo responsibility | Bind a written child to the result of its frontend translation before folding the enclosing conjunction. Select the positive conjunction path, preserve the actual substitution and name the resulting prepared input. |
| uM responsibility | Validate the path alphabet and earlier reference in the v5 reader. In the proof producer, check the And operator at each edge, apply meet elimination under the source guard, and prove any normalization to the named leaf. |
| Kernel and challenge | Patch 0027 changes the source-prefix reader, proof producer and producer documentation. The existing kernel checks the resulting proof against the original challenge. |
| Alternative for Mirek and the Primo owner | A Primo-side producer linked to the uM theorem libraries could emit the same meet eliminations and leaf normalization. This would place serialization and library compatibility in Primo. |
| Maintainer decision | This is a downstream interface choice for joint review. Handoff and upstream inclusion are unconfirmed. |

The [v23 queue](conjunct-projection-v23/README.md) preserves the upstream base
`e43fd815`, the measured v22 comparison `27fe5c39` and the exact downstream
tip `a26799f6`. The [file inventory](conjunct-projection-v23/inventory.tsv)
records the blob changes. An offline clone passed Git object checks and bundle
verification. Reapplying all 27 patches to the archived base reproduced the
exact tip tree.

**What the kernel checked.** At Primo `e6943a3d`, SLURM 492187 proved the
two reduced negative units in their original, nested and folded-conjunction
forms. The expected projection and substitution were consumed in all six.
Each rejected five damaged rows. Removing or guarding the equality produced
SAT according to Z3, and both reuse of the prefix and reuse of the proof
failed on each changed challenge. The [fixture digests](../../../docs/evidence/data/qflra-v23-projection-controls.json)
identify the exact inputs, prefixes and proofs. In the 395-input array,
190 inputs verified in the array. A retry with the same 30-second proof-stage
timeout brought the total to
191 different verified inputs, including all 184 v20-verified inputs. The [per-input ledger](../../../docs/evidence/data/qflra-v23-conjunction.csv)
keeps the original array timeout and the retry. Each array task requested
1 CPU, 5 GiB and 26 minutes with process memory and file-size limits. The
retry requested 1 CPU, 4 GiB and four minutes with no shell limits.
The comparison column uses Primo `461c857f` and uM `27fe5c39` (job 491772).

### Responsibilities retained by Primo after patch 0027

- **Scoped source terms, Primo `e7f5a0b9`.** Primo follows the body of a written `let` at
  the same projection path and records the actual scoped child TermId.
  The existing uM reader already evaluates that binding. SLURM 492320
  includes nested shadowing in both reduced families.
- **Optional interval conflicts, Primo `c9022262`.** Primo records the row and contributing
  endpoints during refinement. This export requires nonempty support consisting
  entirely of signed terms with an earlier source-graph entry. At a contradiction
  it emits unit premises and
  asks its existing Farkas reconstruction to compute exact coefficients on
  that support. The downstream uM prover consumes its existing v2 weighted
  Alethe conflict and LRAT proof. SLURM 492265 independently checked the
  strict and chained examples. The reader rejected both all-zero coefficient
  lists because their entries must be positive. The kernel rejected
  the old proofs on six SAT source controls. These changes add no uM patch.
  See the [interval design](../../../docs/leads/preprocessing-bound-tightening.md#source-proof-of-an-interval-conflict)
  and [fixture digests](../../../docs/evidence/data/qflra-interval-source-controls.json).

The scoped-body candidate reached 201 of 395 UNSAT inputs in its frozen
array, including all 184 v20-verified inputs. The previous array on the
interval candidate verified 191. Ten additional original inputs completed.
For clock-synchronization row 132, job 492368 records the actual source
paths and the substitution steps consumed by the proof producer. All 105
SAT models passed the separate Dolmen stage and all 1,000 differential cases
passed. Compare the [interval array](../../../docs/evidence/data/qflra-v23-interval.csv)
with the [scoped-body array](../../../docs/evidence/data/qflra-v23-let.csv) by input digest.

### Scoped aliases, composed substitutions and the original-CNF replay

Primo owns two further premise-selection decisions. At `e8b48d8f` it
composes up to eight accepted Real definitions in a signed comparison. At
`71135a19` it follows a used Boolean alias in the scope of its right-hand
side. uM v23 checks the resulting individual substitutions and projections
with the same operations as before. Job 492512 traced both substitutions,
rejected four missing or guarded equality controls, and exercised five source shapes
on each of two reductions. Its interval coefficient control changes a positive weight and
fails cancellation. The [fixture receipts](../../../docs/evidence/data/qflra-v23-alias-controls.json)
identify the checked inputs and proofs.

Primo can also supply only its Alethe arithmetic clauses. In this route uM
constructs Boolean clauses from the original challenge and checks the
arithmetic clauses selected by LRAT. The prepared SMT-LIB output contributes
no assertion to the challenge. Job 492595 checked 60 original inputs that
missed the latest default replay. A generated Real ITE name blocked the
reader on 102 others. Primo can discard whole closed lemma groups mentioning
these names and renumber the survivors. Job 492638 independently checked 32
more inputs this way, including the fourth original early contradiction,
`fs_not_sc_seen.base.smt2`. Of the 60 raw-sidecar successes, six already had a proof in the earlier
218-input union. All 32 filtered successes were additional to that union.
This pruning adds no checker operation. These
certificates establish the original results through a different Boolean
encoding. Proofs for the four default early transformations remain open.

### Optional Real definitions for Alethe, patch 0028

| Decision for review | Implementation and evidence |
|---|---|
| What Primo owns | The name, sort, dependency order and defining conditional come from the same preprocessing configuration as the Alethe export. Its replay driver selects and serializes the definitions. |
| What the uM prover owns | Before reading Alethe clauses, `--real-definitions FILE` imports the definitions using the v3 binding operation. A name must be fresh. Its branches must be Real and its guard Boolean. Each use denotes that conditional. The original source CNF still supplies the assertions. |
| Why accept this downstream | The raw reader rejected 102 sidecars at an unknown name. Inlining the full ITE made the weighted polynomial reader reject the term on rows 205 and 220 (492615). Binding names in the prover checked 42 of the 102 with the independent v23 kernel (492665). The source-only filter checked 32 of these. Ten inputs used the additional route. |
| What joint review can choose | Keep the optional prover input, or have Primo emit sufficient lemmas over original source terms. In the measured source-only alternative, row 267 lost its refutation after the affected lemma groups were omitted. The kernel accepted the complete sidecar with definitions. |
| Tests and recovery | The exact [v24 queue](native-real-definitions-v24/README.md) records the base, tip, patch order, file inventory, checksums and offline archive. Job 492704 checked a conflict using the actual original conditional, six malformed or mismatched definition inputs and a changed satisfiable source. The offline clone and all 28 patch applications reproduced the tip tree. |
| Upstream status | The working `smt` branch is downstream. Handoff and adoption by Mirek remain unconfirmed. |

The pilot in job 492653 used v23 with the production CLI diff applied. The
exact v24 commit in 492704 additionally contains the documentation and
regression fixture. The [per-input ledger](../../../docs/evidence/data/qflra-original-proof-coverage.csv)
records the proof hashes and route overlaps.

**Confirmation on the exact queue tip.** SLURM 492819 regenerated and
checked all 315 previously successful originals on Primo `8c790d6c` with
uM `a5bb7b04`. This includes the 42 chosen for original-CNF replay with
Real definitions. For each of those 42 both the prover and the independent
kernel came from the archived v24 build. The [315 receipts](../../../docs/evidence/data/qflra-confirmed-originals.csv)
identify the retained proof and original challenge by SHA. The confirmation
used a 120-second limit for proof production.

### Original-CNF assignment refinement in Primo

Primo selects arithmetic premises from a satisfying assignment of the
source CNF augmented with the existing sidecar, order lemmas and diagnostic
tautologies. Its existing exact multiplier solver supplies Alethe weights.
The reference between a Boolean variable and a source comparison is used
only to search for candidate clauses. Final replay uses source terms and
weights with the existing v24 prover and standalone kernel. This procedure
adds no uM patch. Mirek can review the use of the native DIMACS clause
order as a downstream diagnostic interface. A change to that order can
disable the search. It cannot certify a proof on its own.

The smallest original input was `sal/pursuit/pursuit-safety-2.smt2`
(5,500 bytes). Job 492962 learned 36 conflicts and obtained a kernel
proof. Job 492965 removed its final disjunction of equalities. Both
solvers recognized the changed file as SAT and the kernel rejected reuse
of that proof. Ownership of this premise search stays with Primo.

SLURM 493088 reproduced the first eleven size-ranked outstanding originals
using the maintained Primo driver at `db0cc059` and the archived v24
producer and kernel. The signed arithmetic rows, model selection and exact
multiplier adapter belong to Primo qualification. Mirek can review this
allocation using the [per-input receipts](../../../docs/evidence/data/qflra-smallest-confirmed.csv)
and the changed-source control in job 492965.

### Original-CNF guided search and the large-file assertion cores

| Decision for review | Evidence and ownership |
|---|---|
| Selection of arithmetic conflicts | Primo qualification constructs the auxiliary query, asks Primo for conflicts, matches equivalent signed half-spaces, and supplies exact weights to the existing v24 Alethe producer. Pilot 492975 obtained 65 of the 80 outstanding proofs this way. Model-directed search in 493017 recovered twelve more. |
| Selection of assertions on the largest inputs | Z3 supplies candidate assertion indices. Primo uses them only for search. SLURM 493269 obtained three proofs checked against the full original challenges. Each selected five assertions. |
| Scope of the checker | uM constructs the original challenge and checks the arithmetic and propositional proof using the existing v24 operations. Numeric IDs from diagnostic capture are local to one invocation. Job 493250 rejected a corrupted learned multiplier on the smallest outstanding input. |
| Interface question for Mirek | Primo's downstream diagnostic code currently reads the native CNF marker order and the producer's SAT command line. The final proof contains terms and weights. Mirek and the Primo owner can decide whether to support a stable diagnostic atom map or keep the adapter downstream. No additional uM proof rule was needed for these inputs. |
| Recovery and upstream status | The working `smt` checkout is still at `a5bb7b04`. The [v24 queue](native-real-definitions-v24/README.md) records the exact commits, ordered patches, offline history and checksums. Replaying all 28 patches offline again produced tree `1119271f3beda7964d7fa30be299bdfd58431d9d`. Upstream review and integration remain for the owners. |

The first complete standalone replay in 493398 passed 395/395 original
challenges. Job 493435 repeated this check using the 315 regenerated proofs
from 493176 and all 80 proofs from the final size-ranked array 493411. All
184 v20 baseline originals are present. Dolmen validated 105/105 SAT models
separately in 493174. The [frozen proof ledger](../../../docs/evidence/data/qflra-frozen-unsat-proofs.csv)
and [model ledger](../../../docs/evidence/data/qflra-frozen-sat-models.csv)
locate the individual receipts. The four direct early-default explanations
and rule-specific consumed-step controls remain a Primo evidence question.
The corpus result by itself gives Mirek no reason to extend uM's trusted
kernel for these cases.
