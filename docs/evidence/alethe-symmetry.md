# Discharging symmetry restrictions

Primo's experimental QF_UF exporter can certify three input patterns.
With `--uf-symmetry-breaking --export-alethe`, **Primo writes the proof
and Carcara checks it against the original input before publication**.
Independent replay in uM is a separate operation.

| Implemented in the CLI | What the certificate shares | Evidence |
|---|---|---|
| One pair and three assertions | A Boolean lemma applied twice | [Two-value exclusion](#checking-a-single-two-value-exclusion) |
| 2–16 independent pairs in one assertion | One restricted SAT refutation followed by two applications per pair and a final application | [Proof sizes and checker results](#measuring-the-cost-of-guard-projections) |
| A conjunction starting with binary `distinct`, one pair and one exclusion | A restricted UF proof applied in both orders of the object constants | [SEQ032 and SEQ015](#replaying-the-source-conjunction) |

The [symmetry chapter](../reference/certificate-symmetry.md) gives the
input requirements and commands. Here we derive the proof obligations
and examine which experiments established each technique. In particular,
the 64-pair experiment below constructed a proof directly in uM.
The CLI accepts at most 16 independent pairs.

(why-a-restricted-proof-needs-a-second-argument)=
## How one refutation can cover both choices

Suppose the input $\varphi$ requires $t$ to equal one of two distinct
values $a$ and $b$. Let $P$ exchange the names $a$ and $b$ while
leaving $t$ fixed. Following the
[symmetry chapter](../reference/certificate-symmetry.md#why-the-solver-may-restrict-a-choice),
we write $P[B]$ for the formula obtained by applying this exchange
to the restriction $B$.

| Restriction | What it rules out | Remaining choice |
|---|---|---|
| $B=(t\ne b)$ | $t=b$ | $t=a$ |
| $P[B]=(t\ne a)$ | $t=a$ | $t=b$ |

Every model of $\varphi$ must satisfy one of these restrictions.
In the [three-assertion example](../reference/certificate-symmetry.md#one-pair-and-three-assertions),
the input also requires each equality to imply the other. This lets
the proof rule out both remaining choices.

1. The detector checks that exchanging $a$ and $b$ preserves the input.
2. The exporter uses the same lemma twice. The first application
   derives $b=t$, contradicting $B$. With the arguments exchanged,
   the second derives $a=t$, contradicting $P[B]$.
3. Carcara checks the resulting Alethe proof against $\varphi$. For
   independent replay, the uM translator builds a kernel proof of a
   challenge derived from that same input.

The distinction is observable on the smallest example. We can count the
restrictions the detector emits, inspect the two applications in the proof,
and remove one assertion to see which inference ceases to hold.

(cert-matching-primo-s-value-restrictions)=
### Matching Primo's value restrictions

Primo implements a subset of Algorithm 1 in Déharbe, Fontaine, Merz
and Woltzenlogel Paleo, *Exploiting Symmetry in SMT Problems*, §4
{cite:p}`deharbe2011symmetry`. It looks for explicit finite choices
among distinct object constants. The detector tests a cycle and a swap,
the generators from §3, Lemma 6. It checks the original assertions and
the restrictions already emitted for earlier groups. The
[implementation note](../leads/uf-symmetry-composition.md#paper-basis-and-implemented-subset)
explains why both checks are needed.

In the two-value case of Theorem 5, Primo can express a choice by
excluding values when the input also establishes distinctness.
To remove an exclusion from a proof, we must establish **coverage**,
meaning that every model of the current premises satisfies at least
one of the two exchanged restrictions.

For the unguarded exclusions, suppose the input asserts that $v_0,\ldots,v_{m-1}$ are pairwise distinct and
is invariant under their permutations. Let $t_0,t_1,\ldots$ be terms
fixed by those permutations. Primo can exclude $t_i=v_j$ for $j>i$,
processing the terms in order.

Take $B=(t_i\ne v_j)$ and let $P$ exchange $v_i,v_j$.
Then $P[B]=(t_i\ne v_i)$. The two restrictions cover
all models of the input because

$$
v_i\ne v_j \quad\Longrightarrow\quad
(t_i\ne v_j\lor t_i\ne v_i).
$$

If both disjuncts failed, transitivity would give $v_i=v_j$.
Every earlier row excluded both values, so the exchange permutes its
exclusions. Earlier exclusions for $t_i$ mention neither value.
Consequently we can remove restrictions in reverse order. At each
step the exchange preserves the conjunction of remaining restrictions.

### Checking a single two-value exclusion

Take $i=0$ and $j=1$. Write $a=v_0$, $b=v_1$ and $t=t_0$. Exchanging $a$ and $b$ leaves
$t$ fixed. Write $P$ for this exchange and $B=(t\ne b)$ for the
proposed exclusion. Thus $P[B]=(t\ne a)$. We will show how one lemma refutes both cases.

Let $p$ abbreviate $a=t$ and $q$ abbreviate $b=t$. The
{download}`two-value input <../../scripts/qualification/uf_swap/exclusion.smt2>`
asserts

$$
p\lor q,\qquad(p\Rightarrow q)\land(q\Rightarrow p),\qquad a\ne b.
$$

The first assertion requires at least one choice. The second makes
each choice imply the other. The third prevents both from holding
at once. Exchanging $a$ and $b$ reverses the disjunction, interchanges
the implications and reverses the disequality. Thus their conjunction $\varphi$ satisfies
$P[\varphi]\Leftrightarrow\varphi$.

**Refuting the exclusion.** We use the Boolean lemma
$L(u,v)=((u\lor v)\land(u\Rightarrow v))\Rightarrow v$.
If $u$ holds, the implication gives $v$. Otherwise the disjunction
gives $v$. This proof is independent of the input.
The first assertion and the forward implication give $q$ by $L(p,q)$.
Hence $b=t$, contradicting the proposed exclusion $t\ne b$.

**Refuting the exchanged exclusion.** Read the first assertion as
$q\lor p$ and use the reverse implication. The instance $L(q,p)$
now gives $p$, contradicting $t\ne a$.

**Closing the proof.** Both conclusions follow from the original
assertions alone. Combining $a=t$ with $t=b$ gives $a=b$, contradicting
the third assertion. This is exactly where the proof uses coverage.
The premise $a\ne b$ rules out simultaneous failure of the two
exclusions, or equivalently entails $\neg q\lor\neg p$.

The {download}`control <../../scripts/qualification/uf_swap/coincident.smt2>`
omits $a\ne b$. Both applications of $L$ still go through, but now
$a=b=t$ is a model. In this model both exclusions fail.

**What Primo detects.**
{symproofsource}`UfSymmetryBreaker::break_symmetries <src/smt/preprocessing.cpp#L5341-L5368>`
checks invariance of the input
and constraints from earlier groups. With Basic preprocessing and UF
symmetry breaking, Primo reported one constraint for the two-value
input with value precedence enabled or disabled, and none for the
control in the default precedence mode. The counter measures detection.

(producing-a-two-value-exclusion-proof)=
### Producing a two-value exclusion proof

The [opt-in exporter](../reference/options.md#two-value-uf-proof) recognizes
the three assertions above in any order. It checks that
{symproofsource}`UfSymmetryBreaker <src/smt/preprocessing.cpp#L5341-L5391>`
found one group with two values, one fixed term and one exclusion.
It then constructs the two instances of $L$ and the equality argument
above. The number of steps after detection is fixed, and the output
size is linear in the printed names.

{symproofsource}`construct_symmetry_alethe <src/smt/alethe_symmetry.cpp>` uses
one query-local `Frontend`. The term manager owns the three roots and
the detected restriction. The exporter examines child IDs only after
detection finishes. It checks both implications by ID and takes their
projection indices from the input. The binder names avoid declarations.
The emitter constructs the closed schema once and writes two
`forall_inst` steps. The {symproofsource}`checked driver <src/cli/checked_alethe.cpp>`
runs Carcara on the original snapshot before publishing. For the exclusion
fixture, the {ref}`v59 translator <restricted-boolean-lemma-replay>`
can consume the published file with `--bool-lemmas`. Its separate reader
limits include 2048 declarations, including unused ones.

This specialized proof does not replay a SAT trace. It handles one
unconditional exclusion with equalities written value first, and the
disequality in either order. The next construction uses one assertion and a different row shape.

## Independent pairs in one assertion

What happens to the size of the proof when there are $k$ independent
pairs of values? For each $i=1,\ldots,k$, take four fresh constants
$a_i,b_i,t_i,u_i$ of one sort. Abbreviate the equalities $a_i=t_i$,
$b_i=t_i$ and $t_i=u_i$ by $p_i,q_i,r_i$, respectively. The input
consists of $k$ rows and a denial of their joint consequence.

$$
\begin{aligned}
D_i &= (p_i\lor q_i)\land(p_i\Rightarrow r_i)
       \land(q_i\Rightarrow r_i)\land a_i\ne b_i,\\
\varphi &= \left(\bigwedge_{i=1}^k D_i\right)
      \land \neg\left(\bigwedge_{i=1}^k r_i\right).
\end{aligned}
$$

Either choice in row $i$ forces $r_i$, so $\varphi$ is inconsistent.
For each row let $B_i=\neg q_i$ and let $P_i$ exchange $a_i,b_i$.
Then $P_i[B_i]=\neg p_i$. The CLI solves the branch that retains
$p_i$ in each row, then removes the restrictions one at a time.

(lifting-restricted-sat)=
### Lifting the restricted SAT refutation

The CLI uses a Boolean parameter for each equality. This allows
one proof to cover every combination of the choices.

For a single row, name the retained equality $p$, the
excluded equality $q$, the consequence $r$ and write $D=p\lor q$ for its domain clause.
Order Boolean slots by input row and map each detector exclusion to
its row by object IDs. Write $T$ for the conjunction of consequences.
The restricted branch uses three facts per row to prove $G\Rightarrow T$, where

$$
G=\bigwedge_{i=1}^{k}
  \bigl((p_i\lor q_i)\land(p_i\Rightarrow r_i)\land\neg q_i\bigr),
\qquad T=\bigwedge_{i=1}^k r_i.
$$

Compared with the input $\varphi$, the premise $G$ omits the denial of $T$,
the implications $q_i\Rightarrow r_i$ and the disequalities $a_i\ne b_i$.

CaDiCaL refutes the clauses of $G\land\neg T$ once. Its LRAT proof
records which clauses justify each inference. The
[current writer](../reference/certificate-symmetry.md#testing-a-smaller-proof)
assumes $G$ locally, obtains each conjunct from this assumption, and
derives $T$ using the recorded dependencies. Discharging $G$ yields
the first theorem. Its Boolean parameters are universally quantified.

To discharge a row, replace its last conjunct by $q\Rightarrow r$.
For clarity we write the arguments in the order (retained, excluded,
consequence). The exporter preserves the input order and locates the
excluded argument by index. Under the new guard,
instantiate the old theorem at $(p,\bot,r)$
and $(q,\bot,r)$ for that row only. The first substitution changes the old triple to
$(p\lor\bot),(p\Rightarrow r),\neg\bot$. These facts follow from the
new row under the assumption $p$. The second substitution gives the
corresponding triple under $q$. Both instances yield $T$, since the
substitutions fix $r$. The domain clause $p\lor q$ discharges the cases.
Setting the unused argument to false is a substitution into a universally
proved Boolean theorem. It never changes an object equality in the input.
Each later schema cites only the preceding universal unit. Finally
substitute the ground equalities and project the original assertions.
No general permutation rule, extra premise or modified challenge is needed.

With $k$ rows there are $k+1$ theorems, $2k$ local applications and
one final application. The {ref}`command <two-value-uf-proof>` accepts
2 to 16 independent pairs. Each theorem projects $3k$ conjuncts.
The number of projections therefore grows quadratically.

**Why the encoding changed.** The original writer at `d21871bd` encoded this same implication
with extra literals. For a clause $A$ of $G$,
the exporter starts with the tautology $\neg G\lor A$. For the denial
it starts with $T\lor\neg r_1\lor\cdots\lor\neg r_k$, the clausal
form of $T\lor\neg T$. Carrying the extra literals through
resolution turns the empty clause into $\neg G\lor T$. This is the
first Boolean theorem, with the row atoms as parameters.

In that original implementation, the {nestedproofsource}`NestedProof emitter <src/smt/alethe_symmetry.cpp>`
owned row choices, ground spellings and the preceding universal statement
for one export. It read immutable term IDs after detection. Its branch
table mapped LRAT IDs to step names and two flags for the extra literals.
The {nestedproofsource}`driver <src/cli/checked_alethe.cpp>` supplies
the same external SAT callback used by arithmetic export. This is a
specialized reconstruction of the selected clauses. Ordinary DPLL(T)
search is unchanged. Writing the entire guard at each projection
could take cubic space. The current writer instead cites one local
assumption by label. The original tests counted SAT
invocations and tested corruptions against strict Carcara and
the {download}`v60 translator <../../contrib/patches/micromath/uf-typed-v60/README.md>`.

### Measuring the cost of guard projections

Write $G$ for the guard of a theorem and $C$ for a single conjunct.
A projection extracts $C$ from $G$. The original writer printed all
of $G$ each time it derived $\neg G\lor C$.
In the {download}`original 16-pair proof <../evidence/data/uf-nested-export-16.alethe.gz>`,
the 816 projections alone occupy 1,071,030 of the 2,168,527 bytes.

### Checking local assumptions

The {guardsource}`Boolean writer <src/smt/alethe_symmetry.cpp#L344>`
now opens a local scope inside **every** theorem binder. It assumes the
guard once. Like the {guardsource}`object writer <src/smt/alethe_symmetry.cpp#L758>`,
it can then cite that assumption by label. Here is the first projection
from the [two-pair example](../reference/certificate-production.md#two-independent-uf-pairs).

```text
(step s2 (cl (or primo!2x0 primo!2x1)) :rule and :premises (guard2) :args (0))
```

Index zero selects the first domain disjunction. While the assumption
is active, resolution can use this disjunction directly. In the first
theorem the writer follows the LRAT dependencies to obtain the goal $T$.
In each later theorem two applications of the preceding theorem yield $T$
by cases. In both situations `subproof` discharges the guard to give
$\neg G \lor T$. The enclosing binder can now close. Only the closed
theorem is needed for the next pair.

The {download}`v62 reader change <../../contrib/patches/micromath/uf-typed-v62/0037-Check-local-Boolean-guard-scopes.patch>`
records the opening row and the closing label in `replay`. It checks
the single assumption, each indexed projection, the discharge label and
the exact final unit. It hides the block's labels before reading another
premise. The reader supports one such inner scope at a time. At `bind`
it independently proves the Boolean implication as before. No guard
becomes an extra assertion in the kernel challenge.

The comparison used the same inputs with the original writer
(`410bf5f4`) and the scoped writer (`a0408bfc`). Carcara accepted both versions at every size. Each pair produced
byte-identical uM solutions with the {download}`v62 translator <../../contrib/patches/micromath/uf-typed-v62/README.md>`.
The columns count uncompressed bytes.

| Pairs | Original Alethe | Scoped Alethe | uM solution |
|---:|---:|---:|---:|
| 2 | 31,548 | 27,771 | 64,551 |
| 3 | 61,779 | 51,093 | 82,629 |
| 4 | 104,938 | 82,042 | 93,445 |
| 8 | 432,348 | 279,927 | 160,588 |
| 16 | 2,168,527 | 1,053,813 | 333,130 |

At 16 pairs all 17 theorems share their 48 projections locally. The
proof grew from 1,510 to 1,527 steps because each theorem gained one
discharge. Its text shrank by **51.4%**. Both proofs use 33 theorem
applications. Full guards still occur in theorem statements and at
scope boundaries.

The {download}`release and sanitizer records <../evidence/data/uf-guard-sharing-v62.json.gz>`
cover every supported size from 2 through 16 independent pairs. At each size, both
builds invoked CaDiCaL once per proof and produced identical proof
and solution hashes.
Primo also agreed with Z3 on 3,000 generated
inputs with two to five pairs. Both checkers accepted the 1,500 UNSAT
proofs. Primo published no proof for any of the 1,500 SAT controls.

The {download}`paired archive <../evidence/data/uf-guard-sharing-v62.tar.gz>`
contains the inputs, proofs, challenges, solutions, checksums, step counts
and one timing and memory sample per phase. Export includes Primo's
publication check. The separate Carcara measurement repeats verification.
Use the {download}`measurement script <../../scripts/qualification/uf_swap/measure_scopes.sh>`
with the [example environment](../reference/certificate-production.md#run-the-examples),
`AX` pointing to the equality axioms, `BASELINE` pointing to the previous
Primo binary and a fresh directory as its argument.

### Compatibility with earlier Boolean proofs

An intermediate version of the independent-pair exporter changed only
the first theorem. Every later
theorem and application stayed unchanged. The table compares these
intermediate proofs with the originals. Sizes are in uncompressed bytes.

| Pairs | Original | Scoped | Carcara | uM v61 |
|---|---:|---:|---|---|
| 2 | 31,548 | 29,878 | Both valid | Original proven. Translation stopped at byte 439 for the scoped proof. |
| 16 | 2,168,527 | 2,035,108 | Both valid | Original proven. Translation stopped at byte 3,228 for the scoped proof. |

The {download}`v61 Boolean reader <../../contrib/patches/micromath/uf-typed-v61/0036-Replay-scoped-typed-exchange-theorems-by-kernel-spec.patch>`
in `smt/prove-uf-lemmas.c` requires an anchor with
parameters and no enclosing scope. The new anchor opens a local proof
while the binder is active. Both attempts report `Boolean anchor` before
a kernel solution exists. The v62 reader replayed all four files and rejected
six malformed variants, including a reference to a closed guard. The
{download}`scope tests <../../scripts/qualification/uf_swap/check_scopes.sh>`
reproduce those checks.

To repeat the historical v61 failure, unpack the
{download}`two inputs and four proofs <../evidence/data/uf-boolean-scopes.tar.gz>`
in a fresh directory. In a SLURM job, set `UM` to the built
{ref}`v61 checkout <uf-object-replay>` and `CARCARA` to the checker executable.
Expect v61 to accept both original proofs and reject both scoped proofs.

```bash
set -eu
"$UM/build-axioms" --fragment equality eq.umd
for src in pairs sixteen; do
  "$UM/smt/build-typed-challenge" eq.umd "$src.smt2" "$src.umd" --typed-source
  if test "$src" = pairs; then alt=scoped; else alt=project; fi
  for proof in "$src" "$alt"; do
    "$CARCARA" check --strict-parsing "$proof.alethe" "$src.smt2"
    if "$UM/smt/translate-typed-uf" --bool-lemmas "$src.smt2" "$proof.alethe" \
        "$src.umd" "$proof.ump" 2>"$proof.log"; then
      test "$proof" = "$src"
      "$UM/check-solution" "$src.umd" "$proof.ump"
    else
      test "$proof" = "$alt"
      grep 'Boolean anchor' "$proof.log"
      test ! -e "$proof.ump"
    fi
  done
done
```

## Exchanging object constants in a conjunction

The third CLI construction must transport function applications as
well as Boolean clauses. For example, if a clause contains $f(a)$,
exchanging $a$ and $b$ changes that term to $f(b)$. The proof must
account for this change everywhere the clause is used.

Primo accepts a single conjunction with a leading binary `distinct`,
possibly under `let` bindings. It requires one interchangeable pair
and one exclusion. Here $\varphi$ is the conjunction, $P$ exchanges
the two values and $B$ excludes one of them at a fixed term.
The exporter derives the individual clauses from
the conjunction, proves a contradiction with the exclusion in force,
and abstracts the two object constants. The original and exchanged
applications remove the exclusion. A final application connects the
result to the input. The
[worked SMT-LIB example](../reference/certificate-symmetry.md#starting-with-an-smt-lib-problem)
traces these steps through SEQ032. Both SEQ032 and SEQ015 passed
Carcara and uM v64. On SEQ050 the writer could not justify a change
to the original conjunction and published no proof.

### Replaying the source conjunction

In SEQ032, the first conjunct contains the binary comparison
`(distinct c_0 c_1)`. The {projectedsource}`writer <src/smt/alethe_symmetry.cpp#L492>`
derives its equivalence to a negated equality before projecting the
conjuncts. The frontend owns the terms. Before the detector
allocates new terms, {projectedsource}`collect_restricted_uf <src/smt/alethe_symmetry.cpp#L384>` takes a copy of the child
IDs. The resulting `RestrictedUfProof` retains the root ID and the
clause order until the writer finishes.

The typed challenge already represents binary object `distinct` by
negated equality. The {download}`reader introduced in v63 <../../contrib/patches/micromath/uf-typed-v64/0038-Replay-projected-binary-distinct-and-binary-object-c.patch>` checks all four normalization steps
and verifies that the normalized formula denotes the same kernel term.
It retains the projections until the final application and bars their
use inside the binders. For `f1`, it proves equality of the argument
pairs before substituting into the function body. Longer transitivity
chains are checked one link at a time.

The same construction works with `SEQ015_size2.smt2`. Its first conflict
discharges 16 assumptions. That explains why v63, which stops at 14,
can replay SEQ032 but stops at `lemma.29.discharge` on SEQ015.
The {download}`v64 change <../../contrib/patches/micromath/uf-typed-v64/0039-Allow-the-sixteen-assumptions-of-the-SEQ015-object-c.patch>`
allows 16. Both versions limit local resolution to 16 atoms.

The release and sanitizer builds produced byte-identical proofs,
challenges and solutions. Each proof passed Carcara and the standalone kernel
against the original input. The
{download}`qualification script <../../scripts/qualification/uf_swap/check_projected.py>`
also checks seven damaged copies of each proof. The translator rejected
all of them. The [replay commands](../reference/certificate-symmetry.md#replaying-the-two-smt-lib-examples) reproduced the
{download}`archived SEQ032 proof, challenge and solution <../evidence/data/uf-projected-source.tar.gz>`.

| Input | Projections | Alethe bytes | Kernel solution bytes |
|---|---:|---:|---:|
| SEQ032 | 23 | 210,679 | 1,353,029 |
| SEQ015 | 27 | 334,517 | 2,169,138 |

Sharing avoids a second restricted search. Both files are still larger
than the ordinary Alethe proofs, which measured 90,251 and 180,764
bytes respectively in the {download}`initial comparison <../evidence/data/uf-crafted-small.csv>`.

## Experiments outside the command-line exporter

The following experiments isolate three questions. What does it cost
to copy lemmas? Can one proof be used with different arguments? How
does the certificate grow if the checker itself performs each exchange?
The examples use separate drivers or hand-written proofs.

### Reusing lemmas from one representative

Let $U$ be a nonempty set, $f:U\to U$ a function, and $x,v_0,v_1$
constants of sort $U$. We want to show that no interpretation satisfies

$$
\varphi = (x=v_0 \lor x=v_1)
    \land f(x)\ne f(v_0)
    \land f(x)\ne f(v_1).
$$

The first conjunct restricts $x$ to the two named values. The set $U$ may contain
other elements, and $v_0$ and $v_1$ may denote the same element.

**Restricted case.** Take $B=(x=v_0)$. By congruence, applying the same
function to equal arguments gives $f(x)=f(v_0)$. This contradicts the
second conjunct of $\varphi$. So far we have refuted $\varphi\land B$.

**Transfer to the other case.** Let $P$ exchange $v_0$ and $v_1$
while fixing $x$ and $f$. Applying it to the entire formula gives

$$
P[\varphi] = (x=v_1 \lor x=v_0)
    \land f(x)\ne f(v_1)
    \land f(x)\ne f(v_0).
$$

Reordering the disjuncts and the two disequalities gives
$P[\varphi]\Leftrightarrow\varphi$. The first conjunct gives
$\varphi\models B\lor P[B]$, since $P[B]=(x=v_1)$.
Thus a model of $\varphi$ with $x=v_1$ would, after exchanging the interpretations
of the two constants, be a model of $\varphi$ with $x=v_0$. The restricted case
rules this out. The first conjunct of $\varphi$ exhausts the possibilities,
so $\varphi$ is unsatisfiable.

The restricted argument used only $x=v_0$ and
$f(x)\ne f(v_0)$. Discharging these assumptions gives a clause $L_0$.
Exchanging the names throughout the derivation gives $L_1$.

$$
\begin{aligned}
L_0 &={} x\ne v_0 \lor f(x)=f(v_0),\\
L_1 &={} x\ne v_1 \lor f(x)=f(v_1).
\end{aligned}
$$

Each clause expresses congruence and holds in every interpretation.
Resolving $L_0$ against the second conjunct of $\varphi$ eliminates the
function equality and leaves $x\ne v_0$. Likewise $L_1$ and the third
conjunct give $x\ne v_1$. Resolving the first conjunct with these two
unit clauses gives the empty clause. This derivation lets a checker
verify each step directly, without trusting a claim of symmetry.

In the Alethe proof language, an **anchor** opens a local proof.
In `(anchor :step L)`, `L` names the step that closes it. Inside the
block for $L_0$, the proof assumes $x=v_0$ and $f(x)\ne f(v_0)$ and
derives a contradiction. The closing `subproof` step discharges the
assumptions. Its clause contains the negation of each assumption and
$\bot$. Resolution removes $\bot$ and simplifies the double negation
of $f(x)=f(v_0)$ to obtain $L_0$. The local assumptions are no longer
available outside the block.
The copy for $L_1$ has fresh step labels.

**Scope of the experiment.** For $n$ named values the function example
generalizes to

$$
\left(\bigvee_{i=0}^{n-1} x=v_i\right)
\land \bigwedge_{i=0}^{n-1} f(x)\ne f(v_i).
$$

The same proof uses $n$ copies of the congruence clause. Removing the
last disequality gives a satisfiable control. Interpret the $v_i$ as
distinct elements, set $x=v_{n-1}$ and take $f$ to be the identity.

A second family asks for $n+1$ pairwise distinct objects, each equal
to one of $v_0,\ldots,v_{n-1}$. This is impossible by the pigeonhole
principle. Removing the disequality between the first two objects
allows them to share a value, leaving one value for each remaining
object. Here the representative proof fixes the first object to $v_0$
and may supply several local lemmas.

For both families, Z3 checked that the original inputs were unsatisfiable
and the relaxed controls satisfiable. Primo generated the candidate
lemmas for the representative case. CaDiCaL completed a refutation of the Boolean
abstraction of the full input using the copied lemmas. Carcara checked
the Alethe proof against the original input and uM checked the certificate
against the corresponding typed challenge.

| Family | Values of $n$ | Checked refutations | Completed with last copy omitted | Proofs for satisfiable controls |
|---|---|---:|---:|---:|
| Function | 2, 3, 4, 6, 8 | 5 of 5 | 0 of 5 | 0 of 5 |
| Pigeonhole | 2, 3, 4, 5 | 4 of 4 | 0 of 4 | 0 of 4 |

Omitting a copy leaves the input unchanged. The failed completions
show that this procedure needed the missing lemmas on these instances.
They say nothing about the existence of other refutations. Copying
one derivation per choice can become expensive when choices accumulate.
For example, enumerating all orders of $n$ distinct objects gives $n!$
orders. We next examine how to share the derivation itself.

### One restricted proof for a transposition

Consider two equality atoms $p=(x=c)$ and $q=(y=c)$, where $x,y,c$
are constants of the same sort. Write

$$
\varphi=(p\lor q)\land(\neg p\land\neg q).
$$

The contradiction is immediate. This deliberately simple example lets
us isolate the contribution of a restriction to a proof. Choose the
restriction $B=(p\Rightarrow q)$. Let $P$ exchange $x$ and $y$. Then
$P[B]=(q\Rightarrow p)$. These restrictions **cover** all assignments,
meaning $B\lor P[B]$ is valid. Indeed, if $B$ fails, then $p$ is true
and $q$ is false, so $P[B]$ holds.

How can we tell whether the restricted proof actually uses $B$?
Replace the occurrence of $\neg p$ in $\varphi$ by an independent Boolean
variable $r$. The statement to prove becomes

$$
(p\Rightarrow q)\Rightarrow
\neg\bigl((p\lor q)\land(r\land\neg q)\bigr).
$$

**Proof.** Assume the antecedent and the conjunction under the negation.
Since $q$ is false, $p\lor q$ forces $p$. The antecedent now forces
$q$, a contradiction. This argument works for either value of $r$.
Without the antecedent, $p=r=\top$ and $q=\bot$ satisfy the conjunction.
Thus the restriction is essential to this more general statement.

The proof has three Boolean parameters. Two substitutions suffice.

| Arguments in order | Conclusion |
|---|---|
| $(p,q,\neg p)$ | $B\Rightarrow\neg \varphi$ |
| $(q,p,\neg q)$ | $P[B]\Rightarrow\neg P[\varphi]$ |

Here $P[\varphi]=(q\lor p)\land(\neg q\land\neg p)$. Commutativity
of disjunction and conjunction gives $P[\varphi]\Leftrightarrow\varphi$.
Both implications therefore have the same conclusion. Since $B\lor P[B]$,
we obtain $\neg \varphi$ by cases.

**What the checker shares.** The native uM experiment retains the proof
of the three-parameter statement as a `BooleanLemma`. In v58,
`boolean_lemma_apply` packs the arguments and calls
`proof_template_instantiate`. The two results remain available in the
surrounding scratch scope after the handle is released. The checker
uses congruence to combine the two commutativity equations. Its final
case split treats $\varphi,B,P[B]$ as atomic, so it must use coverage and
the two implications. Checked equations align the assertion wrappers
and a kernel substitution proves the original challenge. The exporter
selects dependencies of the last recorded fact as the certificate.

The ordinary run used 3,832 kernel operations to acquire the lemma and
25 and 27 to apply it. These counts exclude symmetry, coverage and final
assembly. The complete sliced certificate has 3,420 steps and 30,115 bytes.
Substitution traverses the statement and its arguments. The proof body
is shared. The experiment uses only the native Boolean prover. It does
not yet parameterize an arbitrary Alethe or LRAT refutation, permute
function declarations or certify Primo's production preprocessing.

### Sharing a Boolean lemma in Alethe

A smaller reusable statement suffices for the same input. For arbitrary
Booleans $u,v$, define

$$
L(u,v)=\bigl((u\lor v)\land(u\Rightarrow v)\bigr)\Rightarrow v.
$$

To prove it, split on $u$. If $u$ holds, the implication gives $v$.
Otherwise the disjunction gives $v$. This proves $\forall u,v.\,L(u,v)$
without any assumption about $x,y,c$. The quantifiers occur only in
the proof.

Assume $\varphi$. The instance $L(p,q)$ together with $p\lor q$ shows
that $B$ would force $q$, contradicting $\neg q$. Thus $\neg B$.
Using $q\lor p$ and $L(q,p)$ gives $\neg P[B]$ in the same way.
These two conclusions contradict coverage $B\lor P[B]$.

The {download}`44-line Alethe proof <../../scripts/qualification/uf_swap/swap.alethe>`
uses the names `p` and `q` for the local parameters $u$ and $v$.
The [Alethe specification](https://alethe-proofs.github.io/specification.pdf)
describes the relevant rules in entries 18, 21 and 81.

* Here the anchor `(anchor :step gen :args ((p Bool) (q Bool)))`
  introduces two local Boolean variables. Steps `s1` through `s11`
  prove $L(p,q)=\top$ without using an input assumption. The closing
  `bind` lifts this equality under universal quantification.
  `qnt_simplify` reduces the quantified constant on the right. Equality
  reasoning gives the unit theorem `lemma`.
* Steps `i0` and `i1` use `forall_inst` with the two equality atoms in
  opposite orders. Each instance still has a negated universal premise.
  Both resolve against `lemma`. Reconstructing the two orders of the
  source disjunction and projecting the negative literals yields the
  negations of both guards. Steps `ca`, `cb` and `end` use coverage.

Carcara 1.1.0 at `819f309` accepted the proof with strict parsing
and checked the elaborated proof. Swapping only the arguments of `i1`
failed at `forall_inst`. Removing a resolution premise failed at `s5`.

This construction establishes a reusable statement under fresh variables.
It gives no permission to rename a ground conclusion while retaining
assumptions about the old constants. Any dependency moved by the
permutation must be discharged, parameterized or independently justified.
The v58 native reader does not implement this quantified proof fragment.
The native and Alethe certificates were built independently.

The separate {download}`hand-written proof of the two-value exclusion <../../scripts/qualification/uf_swap/exclusion.alethe>`
uses the same quantified lemma as the Boolean example above. Independently,
`swap ex.umd ex.ump --exclusion` uses one retained uM lemma with two argument orders.
The closing Boolean proof treats the two implications as opaque atoms
and uses checked `eq_symmetry` and `eq_transitivity` instances. Both
fixtures share `instantiate_pair`. Its counters start after statement
construction. The older 3,832-operation measurement above included
two operations for constructing the statement.

### Replaying both Alethe examples in uM

The {download}`v59 translator <../../contrib/patches/micromath/uf-typed-v59/README.md>`
now takes the very same `swap.alethe` and `exclusion.alethe` files that
Carcara checks. The universal statement serves as a proof-local schema.
uM proves its Boolean body once without ground assumptions and applies
it in both argument orders. The two applications together cost 33 kernel
calls in each example. The counts below include the rest of the replay.

| Input proof | Schema preparation calls | Total kernel calls | Exported steps | Bytes |
|---|---:|---:|---:|---:|
| `swap.alethe` | 2,972 | 13,345 | 4,173 | 36,670 |
| `exclusion.alethe` | 2,892 | 16,480 | 6,064 | 53,300 |

The ordinary and sanitizer builds produced identical certificates. Both also checked a compound argument and a second
anchor, and rejected 18 negative controls including an escaping premise,
a changed challenge and an incorrect substitution. Those measurements used hand-written input proofs.

### Nested substitutions of object values

Return to the independent rows $D_i$ and the full formula $\varphi$ from
[the CLI construction](#independent-pairs-in-one-assertion). The
following native uM experiment swaps object constants directly.
It builds the restricted proof itself, so the measurements exclude
translation of a SAT trace. Let $B_i=\neg q_i$, $\varphi_0=\varphi$
and $\varphi_i=\varphi_{i-1}\land B_i$. Each step adds one more exclusion.

**Restricted branch.** In $\varphi_k$, each $\neg q_i$ and $p_i\lor q_i$
give $p_i$. The forward implication gives $r_i$. Conjoining these
conclusions contradicts the last conjunct of $\varphi$. This proves
$\neg \varphi_k$ without using any implication $q_i\Rightarrow r_i$.

**Induction step.** Given a proof of $\neg \varphi_i$, we derive
$\neg \varphi_{i-1}$. Let $P_i$ exchange $a_i$ and $b_i$. This interchanges $p_i$
and $q_i$, fixes $r_i$, and preserves $D_i$ by commutativity and
symmetry of equality. All other rows and the earlier restrictions
are unchanged. We therefore have two instances of one proof,

$$
\neg(\varphi_{i-1}\land\neg q_i)
\qquad\text{and}\qquad
\neg(\varphi_{i-1}\land\neg p_i).
$$

If $\varphi_{i-1}$ held, these instances would force both $q_i$ and $p_i$.
Then $a_i=t_i=b_i$, contrary to $a_i\ne b_i$. This proves
$\neg \varphi_{i-1}$. Repeating the step down to $i=1$ proves $\neg \varphi$.

For example, with two rows the first exchange removes $\neg q_2$
while preserving $\neg q_1$. The second exchange uses the resulting
proof of $\neg \varphi_1$ twice. Expanding both uses would give four copies
of the restricted branch. A certificate can instead refer twice to
the same derivation at each step.

The {download}`native experiment <../../scripts/qualification/uf_swap/nested.h>`
uses v59's existing `proof_template_instantiate`. The declarations of
each row are ordered $a_i,b_i,t_i,u_i$. All are object constants.
The kernel theorem has two arguments, $X$ and $Y$. The challenge
builder packs the object constants into $X$ as a balanced tree of
pairs. Each constant is selected by following a path to a leaf.
The substitution rebuilds $X$ with the leaves for $a_i$ and $b_i$
exchanged and leaves the second argument $Y$ unchanged. The original theorem handle supplies
the identity case. The substitution rule refers to that theorem and
specializes its statement without replaying the derivation. The fixture
checks the resulting theorem shape before using it. The scratch reset
retains the new refutation, while the proof recorder keeps dependencies
for the final slice.

The statement grows linearly with the number of groups. Repeated
traversal of conjunctions, transport of the guard and tuple substitutions
still cost work at each discharge. The measured step counts are consistent
with quadratic growth over these sizes. Expanding both uses as a tree
would produce $2^k$ leaves.

| Groups | Substitution calls to kernel | Exported steps | Certificate bytes |
|---:|---:|---:|---:|
| 1 | 53 | 5,702 | 50,264 |
| 2 | 191 | 6,592 | 59,597 |
| 3 | 409 | 7,692 | 71,123 |
| 4 | 700 | 8,926 | 82,751 |
| 8 | 2,650 | 15,602 | 146,522 |
| 16 | 10,262 | 36,522 | 348,191 |
| 32 | 40,302 | 107,706 | 1,040,106 |
| 64 | 159,582 | 365,594 | 3,582,176 |

The second column counts all kernel calls during swapped specialization
before slicing. At 64 groups the sliced proof retained 206,401 steps
from the original restricted branch, 97,364 from the 64 specializations,
60,075 from the remaining discharge work and 1,754 from setup and closure.

The experiment covered both ordinary and ASan/UBSan builds.
At each size the test checks the original
challenge, omits the final swap as a negative test and separately
checks rejection against a satisfiable input in which a second
$p_1\Rightarrow r_1$ replaces $q_1\Rightarrow r_1$.

Basic preprocessing in Primo reported one exclusion per group for
every multi-group input and zero for the single-group control.
The fixture chooses its own exclusions and constructs the restricted
refutation directly in uM. These measurements establish reuse for
independent pairs. They do not cover one domain with many values,
nested Alethe translation or extraction from the SAT proof.

### Several terms sharing one domain

With more values in one group, Primo's optional value-precedence mode can add guarded clauses.
An exchange used for a later guard may disturb an earlier exclusion.
For example, exchanging $v_0$ and $v_1$ turns $t_0\ne v_1$ into
$t_0\ne v_0$. The
[three-value proof](../reference/certificate-symmetry.md#why-the-order-matters-for-three-values)
explains how to order those exchanges.

For a shared three-value domain, follow the
{ref}`adjacent-exchange examples <uf-exchange-examples>`. They use a
separate test driver. The {ref}`v61 replay <uf-object-replay>` closes the
earlier v60 gap for these flat clausal proofs.


## Connections to certified SAT symmetry breaking

[Resolution with symmetry](https://ac.tuwien.ac.at/files/pub/Szeider07c.pdf)
distinguishes global invariance from invariance of the premises actually
used by a derivation. For the Boolean transposition, abstracting the small
propositional dependency is enough. For a general branch, preserving
explicit dependencies is the central obligation.

Two SAT approaches address adding constraints that can discard models.

* [Bogaerts et al.](https://jakobnordstrom.se/docs/publications/CertifiedDominanceSymmetryBreaking_JAIR.pdf)
  justify dominance breaking with a witness and an order. This is useful
  when several lexicographic constraints interact.
  [Anders et al.](https://doi.org/10.1609/AAAI.V40I17.38426) encode orders
  with auxiliary variables to avoid large integer coefficients.
* [Substitution redundancy](https://www.cs.cmu.edu/~mheule/publications/SRcheck.pdf)
  justifies adding a clause by mapping models of the current formula
  that falsify the clause to satisfying
  assignments for the strengthened formula. Anders, Codel and Heule
  apply it to [orbitopal fixing](https://arxiv.org/abs/2601.16855)
  and [stabilizer-based cuts](https://doi.org/10.4230/LIPIcs.SAT.2026.4).
  A SAT permutation alone leaves open whether the transformed assignment
  respects UF congruence. For Primo, an explicit source permutation and
  checked equality reasoning can establish the required transfer.

## Experimental materials

For current commands and a complete SMT-LIB example, see
[the symmetry chapter](../reference/certificate-symmetry.md#which-writer-should-i-run).
The {download}`experimental ledger <../run-log.json>` records the versions,
measurements and controls for each experiment.

| Experiment | Ledger entry |
|---|---|
| Function and pigeonhole families | `2026-12-22-uf-proof-sharing` (symmetry results) |
| Native transposition | `2026-12-23-uf-swap` |
| Alethe transposition | `2026-12-23-uf-swap-alethe` |
| Replay of both Boolean lemmas | `2026-12-23-uf-boolean-lemmas` |
| Independent pairs | `2026-12-23-uf-nested-substitutions` |
| Restricted SAT proof | `2026-12-23-uf-nested-export` |

The {download}`finite-domain driver <../../scripts/qualify_uf_orbit.py>`
generates the function and pigeonhole families, their representative
queries and the satisfiable controls. The
{download}`two-atom input <../../scripts/qualification/uf_swap/original.smt2>`
names the constant $c$ `one`. The
{download}`native proof generator <../../scripts/qualification/uf_swap/swap.c>`
implements the two substitutions and the final case split.

### Native and Alethe checks for one pair

To reproduce on a compute node, recover the
{download}`v58 queue <../../contrib/patches/micromath/uf-typed-v58/README.md>`
and build its typed UF tools. Copy `scripts/qualification/uf_swap/*`
from Primo into a fresh copy of that uM build. Set `Z3` to the absolute
path of the reference executable. In the copy run
`make -f Makefile -f swap.mk swap` with the same compiler and linker
settings, then `bash test.sh`. The
{download}`test <../../scripts/qualification/uf_swap/test.sh>` also
rejects a missing swap, a satisfiable challenge and replay of the valid
certificate against that different challenge.

For the independent Alethe check, run
{download}`check-alethe.sh <../../scripts/qualification/uf_swap/check-alethe.sh>`
with Bash from the fixture directory on SLURM with `CARCARA` set.

In the fresh build described above, after `bash test.sh`, run
{download}`exclusion.sh <../../scripts/qualification/uf_swap/exclusion.sh>`
with Bash and absolute paths in `Z3`, `CARCARA` and `PRIMO`. This test expects the domain, the pair of implications and the
disequality in that order. Missing the third stops the
generator at the count check. Separately, the standalone checker must
reject the original proof on the satisfiable challenge. The test also
checks the swapped arguments in both proof routes. This is a small
example of the coverage argument, without a general symmetry exporter.

### Native checks for independent pairs

In a SLURM compute job, use a private v59 build with the equality tools.
Copy the contents of
`scripts/qualification/uf_swap`, build `make -f Makefile -f swap.mk swap`
and run {download}`bash nested.sh <../../scripts/qualification/uf_swap/nested.sh>`
with absolute paths in `PRIMO` and `Z3`.
