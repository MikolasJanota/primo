# Proving that symmetry breaking is safe

Primo can produce a checked proof of unsatisfiability for **three forms
of QF_UF input** with symmetry breaking. All three use the same
experimental command.

```bash
primo --uf-symmetry-breaking --export-alethe proof.alethe input.smt2
```

Primo may exclude a choice during search. To publish a proof it must
account for that choice using only the original assertions. Each form
below does this by proving a statement once and applying it with two
different arguments.

## Which writer should I run?

The command selects a proof construction from the shape of the input.
Each file must declare QF_UF and contain one final `check-sat`.

| Input recognized by Primo | What Primo proves once | Examples checked independently in uM |
|---|---|---|
| [Three assertions over one pair](#one-pair-and-three-assertions) | A Boolean implication used in both directions | `exclusion.smt2` with v59 |
| [One assertion over 2–16 independent pairs](#what-sharing-has-achieved) | A restricted SAT refutation used to derive a sequence of Boolean theorems | Every size from 2 through 16 with v62 |
| [One conjunction beginning with binary `distinct`](#starting-with-an-smt-lib-problem) | A restricted UF refutation specialized by exchanging two object constants | SEQ032 and SEQ015 with v64 |

These are specific patterns. For example, a leading `distinct` alone
is insufficient. The third construction needs one pair of interchangeable
values, one exclusion and clauses that the proof can recover from the
original conjunction. Detecting a symmetry during ordinary solving
does not guarantee that Primo can export a proof.

The {projectedsource}`exporter <src/smt/alethe_symmetry.cpp#L858-L917>`
selects the construction. The first uses no external SAT solver. The
other two use CaDiCaL to produce a resolution proof. In all three cases
Primo runs Carcara against the original input before publishing the
Alethe file. An unsupported input, a satisfiable control or a failed
check produces an error without a new proof. This command has no SAT
reporting path. Translation to uM and verification by its kernel are
separate steps.

## Why the solver may restrict a choice

We follow Déharbe, Fontaine, Merz and Woltzenlogel Paleo,
*Exploiting Symmetry in SMT Problems* (CADE 2011, §3, Definitions 1–3)
{cite:p}`deharbe2011symmetry`. Write $\varphi$ for the original formula
and $P$ for a permutation of uninterpreted symbols that preserves their
sorts. In $P[\varphi]$ every occurrence of a symbol is replaced by its
image, including occurrences inside function arguments.

The paper tests symmetry by comparing $R[P[\varphi]]$ and $R[\varphi]$
for syntactic identity, where $R$ is a theory-preserving rewriting
operator. For example, $R$ can put disjuncts in a canonical order.
The property used in the argument is

$$
P[\varphi]\quad\Longleftrightarrow\quad\varphi.
$$

**Breaking the symmetry.** Suppose $\varphi$ entails $x=a\lor x=b$
and $P$ exchanges $a,b$ while fixing $x$. We can restrict the search
to $x=a$. A model choosing $a$ already satisfies this restriction.
In a model choosing $b$, exchange the interpretations of $a$ and $b$.
Invariance preserves $\varphi$, and $x$ now equals $a$. This is the
two-value case of Theorem 5. If $\varphi$ also entails $a\ne b$,
requiring $x=a$ amounts to excluding $x=b$.

Primo implements a subset of Algorithm 1 in §4. It looks for explicit
finite choices among distinct object constants and checks invariance
under a cycle and a swap, the generators used in Lemma 6. It checks
earlier restrictions when it processes another group. The
[implementation note](../leads/uf-symmetry-composition.md#paper-basis-and-implemented-subset)
explains the limits of this test.

## From a restricted refutation to a proof of the input

To describe Primo's certificate construction, we extend the paper's
notation with $B$ for the added restriction. We write $\models$ for
semantic entailment and $\vdash\bot$ for a derivation of contradiction.

First check **invariance** $P[\varphi]\Leftrightarrow\varphi$ and
**coverage** $\varphi\models B\lor P[B]$. For example, if $B=(x\ne b)$
and $P$ exchanges $a,b$, then $P[B]=(x\ne a)$. Both restrictions
cannot fail when $\varphi$ entails $a\ne b$.

Next refute the restricted problem. Discharge its assumptions and
abstract the symbols that will move. The resulting theorem can be
applied in either order. The derivation has the following form.

$$
\begin{aligned}
\varphi\land B &\vdash \bot,\\
P[\varphi]\land P[B] &\vdash \bot
    &&\text{by exchanging the parameters},\\
\varphi\land P[B] &\vdash \bot
    &&\text{by invariance},\\
\varphi &\vdash \bot
    &&\text{by coverage}.
\end{aligned}
$$

The two applications can share a smaller lemma if it suffices to
close both branches. The first CLI construction does exactly this.
Carcara checks the derivation against $\varphi$ alone.

### Removing several restrictions

For several restrictions define $\varphi_0=\varphi$ and
$\varphi_i=\varphi_{i-1}\land B_i$. Start with a refutation of
$\varphi_k$ and remove restrictions in reverse order. At each step
the exchange $P_i$ must supply the premises of the second application
whenever $B_i$ fails. It suffices to prove

$$
\varphi_{i-1}\land\neg B_i
\quad\models\quad
P_i[\varphi_{i-1}]\land P_i[B_i].
$$

Indeed, if $B_i$ holds, the original refutation applies directly.
If it fails, the implication supplies every premise of the exchanged
refutation. This form also handles guarded restrictions for which
earlier conditions are preserved only in the failing case.

### A restriction that gives the wrong answer

Let $P$ exchange $a,b$ and take $B=(x\ne b)$ as above.
Consider a domain assertion $x=a \lor x=b$ together with $a\ne b$ and
$x\ne a$. The choice $x=b$ satisfies all three assertions. Adding
$x\ne b$ makes the problem inconsistent. A perfect refutation of the
restricted problem would still leave the original problem satisfiable.

Swapping $a$ and $b$ reveals the error. The domain assertion survives
the swap up to reordering, and the disequality survives by symmetry.
The last assertion changes to $x\ne b$. Hence $P[\varphi]$ fails
in the displayed model of $\varphi$. The invariance step would be invalid.

## One pair and three assertions

The first construction shows how to verify the exchange directly.
Here is a complete {download}`example <../../scripts/qualification/uf_swap/exclusion.smt2>`
over three constants of a single uninterpreted sort.

```smtlib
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

Write $p=(a=t)$ and $q=(b=t)$. The first assertion requires at least
one of $p,q$. The second says each implies the other. The third rules
out both holding together, since $a=t$ and $b=t$ imply $a=b$.

Here $\varphi$ is the conjunction of the three assertions and $P$
exchanges $a,b$. It interchanges $p,q$ and the two implications.
The restriction $B=(t\ne b)$ is equivalent to $\neg q$, and
$P[B]$ to $\neg p$.

Suppose Primo excludes $t=b$. This leaves only $p$, which forces $q$
by the forward implication and contradicts the exclusion. To justify
the original problem, the proof must also cover the exchanged choice.
The exporter captures the argument in one lemma about arbitrary Booleans,

$$
L(u,v)=\bigl((u\lor v)\land(u\Rightarrow v)\bigr)\Rightarrow v.
$$

If $u$ is true, the implication gives $v$. If $u$ is false, the
disjunction gives $v$. The lemma therefore depends on no input assertion.

| Application | Premises obtained from the input | Conclusion |
|---|---|---|
| $L(p,q)$ | $p\lor q$ and $p\Rightarrow q$ | $b=t$ |
| $L(q,p)$ | $q\lor p$ and $q\Rightarrow p$ | $a=t$ |

Equality symmetry and transitivity now give $a=b$, contradicting
$a\ne b$. The certificate contains two applications of one theorem.
Neither exclusion appears among the original premises. Removing the
disequality leaves a model $a=b=t$, as the
[control experiment](../evidence/alethe-symmetry.md#checking-a-single-two-value-exclusion)
confirms.

The exporter accepts the three assertions in any order. Both choices
must be written with the value first, as in `(= a t)`. The detector must
find one two-value group, one fixed term and one exclusion. The
[command and checker invocation](options.md#two-value-uf-proof) use
the file printed above.

## What sharing has achieved

The second construction handles $k$ independent pairs, with
$2\le k\le16$. Each row uses four fresh object constants. Write
$p_i=(a_i=t_i)$, $q_i=(b_i=t_i)$ and $r_i=(t_i=u_i)$.
Now **both choices have a common consequence** $r_i$. The input is a
single assertion

$$
\varphi=\left(\bigwedge_{i=1}^k
  \bigl((p_i\lor q_i)\land(p_i\Rightarrow r_i)\land
  (q_i\Rightarrow r_i)\land a_i\ne b_i\bigr)\right)
  \land\neg\left(\bigwedge_{i=1}^k r_i\right).
$$

The display groups conjuncts by meaning. The exporter matches the
[exact nested syntax](options.md#two-value-uf-proof) and requires one
exclusion per row. Name the excluded choice $q_i$ in each row and
write $T=\bigwedge_i r_i$. For each row $B_i=\neg q_i$ and $P_i$
exchanges $a_i,b_i$. Thus $P_i[B_i]=\neg p_i$. The exchange fixes
every other row and every earlier exclusion. In this construction the
Boolean theorem below suffices to perform the case split.

1. **Solve one branch.** Under $\neg q_i$, the domain forces $p_i$,
   which implies $r_i$. CaDiCaL refutes these restricted clauses
   together with $\neg T$ once. Primo uses the recorded resolution
   steps to prove that the restricted premises imply $T$.
2. **Remove one exclusion at a time.** For row $i$, the preceding
   theorem needs a true first choice and a false second choice.
   If $p_i$ holds, apply it with $(p_i,\bot,r_i)$. If $q_i$ holds,
   use $(q_i,\bot,r_i)$ and the other implication. Only the Boolean
   parameters of the theorem change. Both applications give $T$,
   and $p_i\lor q_i$ covers the cases.
3. **Return to the input.** After all $k$ exclusions have been removed,
   substitute the actual equalities into the last theorem. Its conclusion
   contradicts the denial of $T$ in the original assertion.

The [two-pair example](certificate-production.md#two-independent-uf-pairs)
therefore uses five applications, two for each pair and one final
application. In general there are $k+1$ theorems and $2k+1$ applications.
Each subsequent theorem refers to its predecessor. The proof still spends space
repeating the premises of those theorems.

Call the conjunction of these premises the *guard* $G$. Each pair
contributes three conjuncts. A *projection* obtains one conjunct.
The [original writer](../evidence/alethe-symmetry.md#lifting-the-restricted-sat-refutation)
printed all of $G$ each time it derived $\neg G \lor A_i$.
In the {download}`original 16-pair proof <../evidence/data/uf-nested-export-16.alethe.gz>`,
the 816 projections alone occupy 1,071,030 of the 2,168,527 bytes.

### Testing a smaller proof

The {guardsource}`Boolean writer <src/smt/alethe_symmetry.cpp#L344>`
now opens a local scope inside **every** theorem binder. It assumes the
guard once. Like the {guardsource}`object writer <src/smt/alethe_symmetry.cpp#L758>`,
it can then cite that assumption by label. Here is the first projection
from the [two-pair example](certificate-production.md#two-independent-uf-pairs).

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
with the [example environment](certificate-production.md#run-the-examples),
`AX` pointing to the equality axioms, `BASELINE` pointing to the previous
Primo binary and a fresh directory as its argument.

## Starting with an SMT-LIB problem

The third construction handles a different source of complexity.
A single pair of values can occur throughout a formula containing
functions. Here Primo collects equality conflicts during restricted
UF solving and uses CaDiCaL to refute the resulting clauses. It then
exchanges the two object constants throughout the proof statement.
This requires accounting for every original clause affected by the swap.

Consider `SEQ/SEQ032_size2.smt2` from the SMT-LIB QF_UF collection.
Its 1,638 bytes contain a single assertion. Seven nested `let` expressions
name repeated applications of the binary function `f1` and the unary
function `f4`. The body is a conjunction of 23 formulas. The first
requires `c_0` and `c_1` to differ. The last two restrict `c3` and `c2`
to those values.

The first difficulty is deciding what the proof can assume. Only the
whole assertion is available. For instance, to use the domain of `c3`,
Primo has to prove the clause at position 21, counting from zero.
The frontend expands the bindings and represents binary `distinct` as
a negated equality. The {projectedsource}`writer <src/smt/alethe_symmetry.cpp#L492>` reconstructs the original comparison
for the assumption and proves the change explicitly.

```text
(step cmp (cl (= (distinct c_0 c_1) (not (= c_0 c_1)))) :rule distinct_elim)
```

Congruence lifts this equality to the conjunction. The rules `equiv1`
and `resolution` give the normalized conjunction. Now `and` can project
each of its clauses. The frontend owns the terms. Before the detector
allocates new terms, {projectedsource}`collect_restricted_uf <src/smt/alethe_symmetry.cpp#L384>` takes a copy of the child
IDs. The resulting `RestrictedUfProof` retains the root ID and the
clause order until the writer finishes.

Here $\varphi$ is the original conjunction. Let $P$ exchange `c_0`
and `c_1`. The restriction $B$ is `c3 ≠ c_1`, so $P[B]$ is `c3 ≠ c_0`.
If $B$ fails, distinctness gives $P[B]$. The
exchange preserves the clauses up to reversing the disequality and
reordering disjuncts. For example, the domain clause for `c3` now lists
`c_1` first. The next theorem uses
the restricted refutation twice, once in the original order and once with the
values exchanged. One final application returns to the input constants.
That accounts for two schemas and three applications.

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
all of them. The replay commands below reproduced the
{download}`archived SEQ032 proof, challenge and solution <../evidence/data/uf-projected-source.tar.gz>`.

| Input | Projections | Alethe bytes | Kernel solution bytes |
|---|---:|---:|---:|
| SEQ032 | 23 | 210,679 | 1,353,029 |
| SEQ015 | 27 | 334,517 | 2,169,138 |

Sharing avoids a second restricted search. Both files are still larger
than the ordinary Alethe proofs, which measured 90,251 and 180,764
bytes respectively in the {download}`initial comparison <../evidence/data/uf-crafted-small.csv>`.

SEQ050 shows a different limit. The frontend simplifies repeated
literals inside disjunctions. Reconstructing the assumption from those
simpler clauses changes the original conjunction. Carcara rejects the
assumption and Primo leaves the destination uncreated. Supporting this
case requires a derivation of the simplified clauses.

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

## Shared domains in the test program

The public command stops at one two-value exclusion for a projected
conjunction. A separate test program explores flat clauses, including
several terms that share three or more values. It uses the same idea
of exchanging object constants. The next two examples explain what the
test program has demonstrated.

`primo_alethe_lrat_tests --weak` and `--exchange` emit candidate proofs.
The qualification scripts run Carcara and the v61 translator separately.
These modes do not perform the CLI publication check.

### One proof for both cases

Now use the {download}`predicate example <../../tests/fixtures/symmetry/predicate.smt2>`.
As in the counterexample, assume $x=a\lor x=b$ and $a\ne b$.
Replace $x\ne a$ with
$p(a)$, $p(b)$ and $\neg p(x)$. Write $\varphi(a,b)$ for their conjunction
with the domain and distinctness assertions.

Let $P$ exchange $a,b$. With $B=(x\ne b)$ we have $P[B]=(x\ne a)$
and $P[\varphi(a,b)]=\varphi(b,a)$. Under $B$ the domain forces $x=a$. Congruence gives $p(x)$ from
$p(a)$, contradicting $\neg p(x)$. The writer discharges the assumptions
and abstracts the two object constants. In mathematical notation the
theorem has the form

$$
\forall u,v:U.\quad \neg(\varphi(u,v) \land x\ne v).
$$

The function interpreting $p$ and the value of $x$ stay fixed.
Here is how the checker can use the theorem under the original assertions.

| Application | What has to be shown | What follows |
|---|---|---|
| Original order | $\varphi(u,v)$ is the current assumption. | The case $x\ne v$ is impossible, so $x=v$. |
| Exchanged order | $\varphi(v,u)$ follows by reversing the disequality, reordering the domain and exchanging the two predicate facts. Also $x\ne u$ follows from $x=v$ and $u\ne v$. | The same theorem gives a contradiction. |

The writer can now close a theorem without the restriction. A final
application at $a,b$ connects it to the source assertions. This accounts
for the three `forall_inst` steps in the {ref}`archived proof <uf-exchange-examples>`.
The quantifiers occur in the proof. The input remains quantifier-free.

### Why the order matters for three values

In the {ref}`shared-domain example <uf-exchange-examples>`,
$x,y,z$ each range over $a,b,c$. The table lists the restrictions in proof
order within each row. An implication requires the preceding value to
have occurred earlier.

| Term | Exclusions in both modes | Additional conditions with precedence |
|---|---|---|
| $x$ | $x\ne c$, then $x\ne b$ | None |
| $y$ | $y\ne c$ | $y=b \Rightarrow x=a$ |
| $z$ | None | $z=c \Rightarrow (x=b \lor y=b)$, then $z=b \Rightarrow (x=a \lor y=a)$ |

Prove the contradiction with all selected restrictions in place, then
remove them in reverse order. Consider removing the condition for $z=c$.
Here $B_i$ is $z=c\Rightarrow(x=b\lor y=b)$ and $P_i$ exchanges
$b,c$. The condition for $z=b$ has already been discharged. If the condition for $z=c$
fails, then $z=c$ and neither earlier term equals $b$. The earlier
exclusions already rule out $c$ for both terms. Exchanging $b$ and $c$
therefore leaves those terms' tests unchanged and makes $z=c$ false.
Thus the earlier conditions in $P_i[\varphi_{i-1}]$ still hold and
the antecedent of $P_i[B_i]$ is false. The exchanged instance applies.

This example also explains why a later symmetry group must preserve the
earlier groups' restrictions. A swap that preserves only the source can
invalidate a premise still needed by the refutation. The
[composition argument](../leads/uf-symmetry-composition.md#one-discharge)
gives the general proof obligation and the limits of the implemented matcher.

With $r$ restrictions the writer uses $2r+1$ applications. Three exclusions
give seven applications. Adding the three precedence conditions gives
thirteen. The {ref}`v61 replay instructions <uf-object-replay>`
exercise both modes against one unchanged challenge.

## Why the reader version matters

The current independent-pair exporter uses a local assumption inside
each theorem. The following compatibility experiment explains why
replaying these proofs requires the scope support introduced in v62.

An intermediate version of the independent-pair exporter changed only
the first theorem. Every later
theorem and application stayed unchanged. The table compares these
intermediate proofs with the originals.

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

Continue to [the results by logic](certificate-results.md) for the
coverage of the two proof families and the broader corpus.
