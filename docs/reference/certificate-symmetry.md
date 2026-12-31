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
| [SEQ032](#starting-with-an-smt-lib-problem) | Same CLI with a single conjunction | An object theorem for two values and one exclusion |
| {ref}`Flat clauses with shared values <uf-exchange-examples>` | `primo_alethe_lrat_tests --weak` or `--exchange` | Object theorems specialized by adjacent exchanges |

The CLI checks the candidate before publication. The test writer prints
an unchecked candidate for UNSAT. Its qualification scripts call Carcara
and the v61 translator separately. Each successful kernel check concerns
the original challenge.

## Starting with an SMT-LIB problem

Open `SEQ/SEQ032_size2.smt2` in the SMT-LIB QF_UF collection.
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

Primo excludes `c3 = c_1`. If that equality holds, distinctness gives
`c3 ≠ c_0`, exactly the exclusion with the two values exchanged. The
exchange preserves the clauses up to reversing the disequality and
reordering disjuncts. For example, the domain clause for `c3` now lists
`c_1` first. The next theorem uses
the restricted refutation twice, once in the original order and once with the
values exchanged. One final application returns to the input constants.
That accounts for two schemas and three applications.

Use the {download}`v64 build instructions <../../contrib/patches/micromath/uf-typed-v64/README.md>`.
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

The typed challenge already represents binary object `distinct` by
negated equality. The {download}`reader introduced in v63 <../../contrib/patches/micromath/uf-typed-v64/0038-Replay-projected-binary-distinct-and-binary-object-c.patch>` checks all four normalization steps
and verifies that the normalized formula denotes the same kernel term.
It retains the projections until the final application and bars their
use inside the binders. For `f1`, it proves equality of the argument
pairs before substituting into the function body. Longer transitivity
chains are checked one link at a time.

The same command works with `SEQ015_size2.smt2`. Its first conflict
discharges 16 assumptions. That explains why v63, which stops at 14,
can replay SEQ032 but stops at `lemma.29.discharge` on SEQ015.
The {download}`v64 change <../../contrib/patches/micromath/uf-typed-v64/0039-Allow-the-sixteen-assumptions-of-the-SEQ015-object-c.patch>`
allows 16. Both versions limit local resolution to 16 atoms.

Jobs `684155` and `684157` produced the same bytes in release and
sanitizer builds. Each proof passed Carcara and the standalone kernel
against the original input. The
{download}`qualification script <../../scripts/qualification/uf_swap/check_projected.py>`
also checks seven damaged copies of each proof. The translator rejected
all of them. Job `684188` ran the commands above and reproduced the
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

## What sharing has achieved

The [independent-pair construction](../evidence/alethe-symmetry.md#lifting-the-restricted-sat-refutation)
uses one restricted SAT refutation. Sharing that refutation still leaves
a question about the text of the proof. How often must we write the
conditions under which it holds?

Call the conjunction of these conditions the *guard* $G$. Each pair
contributes three conjuncts. A *projection* obtains one conjunct.
The [original writer](../evidence/alethe-symmetry.md#lifting-the-restricted-sat-refutation)
printed all of $G$ each time it derived $\neg G \lor A_i$.
In the {download}`original 16-pair proof <../evidence/data/uf-nested-export-16.alethe.gz>`,
the 816 projections alone occupy 1,071,030 of the 2,168,527 bytes.

## Testing a smaller proof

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
theorem the writer follows the LRAT dependencies to obtain the goal $H$.
In each later theorem two applications of the preceding theorem yield $H$
by cases. In both situations `subproof` discharges the guard to give
$\neg G \lor H$. The enclosing binder can now close. Only the closed
theorem is needed for the next pair.

The {download}`v62 reader change <../../contrib/patches/micromath/uf-typed-v62/0037-Check-local-Boolean-guard-scopes.patch>`
records the opening row and the closing label in `replay`. It checks
the single assumption, each indexed projection, the discharge label and
the exact final unit. It hides the block's labels before reading another
premise. The reader supports one such inner scope at a time. At `bind`
it independently proves the Boolean implication as before. No guard
becomes an extra assertion in the kernel challenge.

SLURM job `679251` compared Primo `410bf5f4` and `a0408bfc` on the same
inputs. Carcara accepted both versions at every size. Each pair produced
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
cover every supported size from 2 through 16 independent pairs. Jobs
`679333` and `679334` counted one CaDiCaL invocation per proof. Both
builds produced identical proof and solution hashes at each size.
The generated controls in array `679245` also agreed with Z3 on 3,000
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

## Why the reader version matters

The first experiment changed only the first theorem. Every later
theorem and application stayed unchanged. SLURM job `678880` compared
these intermediate proofs with the originals.

| Pairs | Original | Scoped | Carcara | uM v61 |
|---|---:|---:|---|---|
| 2 | 31,548 | 29,878 | Both valid | Original proven. Translation stopped at byte 439 for the scoped proof. |
| 16 | 2,168,527 | 2,035,108 | Both valid | Original proven. Translation stopped at byte 3,228 for the scoped proof. |

The {download}`v61 Boolean reader <../../contrib/patches/micromath/uf-typed-v61/0036-Replay-scoped-typed-exchange-theorems-by-kernel-spec.patch>`
in `smt/prove-uf-lemmas.c` requires an anchor with
parameters and no enclosing scope. The new anchor opens a local proof
while the binder is active. Both attempts report `Boolean anchor` before
a kernel solution exists. Jobs `679226` and `679227` replayed all four files with v62 and rejected
six malformed variants, including a reference to a closed guard. The
{download}`scope tests <../../scripts/qualification/uf_swap/check_scopes.sh>`
reproduce those checks.

To repeat the historical v61 failure, unpack the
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
