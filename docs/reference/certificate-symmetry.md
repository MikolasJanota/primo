# Proving that symmetry breaking is safe

Suppose a constant $x$ can take either of two values $a$ and $b$. A solver
tries $a$ and finds a contradiction. What must the proof checker see
before it can rule out $b$ as well?

The answer depends on which premises survive the exchange of $a$ and
$b$. We start with the smallest example supported by Primo’s experimental
QF_UF exporter. We then extend the argument to 2–16 independent pairs
and to a restricted class of conjunctions containing function applications.

## One pair and three assertions

Let $a,b,x$ be constants of an uninterpreted sort $U$. The input is

$$
\begin{aligned}
\varphi ={}& (a=x\lor b=x) \\
           &{}\land ((a=x\Rightarrow b=x)\land(b=x\Rightarrow a=x)) \\
           &{}\land a\ne b.
\end{aligned}
$$

The first assertion requires at least one equality. The second makes
either equality imply the other. The last forbids both, since
$a=x$ and $b=x$ would give $a=b$. Thus $\varphi$ is unsatisfiable.

That direct proof takes only a few lines. We will obtain the same result
by restricting the search. The small example lets us see exactly which
steps justify the restriction and which steps the checker can reuse.

### Why the solver may restrict a choice

We follow Déharbe, Fontaine, Merz and Woltzenlogel Paleo,
*Exploiting Symmetry in SMT Problems* (CADE 2011, §3, Definitions 1–4
and Theorem 5) {cite:p}`deharbe2011symmetry`. A permutation $P$ renames
uninterpreted symbols while preserving their sorts. Write $P[\varphi]$
for the result of applying the renaming throughout $\varphi$.

Let $P$ exchange $a$ and $b$ and fix $x$. Abbreviate $a=x$ by $p$
and $b=x$ by $q$. We can now compare the assertions side by side.

| In $\varphi$ | In $P[\varphi]$ | Why they agree |
|---|---|---|
| $p\lor q$ | $q\lor p$ | Disjunction is commutative. |
| $(p\Rightarrow q)\land(q\Rightarrow p)$ | $(q\Rightarrow p)\land(p\Rightarrow q)$ | The two implications exchange places. |
| $a\ne b$ | $b\ne a$ | Equality is symmetric. |

The table establishes **semantic symmetry**,
$P[\varphi]\Leftrightarrow\varphi$. The paper gives a syntactic
criterion that a solver can test. Let $R$ normalize formulas by sorting
the operands of equality, conjunction and disjunction in a fixed order.
Here that puts each pair of entries in the table into exactly the same
form. In the paper's notation,

$$
R[P[\varphi]] = R[\varphi].
$$

The equality here means identical syntax. The identity permutation
satisfies it trivially. The identity and the exchange exhaust all
permutations of $a,b$, so $\varphi$ is **invariant** under permutations
of these constants in the sense of Definition 4. Theorem 5 allows
any term fixed by these permutations in the role of $x$. In our
example $x$ is a constant, and $P[x]=x$.

Choose the restriction $B=(x\ne b)$. Under the first and last assertions
this amounts to choosing $x=a$. Any model choosing $x=a$ already
satisfies $B$. In a model choosing $x=b$, exchanging the interpretations
of $a$ and $b$ preserves the input and makes $B$ true. Conversely, any
model of $\varphi\land B$ satisfies $\varphi$. We have proved the
two-value case of the paper's satisfiability argument,

$$
\varphi\text{ is satisfiable}
\quad\Longleftrightarrow\quad
\varphi\land B\text{ is satisfiable}.
$$

This argument preserves the existence of a model. It need not preserve
each individual model. In this example the input has no model at all,
but the restriction must also be safe on satisfiable inputs.

### A restriction that gives the wrong answer

Delete just the reverse implication $q\Rightarrow p$. The input becomes

$$
\varphi'=(p\lor q)\land(p\Rightarrow q)\land a\ne b.
$$

Under $B$, we still derive $p$ from the disjunction and then $q$ from
the implication, a contradiction. Yet $a=0$, $b=x=1$ over $U=\{0,1\}$
satisfies $\varphi'$. The middle row of the table now fails. The exchange
would require $q\Rightarrow p$, precisely the implication we deleted.

The restricted argument used exactly the same premises in both
problems. To certify the original three assertions we must explain
where the missing reverse implication enters the proof.

## From a restricted refutation to a proof of the input

Recall that $B$ is the restriction $x\ne b$. The brackets in $P[B]$
mean that we apply the exchange $P$ to the formula inside them.
Replacing $b$ by $a$ and leaving $x$ fixed gives

$$
P[B] = P[x\ne b] = (x\ne a).
$$

If both restrictions failed, we would have $a=x=b$. The last assertion therefore gives
**coverage**, $\varphi\models B\lor P[B]$. Here $\models$ means that
every model of the premises satisfies the conclusion.

Before exchanging the arguments of a proof, we must discharge its
local assumptions and quantify the symbols to be exchanged. Otherwise
the exchanged conclusion could still depend on the old assumptions.

We can isolate the need for coverage by removing $a\ne b$ instead
of deleting an implication. Both implications now survive the exchange.
The model $a=b=x$ satisfies the remaining assertions and falsifies
both restrictions. Even a correct proof of both restricted cases would
miss this model.

Invariance and coverage play different roles. Invariance lets us apply
the proof with the arguments exchanged. Coverage tells us that the two
applications exhaust the possibilities. Writing $\vdash\bot$ for a
derivation of contradiction, the complete argument is

$$
\begin{aligned}
\varphi\land B &\vdash \bot &&\text{restricted refutation},\\
P[\varphi]\land P[B] &\vdash \bot &&\text{exchange the parameters},\\
\varphi\land P[B] &\vdash \bot &&\text{use invariance},\\
\varphi &\vdash \bot &&\text{split by coverage}.
\end{aligned}
$$

### One proof for both cases

The key inference in the restricted proof was to derive $q$ from
$p\lor q$ and $p\Rightarrow q$. The certificate isolates this inference
as a **Boolean lemma**. For any propositions $u$ and $v$, the following
formula is valid.

$$
L(u,v)=\bigl((u\lor v)\land(u\Rightarrow v)\bigr)\Rightarrow v.
$$

**Proof.** Assume $u\lor v$ and $u\Rightarrow v$. If $u$ is true,
the implication gives $v$. If $u$ is false, the disjunction gives $v$.
This proves $\forall u,v.\,L(u,v)$ independently of the input.

Primo now substitutes the equalities $p=(a=x)$ and $q=(b=x)$ for
the Boolean parameters. The second application exchanges their order.
This is where the reverse implication $q\Rightarrow p$ enters the proof.

| Instance | Premises from the input | Result | Case ruled out |
|---|---|---|---|
| $L(p,q)$ | $p\lor q$, $p\Rightarrow q$ | $b=x$ | $B$ |
| $L(q,p)$ | $q\lor p$, $q\Rightarrow p$ | $a=x$ | $P[B]$ |

The checker reverses $b=x$ and combines it with $a=x$ by transitivity.
The resulting $a=b$ contradicts $a\ne b$. This last inference implements
coverage directly. There is no extra assumption for the symmetry breaker
and no need for a special symmetry rule.

The {download}`complete SMT-LIB input <../../scripts/qualification/uf_swap/exclusion.smt2>`
uses the name `t` for the constant $x$. The quantifiers occur only
in the proof. The input contains the three original assertions.

```lisp
(set-logic QF_UF)
(declare-sort U 0)
(declare-const a U)
(declare-const b U)
(declare-const t U)
(assert (or (= a t) (= b t)))
(assert (and (=> (= a t) (= b t)) (=> (= b t) (= a t))))
(assert (not (= a b)))
(check-sat)
```

To produce this proof from the repository root, use the experimental
exporter with Carcara on the executable search path.

```bash
primo --uf-symmetry-breaking --export-alethe exclusion.alethe scripts/qualification/uf_swap/exclusion.smt2
```

Primo emits two applications of the same theorem and checks the proof
with Carcara against the original file before publication. The
[proof construction](../evidence/alethe-symmetry.md#producing-a-two-value-exclusion-proof)
also explains how the exporter recognizes the assertions in different orders.

## What sharing has achieved

With one pair, the shared proof was a short implication. With several
pairs, Primo shares an entire propositional refutation. To see the
difference, consider two independent choices. For each $i=1,2$, take
four fresh constants and abbreviate

$$
p_i=(a_i=t_i),\qquad q_i=(b_i=t_i),\qquad r_i=(t_i=u_i).
$$

The two choices now lead to a common consequence $r_i$. Each row
requires

$$
D_i=(p_i\lor q_i)\land(p_i\Rightarrow r_i)
    \land(q_i\Rightarrow r_i)\land a_i\ne b_i.
$$

The input is $\varphi=D_1\land D_2\land\neg(r_1\land r_2)$.
Both rows force their consequences, so the input denies exactly what
the rows imply. A case tree could examine four combinations. Primo
asks CaDiCaL to refute just one.

### Removing several restrictions

Name the excluded choice $q_i$ in each row. Let $B_i=\neg q_i$ and
let $P_i$ exchange $a_i,b_i$. Each exchange fixes the other row.
Starting with $\varphi_0=\varphi$, put
$\varphi_i=\varphi_{i-1}\land B_i$. We number restrictions in row order. The proof removes them in
reverse order.

$$
\varphi_0
\quad\xleftarrow{\text{remove }B_1}\quad
\varphi_1
\quad\xleftarrow{\text{remove }B_2}\quad
\varphi_2.
$$

Here an arrow means that a refutation of the formula on its right
yields a refutation of the one on its left.

**The restricted branch.** Under $B_i$, the domain forces $p_i$, so
$p_i\Rightarrow r_i$ gives $r_i$. Write $T=r_1\land r_2$ and
distinguish the premises needed for each row before and after removing
its restriction,

$$
\begin{aligned}
G_i &= (p_i\lor q_i)\land(p_i\Rightarrow r_i)\land\neg q_i,\\
A_i &= (p_i\lor q_i)\land(p_i\Rightarrow r_i)\land(q_i\Rightarrow r_i).
\end{aligned}
$$

CaDiCaL refutes $G_1\land G_2\land\neg T$. Primo follows the resolution
steps recorded in the LRAT proof to derive $(G_1\land G_2)\Rightarrow T$.
The derivation uses only Boolean reasoning, so Primo can quantify all
six Boolean parameters. The disequalities helped identify interchangeable
values. The implication itself needs neither disequality.

**Removing the second restriction.** Assume $G_1\land A_2$. We want
to use the theorem just proved, but we no longer have $\neg q_2$.
Instead, apply it twice, keeping the first row unchanged.

| Case from $A_2$ | Arguments for the second row | Why the old row $G_2$ holds after substitution |
|---|---|---|
| $p_2$ | $(p_2,\bot,r_2)$ | $p_2\lor\bot$, $p_2\Rightarrow r_2$ and $\neg\bot$ all hold. |
| $q_2$ | $(q_2,\bot,r_2)$ | $q_2\lor\bot$, $q_2\Rightarrow r_2$ and $\neg\bot$ all hold. |

Both applications yield $T$ because neither changes $r_2$. The false
argument fills a parameter of the theorem. It says nothing about the
actual truth of $b_2=t_2$. This is how the Boolean construction can
use the exchanged implication without renaming objects in the input.

**Finishing the proof.** Apply the same reasoning to the first row.
The complete sequence for the
[two-pair example](certificate-production.md#two-independent-uf-pairs) is

| Theorem | How the checker obtains it |
|---|---|
| $(G_1\land G_2)\Rightarrow T$ | One restricted SAT refutation |
| $(G_1\land A_2)\Rightarrow T$ | Two applications of the first theorem |
| $(A_1\land A_2)\Rightarrow T$ | Two applications of the second theorem |

One final application substitutes the original equalities. The input
provides $A_1,A_2$ and $\neg T$, giving the contradiction. With $k$
pairs the construction uses $k+1$ theorems and $2k+1$ applications.
The proof refers to earlier theorems by name, so each body occurs once.

### Testing a smaller proof

Sharing the derivation still leaves repeated text. Each theorem has a
conjunction of premises called its *guard*. To use one conjunct,
the proof selects it by index. This operation is a *projection*.

At 16 pairs the proof has 17 theorems, each with 48 conjuncts.
The [first implementation](../evidence/alethe-symmetry.md#lifting-the-restricted-sat-refutation)
printed the whole guard at each of the $17\times48=816$ projections.
The current writer assumes the guard once inside each theorem and
refers to it by label. The assumption is discharged before the theorem
can be used elsewhere.

The 16-pair Alethe file shrank from 2,168,527 to 1,053,813 bytes
(**51.4%**). Both versions used one SAT refutation and 33 applications.
The independent checker produced byte-identical kernel solutions.
The [comparison across sizes](../evidence/alethe-symmetry.md#measuring-the-cost-of-guard-projections)
shows what changed in the proof text and how both versions were checked.

## Starting with an SMT-LIB problem

The Boolean construction relies on the two implications in each row.
What if the contradiction instead depends on a function taking equal
values on equal arguments? The third construction shares a theorem
about **objects**. Exchanging two parameters changes every occurrence
of those objects, including occurrences inside function applications.

### What changes when we exchange objects?

A small predicate example isolates the new step. Let $h$ be a predicate
on $U$ and consider

$$
\varphi(a,b)=(x=a\lor x=b)\land a\ne b
             \land h(a)\land h(b)\land\neg h(x).
$$

Take $B=(x\ne b)$ and let $P$ exchange $a,b$. Under $B$ the domain
forces $x=a$. Congruence transports $h(a)$ to $h(x)$, a contradiction.
This time the reusable statement contains the predicate itself,

$$
\forall u,v:U.\quad\neg\bigl(\varphi(u,v)\land x\ne v\bigr).
$$

The proof discharges the assumptions before quantifying $u,v$. The
interpretations of $x$ and $h$ stay fixed. Applying the theorem at
$(a,b)$ rules out $x\ne b$. Applying it at $(b,a)$ rules out $x\ne a$
because exchanging the two predicate facts and reordering the other
assertions gives $P[\varphi]\Leftrightarrow\varphi$. As before,
$a\ne b$ supplies coverage.

This {download}`predicate example <../../tests/fixtures/symmetry/predicate.smt2>`
uses separate assertions and runs in the test program. The command-line
exporter handles a particular source form in which all clauses are
inside one assertion. That difference adds a proof obligation.

### Recovering the clauses of SEQ032

Consider `SEQ/SEQ032_size2.smt2` from the SMT-LIB QF_UF collection.
Its 1,638 bytes contain a single assertion. Seven nested `let` expressions
name repeated applications of the binary function `f1` and the unary
function `f4`. The body is a conjunction of 23 formulas. The first
requires `c_0` and `c_1` to differ. The last two restrict `c3` and `c2`
to those values.

The proof can assume only the whole conjunction. To use the domain of
`c3`, for example, it must derive conjunct 21, counting from zero.
There is a further complication. The source writes `(distinct c_0 c_1)`,
while Primo represents this as a negated equality. The proof first
justifies that change.

```text
(step cmp (cl (= (distinct c_0 c_1) (not (= c_0 c_1)))) :rule distinct_elim)
```

Congruence lifts this equality to the conjunction. The rules `equiv1`
and `resolution` give the normalized conjunction. The `and` rule then
selects the clauses used in the restricted proof.

Here $P$ exchanges `c_0` and `c_1`. The restriction $B$ is `c3 ≠ c_1`,
and $P[B]$ is `c3 ≠ c_0`. Under $\neg B$, the first conjunct supplies
$P[B]$. The exchange reverses the disequality and reorders disjuncts
in the domain clauses. The proof checks those changes explicitly.

Primo collects equality conflicts during one restricted UF search.
CaDiCaL refutes the resulting clauses. The exporter turns the
refutation into a theorem with two object parameters, as in the
predicate example. Two applications remove the restriction inside a
second theorem. A third application substitutes the input constants
and connects the result to the recovered clauses.

Carcara and the independent uM kernel accepted proofs of both SEQ032
and SEQ015. The [measured Alethe files](../evidence/alethe-symmetry.md#replaying-the-source-conjunction)
were larger than the corresponding ordinary proofs. Reusing a search can save a second derivation while
adding steps to justify the exchange and recover the source.

SEQ050 shows a different limit. The frontend simplifies repeated
literals inside disjunctions. Reconstructing the assumption from those
simpler clauses changes the original conjunction. Carcara rejects the
assumption and Primo leaves the destination uncreated. Supporting this
case requires a derivation of the simplified clauses.

## Shared domains in the test program

The command-line exporter handles one exclusion in the preceding
construction. A separate test program explores what happens when
several terms share three values. This example explains why removing
restrictions in reverse order matters.

### Why the order matters for three values

In the {download}`three-value input <../../tests/fixtures/symmetry/shared.smt2>`,
$a,b,c$ are pairwise distinct and each of $x,y,z$ equals one of them.
A predicate holds on $a,b,c$ and fails on $z$. As in the predicate
example, every choice for $z$ leads to a contradiction by congruence.

The test program can require the values to appear in order. For
example, $z=c$ is allowed only if $b$ occurred earlier. The table lists
the restrictions in the order used to construct the proof.

| Term | Exclusions in both modes | Additional conditions with precedence |
|---|---|---|
| $x$ | $x\ne c$, then $x\ne b$ | None |
| $y$ | $y\ne c$ | $y=b \Rightarrow x=a$ |
| $z$ | None | $z=c \Rightarrow (x=b \lor y=b)$, then $z=b \Rightarrow (x=a \lor y=a)$ |

For independent pairs, each exchange left the other rows untouched.
Here a swap of $b,c$ can affect every row. Let $B_i$ be the restriction
we want to remove, $P_i$ the exchange, and $\varphi_{i-1}$ the input
together with all restrictions still to be removed. We already have a
refutation of $\varphi_i=\varphi_{i-1}\land B_i$.

If $B_i$ holds, that refutation applies directly. If it fails, the
exchanged refutation needs all its premises. It therefore suffices to
prove

$$
\varphi_{i-1}\land\neg B_i
\quad\models\quad P_i[\varphi_{i-1}]\land P_i[B_i].
$$

Consider $B_i=(z=c\Rightarrow(x=b\lor y=b))$. The condition for
$z=b$ has already been removed. Failure of $B_i$ means $z=c$ and
neither $x$ nor $y$ equals $b$. Earlier exclusions also forbid $c$ at
both positions. Thus exchanging $b,c$ preserves every remaining test
on $x,y$. The original assertions are invariant, and $P_i[B_i]$ holds
because its antecedent $z=b$ is false.

For a concrete failure of the opposite order, look just at the two
exclusions on $x$. Try removing $x\ne c$ while retaining $x\ne b$.
The case to cover has $x=c$. Exchanging $b,c$ makes $x\ne c$ true
but falsifies the retained $x\ne b$. Thus this exchange cannot recover
both exclusions from the domain and distinctness alone. Removing
$x\ne b$ first avoids the conflict.

The [composition argument](../leads/uf-symmetry-composition.md#one-discharge)
explains how the chosen order controls these obligations.

With three exclusions the proof uses seven applications. Adding the
three precedence conditions gives thirteen. Both totals follow the same
$2k+1$ count for $k$ restrictions. The {ref}`archived examples <uf-exchange-examples>`
and {ref}`v61 replay <uf-object-replay>` document the separate test driver.

## Which writer should I run?

For a QF_UF file with one final `check-sat`, the
{projectedsource}`experimental exporter <src/smt/alethe_symmetry.cpp#L858-L917>`
selects a construction from the shape of the assertions. The following
table summarizes the patterns and the uM versions used to check them.

| Input | Shared proof | Independent replay |
|---|---|---|
| [Three assertions over one pair](#one-pair-and-three-assertions) | A Boolean lemma, applied twice | v59 on `exclusion.smt2` |
| [One assertion over 2–16 independent pairs](#what-sharing-has-achieved) | One SAT refutation and $2k+1$ applications | v62 at every supported size |
| [One conjunction starting with binary `distinct`](#starting-with-an-smt-lib-problem) | One UF refutation and three applications | v64 on SEQ032 and SEQ015 |

The [exact input patterns](options.md#two-value-uf-proof) matter.
The first construction requires equalities written with the value
first and uses no external SAT solver. The second requires the specified nesting and four fresh
constants per row. The third requires one interchangeable pair, one
exclusion and clauses recoverable from the original conjunction.
The second and third constructions require external CaDiCaL.

Use `primo --uf-symmetry-breaking --export-alethe proof.alethe input.smt2`.
Primo publishes a proof only after Carcara accepts it against the
original input. An unsupported input, a satisfiable control or a failed
check produces an error without a new proof. This command has no SAT
reporting path. Translation to uM and kernel verification are separate.

For flat clauses over shared domains, `primo_alethe_lrat_tests --weak`
and `--exchange` write unchecked candidates. Their qualification scripts
invoke Carcara and the translator separately.

### Why the reader version matters

The independent-pair proof opens a local assumption inside a theorem
with parameters. The v61 Boolean reader rejected that nesting. The
[v62 reader](../evidence/alethe-symmetry.md#checking-local-assumptions)
checks that every use of the assumption stays within its scope.
For the SEQ examples, v63 handles the conversion of `distinct` but
allows at most 14 assumptions in a local discharge. SEQ015 needs 16,
which [v64 supports](../evidence/alethe-symmetry.md#replaying-the-source-conjunction).

### Replaying the two SMT-LIB examples

Use the {download}`v64 build instructions <../../contrib/patches/micromath/uf-typed-v64/README.md>`.
For SEQ015 replace `SEQ032` in the filename with `SEQ015`.
Set `CORPUS` to the QF_UF root and `PRIMO`, `CADICAL` and `CARCARA` to
absolute executable paths. Run on a SLURM compute node with the
equality axioms in `AX` and the recovered checkout in `UM`.

```bash
set -eu
src="$CORPUS/SEQ/SEQ032_size2.smt2"
out=$(mktemp -d)
"$PRIMO" --quiet --uf-symmetry-breaking --export-alethe "$out/p.alethe" "$src"
"$CARCARA" check --strict-parsing --expand-let-bindings --apply-function-defs "$out/p.alethe" "$src"
"$UM/smt/build-typed-challenge" "$AX" "$src" "$out/p.umd" --typed-source
"$UM/smt/translate-typed-uf" --bool-lemmas "$src" "$out/p.alethe" "$out/p.umd" "$out/p.ump"
"$UM/check-solution" "$out/p.umd" "$out/p.ump"
```

The final command checks the kernel solution against a challenge built
from the original file. The [results by logic](certificate-results.md)
put these two checked instances in the context of the wider corpus.
