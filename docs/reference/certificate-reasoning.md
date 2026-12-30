# How a proof reaches the empty clause

In [the first example](certificate-production.md#real-inequalities), Primo
printed `unsat`, Carcara printed `valid`, and the uM kernel printed
`challenge proven`. To understand why we ask three different programs,
follow the same three inequalities through the proof.

## One contradiction, two kinds of reasoning

Give each comparison a propositional name. The third column rewrites the
inequality so that we can add the left and right sides separately.

| Name | Source assertion | Form used in the sum |
|---|---|---|
| $A$ | $x+y \le 2$ | $x+y \le 2$ |
| $B$ | $x \ge 2$ | $-x \le -2$ |
| $C$ | $y > 0$ | $-y < 0$ |

Each weight is one. Both variables cancel. The third inequality is strict,
so adding the three would give $0 < 0$. We have proved that the comparisons
cannot all hold. In clause form the arithmetic result is
$\neg A \lor \neg B \lor \neg C$.

The clause also holds at $x=y=0$, where $A$ is true and $B,C$ are false.
To refute this particular input we need the assertions as well. The following
is a schematic resolution proof. Its names illustrate the dependencies.
Primo can assign different numbers or simplify the example during preprocessing.

| Start with | Resolve with | Result |
|---|---|---|
| $\neg A \lor \neg B \lor \neg C$ | $A$ | $\neg B \lor \neg C$ |
| $\neg B \lor \neg C$ | $B$ | $\neg C$ |
| $\neg C$ | $C$ | Empty clause |

The empty clause is false under every assignment. In the
[fragment example](certificate-production.md#replay-the-three-intermediate-exports)
the Alethe file ends after the arithmetic clause. The external prover supplies
the resolution argument. In a complete Alethe file the checker must be able
to follow the proof all the way to the empty clause.

## How the theory changes the proof

**Uninterpreted functions.** In the [UF example](qf-uf-conflicts.md),
one branch implies $a=b$ and the other implies $a=x=c$. Equality is
preserved by function application. The first branch forces $f(a)=f(b)$
and the second forces $f(a)=f(c)$. The source denies both. Each conflict
provides a clause excluding one branch. The Boolean proof uses the
disjunction to show there is no third branch. A checker must account for
every equality used along the path, including the two edges through $x$.

**Integers.** The [integer example](qf-lia-certificates.md#integer-rule-and-supported-fragment)
has $3x+2y \le 4$, $y \ge 1$ and $2x \ge 1$. Adding twice the second
bound in its upper-bound form yields $3x \le 2$, hence $x \le 0$ for
integer $x$. Dividing $-2x \le -1$ by two and rounding down gives
$-x \le -1$. The two cuts sum to $0 \le -1$.
Over the reals, $x=1/2$ and $y=1$ satisfy the original inequalities.
This is why the integer certificate names intermediate cuts and records
the divisor at each step.

## What connects the clauses to the source?

A solver can replace an assertion by several simpler clauses and introduce
names for subformulas. Call the resulting problem the **prepared statement**.
If a checker starts from these clauses, its conclusion concerns that statement.
For an original-input proof, each used clause needs a reason that reaches
back to the assertions. A projection can select one conjunct. A substitution
also needs the equality that justified replacing a term.

Primo has two reconstruction routes for checked Real proofs. The source
route uses clauses derived from the original assertions and the retained
arithmetic lemmas. The prepared route starts with the final Boolean
refutation, finds the prepared clauses it used and proves those obligations
from the source. The [worked reconstruction](../evidence/alethe-prefix.md)
shows why a missing bridge can leave a local Boolean query satisfiable
even when the original SMT problem is inconsistent.

Symmetry breaking presents a different problem. The assumption $x \ne b$
can remove genuine source models. In the {ref}`predicate example <uf-exchange-examples>`,
the exporter first proves the restricted case. It then uses the same
closed theorem with the two values exchanged. The two applications cover
the original choices without making the restriction a source assertion.

## Representation and lifetime

For one checked Real query, the frontend owns the terms. The exporter
retains the assertion syntax, SAT bindings, preprocessing facts and
weighted conflicts in an `AletheProblem`. Its term IDs stay valid through
the consumer call. The SAT backend and clausifier can already have been
destroyed. The [implementation walkthrough](certificate-production.md#how-a-checked-proof-reaches-disk)
links each operation to its owner.

CaDiCaL supplies a propositional proof trace in LRAT format. An input clause
number means a position in a particular ordered input. Reordering the
clauses while retaining the old numbers can silently change which fact a
step cites. Primo's `AletheLratSlice` keeps the dependencies needed to
derive the empty clause. The writer translates them into named Alethe
steps. Related local queries can [share a SAT session](../implementation/sat.md#incremental-proof-logging-for-local-alethe-queries)
when they use the same base clauses. A proof label that depends on a
local assumption must stay inside its scope until discharge.

## Where independent checking begins

Carcara checks the candidate against Primo's saved copy of the original
input. The public exporter publishes the proof only after that check.
For a separate uM check, the challenge builder reads the chosen statement
and axioms into a `.umd` file. The translator constructs a `.ump` solution.
The kernel checks those two files. We still rely on the challenge builder
to represent the intended SMT-LIB statement faithfully.

Keep the source, proof, challenge and solution together. To see why this
matters, the {ref}`replay controls <uf-object-replay>`
pair a valid solution with a changed challenge. The kernel rejects it.
The [next chapter](certificate-symmetry.md) shows how a proof can
temporarily restrict the search while keeping the challenge unchanged.
