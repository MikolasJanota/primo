# Integer split elimination during certificate reconstruction

Status: implemented bounded baseline, with SLURM qualification complete. The
checklist below was written before implementation. This is an
original bounded reconstruction strategy based on the split-elimination argument
in the current LIA design discussion. It is not a complete branch-and-bound
proof transformation, an implementation of full Omega, or main-search replay.
The existing integer cut instruction and its independent checker are unchanged.

## Proof rule and invariant

All inequalities in the reconstruction database have integer coefficients and
are consequences of the original selected conflict premises. Write a proposed
split as `d*x <= k`, where `d` is an integer vector and `k` is an integer. Its
integer complement is `-d*x <= -k-1`.

Suppose a checked nonnegative rational combination refutes the database plus
one split assumption. Clear multiplier denominators. If the split assumption
has positive integer weight `alpha`, omit that assumption from the combination.
Exact cancellation leaves the globally valid inequality

```text
-alpha*d*x <= c,       c + alpha*k < 0.
```

The existing cut with divisor `alpha` yields
`-d*x <= floor(c/alpha) <= -k-1`. This discharges the assumption into a globally
valid integer bound. If its weight is zero, the same combination already
refutes the database without the split. Applying this operation to refutations
of both alternatives yields opposing bounds; a divisor-one cut combines them
into a contradiction. Never delete an assumption from an already rounded child
proof using this linear argument.

The implementation probes only one temporary assumption per LP query.
Every learned bound immediately becomes a checked, assumption-free cut in the
root database. Repeated probing may use those global cuts. There is no nested
conditional rounding to discharge, and no claim to reconstruct arbitrary DFS
proofs. This restriction is deliberate: it gives an inductive proof obligation
for every emitted cut, independent of main-search history.

## Worked elimination

Let integer `x,y` satisfy the four root rows

```text
A:  x+y <= 1       B: -x-y <= -1
C:  x-y <= 0       D: -x+y <= 0.
```

These force `x=y=1/2` over the rationals. Split on `x<=0` versus
`-x<=-1`. The low branch has the linear refutation
`B + D + 2*(x<=0)`, whose sum is `0<=-1`. Removing the temporary assumption
leaves `-2*x<=-1`; divide by two and floor to obtain the global cut `-x<=-1`.
The high branch has the linear refutation `A + C + 2*(-x<=-1)`.
Removing that assumption leaves `2*x<=1`; the same divisor gives `x<=0`.
Their divisor-one sum is `0<=-1`. Only the original rows and these three cuts
appear in the certificate; neither split assumption is a premise of its output.

The helper test constructs both discharged cuts explicitly. The search may
finish sooner: after the first integer cut, its assumption-free root LP is
already inconsistent, and a direct linear witness can close it. That uses the
same checked cut rule and does not require refuting the second branch again.

## Ownership and operations

- {liasplitsource}`LiaCertificatePremise, LiaCertificateCut, and LiaCertificateResult <src/theory/arithmetic/lia_certificate.hpp>` keep
  original-premise IDs followed by topologically ordered cut IDs. All numeric
  payloads are owned `util::Rational` values; no terms or SAT state are retained.
- The {liasplitsource}`split reconstruction module <src/theory/arithmetic/lia_split_certificate.cpp>` owns its global row database, strongest
  bound index, proof DAG and private rational-feasibility model. It calls the
  existing {liasplitsource}`reconstruct_lra_certificate <src/theory/arithmetic/lra_certificate.cpp>` to recover and independently validate
  linear multipliers for a root database plus a temporary split assumption.
- The private model uses the existing {liasplitsource}`LraTableau <src/theory/arithmetic/lra_tableau.hpp>` feasibility interface, with
  fresh variables and private explanation labels, following the existing LRA
  reconstruction pattern. No main-solver tableau or explanation is borrowed.
- Probe primitive unit directions and sparse pair sums/differences around the
  private model, including adjacent integer thresholds. This is an explicitly
  bounded heuristic, not a completeness result. Rebuild the model after learning
  a stronger root bound; deduplicate bounds to avoid repeating useless cuts.
- First retain the current projection fast path. Invoke split reconstruction
  only when that attempt returns `NotFound` or `ResourceLimit`, so previously
  successful projection certificates remain unchanged. The two attempts have
  separate bounded work, with counters distinguishing their cost.
- Never serialize a temporary assumption. Finish by pruning unused cuts and
  replaying the complete result with `check_lia_certificate` on original premises.
  Interruption, exhausted budgets, or absence of a proof remains inconclusive.

## Bounds, counters and verification obligations

The split attempt defaults to 256 witness checks, eight source variables and
64 original premises. It separately applies the existing caps of 8,192 cuts,
4,096 active rows and 1,024 digits per integer. A rational feasibility check
retains its existing cancellation contract;
no new completeness or polynomial bound is asserted for its pivot work. For
`q` probes over `m` global rows, witness recovery performs at most `q` private LP
calls; sparse directions are quadratic in the deliberately bounded variable
count. Proof storage is bounded by the cut/row budgets.

The {liasplitsource}`export collector <src/smt/cnf_export.cpp>` exposes probe/model
checks, refuted assumptions, learned split cuts, model pivots,
and successful split reconstructions in result/export statistics. Preserve the
projection attempt counters as part of total work, including failed attempts.

The {liasplitsource}`focused regressions <tests/unit/lia_certificate_tests.cpp>`
cover positive split weights with negative fractional rounding;
zero-weight discharge; repeated global learning; no assumption in the output;
SAT and inconclusive cases; cancellation and budget exhaustion;
independent rejection of corrupted weights/divisors; and the existing Pugh
§2.3.3 four-inequality regression. The latter has an existing cut-only proof but
is not solved by the current projection baseline. The exporter regression
already checks fallback success and serialization. The fresh
{liasplitsource}`1,000-case reference/certificate gate
<scripts/fuzz_lia_split_certificates.py>`, native checks, sanitizers and real
unresolved-core comparison have completed in SLURM; results follow below.
Proof correctness and coverage are separate from timing claims.

## Qualification on 13 November 2026

Native revision `6e8a7377` was built in SLURM job `387606`. Job `387732`
passed `make check` (50 C++ tests; 411 Python tests run, two skipped) and
`make asan-test` (50 C++ tests). Four workers in job `387733` checked 1,000
generated LIA inputs against Z3: 409 SAT agreements and 591 UNSAT certificates
independently replayed for integer arithmetic and checked for propositional
UNSAT with CaDiCaL. There were no wrong answers, crashes, invalid certificates,
timeouts or inconclusive results. All 200 translated/rescaled variants of the
projection-incompleteness regression exercised this fallback and verified;
202 generated inputs exercised it in total.

Job `387962` then replayed the frozen set of 99 original reconstruction failures
using CORE reduction, a 5 GiB process/address-space limit and no external
stage-time or file-size caps. All 99 were still native reconstruction failures
in the preceding baseline replay (`a5123159`). With the new implementation,
six produced certificates accepted by Micromath's kernel at `62353d2d`:

| Input within the QF_LIA corpus | Witness checks | Learned split cuts | Published cuts | Certificate bytes |
| --- | ---: | ---: | ---: | ---: |
| `prime-cone/prime_cone_unsat_3.smt2` | 101 | 13 | 13 | 1,324 |
| `prime-cone/prime_cone_unsat_4.smt2` | 119 | 15 | 14 | 1,750 |
| `prime-cone/prime_cone_unsat_5.smt2` | 174 | 19 | 14 | 2,186 |
| `prime-cone/prime_cone_unsat_6.smt2` | 253 | 23 | 17 | 2,771 |
| `tightrhombus/tightrhombus-273-245-0.smt2` | 45 | 10 | 12 | 1,086 |
| `tightrhombus/tightrhombus-283-245-0.smt2` | 45 | 10 | 11 | 1,059 |

Witness checks include temporary-assumption probes and the final assumption-free
linear witness. Learned cuts count search work; published cuts include the final
refutation and exclude discarded proof nodes. The 93 remaining cases stayed inconclusive:
88 reported reconstruction resource limits, four reported no proof found, and
one reached the internal 60-second reconstruction deadline. Of those 93,
87 made no split LP query (the deadline case plus eligibility/setup limits;
the precise guard was not logged), two exhausted the 256-witness budget, and
four exhausted the chosen directions without finding a refutable assumption.
This is evidence for a bounded additional proof mechanism, not complete LIA
reconstruction or a general runtime improvement.

The [qualification ledger](../coverage/lia-split-elimination-20261113.json)
records input identities, baseline/candidate outcomes, counters, binary hashes,
seeds, commands and resource limits. The
[small input](../../benchmarks/certificate-regressions/lia-split-20261113/example.smt2)
and its unchanged-format
[integer-cut certificate](../../benchmarks/certificate-regressions/lia-split-20261113/example.sexp)
come from the generated gate. That pair passed Z3 agreement, independent
integer-cut replay and Boolean UNSAT checking; it has not separately been
replayed by Micromath. The six real certificates above passed the kernel.
Source-to-CNF transformation remains trusted in both checks.

A [four-case follow-up](../coverage/lia-split-followup-20261113.json), job
`389153`, covers reconstruction failures newly classified by the completed
581-case streaming run and omitted from the original 99-case selection. All
four again reached main UNSAT and completed CORE reduction, but none exported
a certificate: two exhausted the selected split directions, one hit a resource
limit without a split query, and one reached the internal reconstruction
deadline. Across both selections, six of 103 reconstruction failures now have
kernel-verified certificates; 97 remain failures in native proof reconstruction.

The [final failure inventory](../coverage/arithmetic-failure-breakdown-20261114.json)
separates those 97 from 46 native `std::bad_alloc` errors, one native SAT-adapter
API-state error, 303 checker-side allocation diagnostics and eight other
checker proof-production errors. The 46 allocation-error logs do not establish
whether main UNSAT or CORE extraction completed: the
{liasplitsource}`collector's broad export exception path <src/smt/cnf_export.cpp>`
can discard phase statistics. Serialized certificate sections use
{liasplitsource}`file-backed ConflictSpool sections <src/smtlib/conflict_spool.cpp>`,
but CORE mode retains clause vectors in the
{liasplitsource}`collector <src/smt/cnf_export.hpp>` and loads a fresh SAT backend
through {liasplitsource}`select_unsat_subset <src/sat/clause_subset.cpp>`;
streaming text therefore does not eliminate all export-related memory.
Those retained structures are identified overhead, not a demonstrated cause
of the recorded allocation failures. The 5 GiB child limit applies to virtual
address space, separately from the 5 GiB SLURM job-memory allocation.

Whole-tree static analysis covered 145 translation units. The unused-include
gate passed and the new implementation `.cpp` had no direct clang-tidy
diagnostics. Its header received the repository-conventional `#pragma once`
portability warning; existing project-wide style/missing-include findings
remain. This is not a claim that the entire static-analysis baseline is clean.

## Sources and implemented subset

The split rule above is our original design derivation. Its proof is the
cancellation and integer-floor argument in this page, not an attribution to a
solver implementation. Pugh's expanded *Omega Test*, §2.1 {cite:p}`pugh1992omega`, supplies the existing
integer normalization/cut operation; the projection baseline uses §2.3.1 real
shadows. Those existing mechanisms are not reimplemented here. General
branch-dependent rounded derivations, split-tree replay, dark shadows and
splinters remain outside this implementation.
