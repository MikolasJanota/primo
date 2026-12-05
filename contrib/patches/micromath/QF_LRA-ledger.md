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

## Change and recovery index

| Queue positions | Revisions and responsibility |
|---|---|
| 0001–0008 | Allocation diagnostics, streamed LRAT deletions, definition indexing and slot-array growth through `f7d0165`. The [existing handoff record](README.md) tracks the memory work separately. |
| 0009–0013 | Checked Alethe conflict readers for LIA, LRA and object equality, declaration checks and prepared-clause reference documentation through `4e76b0c`. |
| 0014–0018 | Source clauses and mixed LRAT/theory replay, normalization, Real conditional definitions, and guarded equality substitution through `f6f7fe7`. |
| 0019–0022 | Prover-side case reconstruction, order consequences and literal-binding transport through `49283f5`. The exact diffs distinguish probes from the later checked-unit change. |
| 0023–0024 | Original Boolean CNF fallback for early contradictions and its scope documentation. The v20 implementation was measured at `9137d451`. Its documentation tip is `434873b8`. |
| 0025 | Computed denominators at `470aabfc39ed097dd600cdb88992a0b15d1fe19b`. Upstream base `e43fd815e257b2405b234774fa4fa02ae89c8d3d`. |

The [v21 queue](computed-divisors-v21/README.md) has all 25 patches in order,
the exact-commit bundle, the v20 and upstream references, and a standalone
recovery archive. Its [path inventory](computed-divisors-v21/inventory.tsv) identifies the Git blob on each side of
the measured v20 delta. No upstream review, handoff or acceptance of patch
0025 is recorded.
