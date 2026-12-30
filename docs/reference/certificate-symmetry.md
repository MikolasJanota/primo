# Proving that symmetry breaking is safe

Suppose a term $x$ must equal one of two distinct objects, $a$ or $b$.
A solver that treats the objects symmetrically can try just $x=a$.
If that case fails, what permits a checker to rule out $x=b$?

The answer depends on what else the input says about the objects. We will
first break the argument, then repair it and follow the repair into the proof.

## A restriction that gives the wrong answer

Consider a domain assertion $x=a \lor x=b$ together with $a\ne b$ and
$x\ne a$. The choice $x=b$ satisfies all three assertions. Adding
$x\ne b$ makes the problem inconsistent. A perfect refutation of the
restricted problem would still leave the original problem satisfiable.

Swapping $a$ and $b$ reveals the error. The domain assertion survives
the swap up to reordering, and the disequality survives by symmetry.
The last assertion changes to $x\ne b$. Nothing in the original input
justifies that change.

## One proof for both cases

Now use the {download}`predicate example <../../tests/fixtures/symmetry/predicate.smt2>`.
Keep the domain and distinctness assertions. Replace $x\ne a$ with
$p(a)$, $p(b)$ and $\neg p(x)$. Write $F(a,b)$ for their conjunction
with the domain and distinctness assertions.

Under $x\ne b$ the domain forces $x=a$. Congruence gives $p(x)$ from
$p(a)$, contradicting $\neg p(x)$. The writer discharges the assumptions
and abstracts the two object constants. In mathematical notation the
theorem has the form

$$
\forall u,v:U.\quad \neg(F(u,v) \land x\ne v).
$$

The function interpreting $p$ and the value of $x$ stay fixed.
Here is how the checker can use the theorem under the original assertions.

| Application | What has to be shown | What follows |
|---|---|---|
| Original order | $F(u,v)$ is the current assumption. | The case $x\ne v$ is impossible, so $x=v$. |
| Exchanged order | $F(v,u)$ follows by reversing the disequality, reordering the domain and exchanging the two predicate facts. Also $x\ne u$ follows from $x=v$ and $u\ne v$. | The same theorem gives a contradiction. |

The writer can now close a theorem without the restriction. A final
application at $a,b$ connects it to the source assertions. This accounts
for the three `forall_inst` steps in the {ref}`archived proof <uf-exchange-examples>`.
The quantifiers occur in the proof. The input remains quantifier-free.

## Why the order matters for three values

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
At this point the condition for $z=b$ is gone. If the condition for $z=c$
fails, then $z=c$ and neither earlier term equals $b$. The earlier
exclusions already rule out $c$ for both terms. Exchanging $b$ and $c$
therefore leaves those terms' tests unchanged and makes $z=c$ false.
The exchanged instance applies.

This example also explains why a later symmetry group must preserve the
earlier groups' restrictions. A swap that preserves only the source can
invalidate a premise still needed by the refutation. The
[composition argument](../leads/uf-symmetry-composition.md#one-discharge)
gives the general proof obligation and the limits of the implemented matcher.

With $r$ restrictions the writer uses $2r+1$ applications. Three exclusions
give seven applications. Adding the three precedence conditions gives
thirteen. The {ref}`v61 replay instructions <uf-object-replay>`
exercise both modes against one unchanged challenge.

## Which writer should I run?

| Input | Producer | What the proof reuses |
|---|---|---|
| [Two-value exclusion](options.md#two-value-uf-proof) | Experimental CLI with explicit symmetry breaking | A Boolean lemma for the two choices |
| [Two to sixteen independent pairs](certificate-production.md#two-independent-uf-pairs) | Same CLI, separate one-assertion pattern | One restricted SAT refutation and a chain of Boolean theorems |
| {ref}`Flat clauses with shared values <uf-exchange-examples>` | `primo_alethe_lrat_tests --weak` or `--exchange` | Object theorems specialized by adjacent exchanges |

The CLI checks the candidate before publication. The test writer prints
an unchecked candidate for UNSAT. Its qualification scripts call Carcara
and the v61 translator separately. Each successful kernel check concerns
the original challenge.

## What sharing has achieved

The [independent-pair construction](../evidence/alethe-symmetry.md#lifting-the-restricted-sat-refutation)
already avoids a separate SAT solve for each case. Its written proofs
still repeat a large conjunction called the *guard*. Each pair contributes
three conditions. A *projection* extracts one of these conjuncts.
The {certsource}`Boolean writer <src/smt/alethe_symmetry.cpp#L165>`
prints the entire guard in each clause that says the guard implies
one condition. In the
{download}`16-pair proof <../evidence/data/uf-nested-export-16.alethe.gz>`,
816 projection steps using `and_pos` occupy 1,071,030 of the 2,168,527
uncompressed bytes. Each of the 17 theorems has 48 such projections.

The {certsource}`object writer <src/smt/alethe_symmetry.cpp#L753>` assumes the guard in a local scope, projects
from the assumption by label and discharges it before generalizing.
What happens if we use that technique for the first Boolean theorem?

## Testing a smaller proof

In the first theorem, open a scope inside the Boolean parameter binder.
Assume the guard once. Project its conjuncts with `and`, resolve to the
goal and discharge the assumption with `subproof`. This recovers the
original clause $\neg G \lor H$ for guard $G$ and goal $H$. Every later
theorem and application stays unchanged.

SLURM job `678880` checked each pair of files against the same original
input. Sizes count uncompressed Alethe bytes.

| Pairs | Original | Scoped | Carcara | uM v61 |
|---|---:|---:|---|---|
| 2 | 31,548 | 29,878 | Both valid | Original proven. Translation stopped at byte 439 for the scoped proof. |
| 16 | 2,168,527 | 2,035,108 | Both valid | Original proven. Translation stopped at byte 3,228 for the scoped proof. |

The {download}`Boolean reader <../../contrib/patches/micromath/uf-typed-v61/0036-Replay-scoped-typed-exchange-theorems-by-kernel-spec.patch>`
in `smt/prove-uf-lemmas.c` requires an anchor with
parameters and no enclosing scope. The new anchor opens a local proof
while the binder is active. Both attempts report `Boolean anchor` before
a kernel solution exists. This explains why the public writer still emits
explicit projections. The reduction here covers only the first theorem.

To repeat the comparison, unpack the
{download}`two inputs and four proofs <../evidence/data/uf-boolean-scopes.tar.gz>`
in a fresh directory. In a SLURM job, set `UM` to the built
{ref}`v61 checkout <uf-object-replay>` and `CARCARA` to the checker executable.
Job `678945` ran this block successfully. The two expected rejections are part of the test.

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
