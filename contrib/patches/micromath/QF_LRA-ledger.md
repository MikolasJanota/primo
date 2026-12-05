# uM change ledger for Primo's original QF_LRA proofs

Mirek's decision concerns where to construct evidence. The acceptance test fixes
what that evidence must establish. The final uM kernel verdict must apply to a
challenge built from the original SMT-LIB assertions. Primo can change how it
explains a preprocessing step without changing the statement of the challenge.

The [Primo rule inventory](../../../docs/leads/alethe-certificate-coverage.md#gaussian-row-and-substitution-inventory) describes the Gaussian row operations. The [v20 replay audit](../../../docs/leads/alethe-certificate-coverage.md#source-audit-of-qf-lra-preprocessing) describes the reconstruction paths.

## Decision record

| Change | Implemented responsibility | Alternative for assessment | Status |
|---|---|---|---|
| Computed Real divisors, patch 0025 | The uM statement reader keeps the source operation and checks the value of its denominator. Primo already folds the divisor when building its internal term. See the worked example below. | Keep the restricted reader and build a checked source adapter. The adapter would have to prove that replacing the divisor by its literal value preserves the original statement, with an independent representation of the original term. Supplying only Primo's simplified assertion changes what the kernel checks. | Implemented and tested downstream. Mirek's decision is open. |
| Gaussian elimination | Primo already chooses the pivot and performs exact row operations. The v20 source prefix omits their dependencies. | Primo could emit its selected source equations and multipliers for a uM prover routine that builds an equality proof using existing kernel operations, or expand the combination and substitution into existing equality and arithmetic proof operations. A checker that searches for pivots again would duplicate Primo's choice and could find a different proof. | Design under development. The reader change introduces no Gaussian rule. |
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

The [v21 queue](computed-divisors-v21/README.md) has all 25 patches in order,
the exact-commit bundle, the v20 and upstream references, and a standalone
recovery archive. Its [path inventory](computed-divisors-v21/inventory.tsv) identifies the Git blob on each side of
the measured v20 delta. No upstream review, handoff or acceptance of patch
0025 is recorded.
