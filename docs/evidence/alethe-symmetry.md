# Discharging symmetry restrictions

A symmetry can reduce the search for a contradiction. If two cases
differ only by an exchange of names, a solver can explore just one of
them. A certificate must also explain why the case it explored suffices.
We examine two ways to do this. First we copy a short derivation and
check each copy. Then we prove a statement with parameters and reuse
its proof by substitution. The difference matters when several choices
interact.

(why-a-restricted-proof-needs-a-second-argument)=
## How one refutation can cover both choices

Let $U$ be a nonempty set, $f:U\to U$ a function, and $x,v_0,v_1$
constants of sort $U$. We want to show that no interpretation satisfies

$$
F = (x=v_0 \lor x=v_1)
    \land f(x)\ne f(v_0)
    \land f(x)\ne f(v_1).
$$

The first conjunct restricts $x$ to the two named values. The set $U$ may contain
other elements, and $v_0$ and $v_1$ may denote the same element.

**Restricted case.** Suppose $x=v_0$. By congruence, applying the same
function to equal arguments gives $f(x)=f(v_0)$. This contradicts the
second conjunct of $F$. So far we have refuted $F\land(x=v_0)$.

**Transfer to the other case.** Let $\sigma$ exchange $v_0$ and $v_1$
while fixing $x$ and $f$. Applying it to the entire formula gives

$$
\sigma(F) = (x=v_1 \lor x=v_0)
    \land f(x)\ne f(v_1)
    \land f(x)\ne f(v_0).
$$

This is $F$ with the disjuncts and the two disequalities reordered.
Thus a model of $F$ with $x=v_1$ would, after exchanging the interpretations
of the two constants, be a model of $F$ with $x=v_0$. The restricted case
rules this out. The first conjunct of $F$ exhausts the possibilities,
so $F$ is unsatisfiable.

**Why invariance matters.** Consider instead

$$
F'=(x=v_0\lor x=v_1)\land v_0\ne v_1\land x\ne v_0.
$$

Again $F'\land(x=v_0)$ is inconsistent. But assigning $v_0=0$ and
$x=v_1=1$ over $U=\{0,1\}$ satisfies $F'$. The exchange changes the
last conjunct to $x\ne v_1$. Transferring the restricted refutation
would now rule out a case of a different formula.

### Reusing lemmas from one representative

For the original $F$, the restricted argument used only $x=v_0$ and
$f(x)\ne f(v_0)$. Discharging these assumptions gives a clause $L_0$.
Exchanging the names throughout the derivation gives $L_1$.

$$
\begin{aligned}
L_0 &={} x\ne v_0 \lor f(x)=f(v_0),\\
L_1 &={} x\ne v_1 \lor f(x)=f(v_1).
\end{aligned}
$$

Each clause expresses congruence and holds in every interpretation.
Resolving $L_0$ against the second conjunct of $F$ eliminates the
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
S(p,q)=(p\lor q)\land(\neg p\land\neg q).
$$

The contradiction is immediate. This deliberately simple example lets
us isolate the contribution of a restriction to a proof. Choose the
restriction $B=(p\Rightarrow q)$. Exchanging $x$ and $y$ gives
$C=(q\Rightarrow p)$. These restrictions **cover** all assignments,
meaning $B\lor C$ is valid. Indeed, if $B$ fails, then $p$ is true
and $q$ is false, so $C$ holds.

How can we tell whether the restricted proof actually uses $B$?
Replace the occurrence of $\neg p$ in $S$ by an independent Boolean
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
| $(p,q,\neg p)$ | $B\Rightarrow\neg S(p,q)$ |
| $(q,p,\neg q)$ | $C\Rightarrow\neg S(q,p)$ |

Commutativity of disjunction and conjunction gives $S(q,p)=S(p,q)$.
Both implications therefore have the same conclusion. Since $B\lor C$,
we obtain $\neg S(p,q)$ by cases.

**What the checker shares.** The native uM experiment retains the proof
of the three-parameter statement as a `BooleanLemma`. In v58,
`boolean_lemma_apply` packs the arguments and calls
`proof_template_instantiate`. The two results remain available in the
surrounding scratch scope after the handle is released. The checker
uses congruence to combine the two commutativity equations. Its final
case split treats $S(p,q),B,C$ as atomic, so it must use coverage and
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
R(u,v)=\bigl((u\lor v)\land(u\Rightarrow v)\bigr)\Rightarrow v.
$$

To prove it, split on $u$. If $u$ holds, the implication gives $v$.
Otherwise the disjunction gives $v$. This proves $\forall u,v.\,R(u,v)$
without any assumption about $x,y,c$. The quantifiers occur only in
the proof.

Assume $S(p,q)$. The instance $R(p,q)$ together with $p\lor q$ shows
that $B$ would force $q$, contradicting $\neg q$. Thus $\neg B$.
Using $q\lor p$ and $R(q,p)$ gives $\neg C$ in the same way.
These two conclusions contradict coverage $B\lor C$.

The {download}`44-line Alethe proof <../../scripts/qualification/uf_swap/swap.alethe>`
uses the names `p` and `q` for the local parameters $u$ and $v$.
The [Alethe specification](https://alethe-proofs.github.io/specification.pdf)
describes the relevant rules in entries 18, 21 and 81.

* Here the anchor `(anchor :step gen :args ((p Bool) (q Bool)))`
  introduces two local Boolean variables. Steps `s1` through `s11`
  prove $R(p,q)=\top$ without using an input assumption. The closing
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

### Connections to certified SAT symmetry breaking

[Resolution with symmetry](https://ac.tuwien.ac.at/files/pub/Szeider07c.pdf)
distinguishes global invariance from invariance of the premises actually
used by a derivation. For the example above, abstracting the small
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

(cert-matching-primo-s-value-restrictions)=
### Matching Primo's value restrictions

For a Boolean transposition, coverage followed from a tautology.
For object values the proof may need a premise from the input. Suppose
the input asserts that $v_0,\ldots,v_{m-1}$ are pairwise distinct and
is invariant under their permutations. Let $t_0,t_1,\ldots$ be terms
fixed by those permutations. Primo can exclude $t_i=v_j$ for $j>i$,
processing the terms in order.

To see why, consider one such restriction $t_i\ne v_j$. Swapping
$v_i$ and $v_j$ turns it into $t_i\ne v_i$. The two restrictions cover
all models of the input because

$$
v_i\ne v_j \quad\Longrightarrow\quad
(t_i\ne v_j\lor t_i\ne v_i).
$$

If both disjuncts failed, transitivity would give $v_i=v_j$.
Every earlier row excluded both values, so the exchange permutes its
exclusions. Earlier exclusions for $t_i$ mention neither value.
Consequently we can remove restrictions in reverse order. At each
step the exchange preserves every restriction that remains.

The Boolean example $S(p,q)$ illustrated how to reuse a proof, but it
did not assert $x\ne y$ for the two constants being exchanged. Can we reuse
the same Boolean lemma when the restriction is an actual exclusion
of the form $t_i\ne v_j$? The smallest case has $i=0$ and $j=1$.

### Checking a single two-value exclusion

Write $a=v_0$, $b=v_1$ and $t=t_0$. Exchanging $a$ and $b$ leaves
$t$ fixed. The proposed exclusion $t\ne b$ becomes $t\ne a$ under
this exchange. We will show how one lemma refutes both cases.

Let $p$ abbreviate $a=t$ and $q$ abbreviate $b=t$. The
{download}`two-value input <../../scripts/qualification/uf_swap/exclusion.smt2>`
asserts

$$
p\lor q,\qquad(p\Rightarrow q)\land(q\Rightarrow p),\qquad a\ne b.
$$

The first assertion requires at least one choice. The second makes
each choice imply the other. The third prevents both from holding
at once. Exchanging $a$ and $b$ reverses the disjunction, interchanges
the implications and reverses the disequality. All three assertions
therefore retain their meaning.

**Refuting the exclusion.** Recall the Boolean lemma
$R(u,v)=((u\lor v)\land(u\Rightarrow v))\Rightarrow v$.
The first assertion and the forward implication give $q$ by $R(p,q)$.
Hence $b=t$, contradicting the proposed exclusion $t\ne b$.

**Refuting the exchanged exclusion.** Read the first assertion as
$q\lor p$ and use the reverse implication. The instance $R(q,p)$
now gives $p$, contradicting $t\ne a$.

**Closing the proof.** Both conclusions follow from the original
assertions alone. Combining $a=t$ with $t=b$ gives $a=b$, contradicting
the third assertion. This is exactly where the proof uses coverage.
The premise $a\ne b$ rules out simultaneous failure of the two
exclusions, or equivalently entails $\neg q\lor\neg p$.

The {download}`control <../../scripts/qualification/uf_swap/coincident.smt2>`
omits $a\ne b$. Both applications of $R$ still go through, but now
$a=b=t$ is a model. In this model both exclusions fail.

**What Primo detects.**
{symproofsource}`UfSymmetryBreaker::break_symmetries <src/smt/preprocessing.cpp#L5341-L5368>`
checks invariance of the input
and constraints from earlier groups. With Basic preprocessing and UF
symmetry breaking, Primo reported one constraint for the two-value
input with value precedence enabled or disabled, and none for the
control in the default precedence mode. The counter measures detection.
The two certificates below establish the contradiction independently
of the solver trace.

The {download}`Alethe proof <../../scripts/qualification/uf_swap/exclusion.alethe>`
uses the same quantified lemma as the Boolean example. Independently,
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

(producing-a-two-value-exclusion-proof)=
### Producing a two-value exclusion proof

The [opt-in exporter](../reference/options.md#two-value-uf-proof) takes the three original assertions in any order. Write
$P=(a=t)$ and $Q=(b=t)$. Require $P\lor Q$, the conjunction of the two
opposite implications, and $a\ne b$. Run {symproofsource}`UfSymmetryBreaker <src/smt/preprocessing.cpp#L5341-L5391>` on the
original typed roots. Accept exactly one group with two values, one
fixed term and one exclusion involving that term and one of the values.

For an exclusion of $b$, prove $Q$ first. This refutes the proposed
restriction. The same closed Boolean proof with exchanged parameters
proves $P$. Orient the two equality proofs to derive $a=b$ and resolve
against the input disequality. Neither the detector's invariance test nor
the exclusion is a proof premise. The exporter uses a fixed number of
steps after detection, with output size linear in the printed names.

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
disequality in either order. The Boolean example $S(p,q)$ does not assert
$x\ne y$, so it does not trigger this exporter. The separate
{ref}`multi-group exporter <lifting-restricted-sat>` handles a different row shape.

There are two ways to extend this example. With more values in one
group, Primo's optional value-precedence mode can add guarded clauses.
An exchange used for a later guard may disturb an earlier exclusion.
For example, exchanging $v_0$ and $v_1$ turns $t_0\ne v_1$ into
$t_0\ne v_0$. The
[three-value proof](../reference/certificate-symmetry.md#why-the-order-matters-for-three-values)
explains how to order those exchanges. Here we instead keep two values
per group and ask how much proof we can share across independent groups.

### Nested substitutions of object values

What happens to the size of the proof when there are $k$ independent
pairs of values? For each $i=1,\ldots,k$, take four fresh constants
$a_i,b_i,t_i,u_i$ of one sort. Abbreviate the equalities $a_i=t_i$,
$b_i=t_i$ and $t_i=u_i$ by $p_i,q_i,r_i$, respectively. The input
consists of $k$ rows and a denial of their joint consequence.

$$
\begin{aligned}
D_i &= (p_i\lor q_i)\land(p_i\Rightarrow r_i)
       \land(q_i\Rightarrow r_i)\land a_i\ne b_i,\\
H &= \left(\bigwedge_{i=1}^k D_i\right)
      \land \neg\left(\bigwedge_{i=1}^k r_i\right).
\end{aligned}
$$

Either choice in row $i$ forces $r_i$, so $H$ is inconsistent. Our
question is how to certify this using a single proof of the branch
that always takes the first choice. Define $G_0=H$ and
$G_i=G_{i-1}\land\neg q_i$.

**Restricted branch.** In $G_k$, each $\neg q_i$ and $p_i\lor q_i$
give $p_i$. The forward implication gives $r_i$. Conjoining these
conclusions contradicts the last conjunct of $H$. This proves
$\neg G_k$ without using any implication $q_i\Rightarrow r_i$.

**Induction step.** Given a proof of $\neg G_i$, we derive
$\neg G_{i-1}$. Exchange $a_i$ and $b_i$. This interchanges $p_i$
and $q_i$, fixes $r_i$, and preserves $D_i$ by commutativity and
symmetry of equality. All other rows and the earlier restrictions
are unchanged. We therefore have two instances of one proof,

$$
\neg(G_{i-1}\land\neg q_i)
\qquad\text{and}\qquad
\neg(G_{i-1}\land\neg p_i).
$$

If $G_{i-1}$ held, these instances would force both $q_i$ and $p_i$.
Then $a_i=t_i=b_i$, contrary to $a_i\ne b_i$. This proves
$\neg G_{i-1}$. Repeating the step down to $i=1$ proves $\neg H$.

For example, with two rows the first exchange removes $\neg q_2$
while preserving $\neg q_1$. The second exchange uses the resulting
proof of $\neg G_1$ twice. Expanding both uses would give four copies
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

(lifting-restricted-sat)=
### Lifting the restricted SAT refutation

This section describes the original explicit clauses at `d21871bd`.
The [current writer](../reference/certificate-symmetry.md#testing-a-smaller-proof)
now projects each conjunct from one local assumption.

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

Compared with $G_k$, the premise $G$ omits the denial of $T$,
the implications $q_i\Rightarrow r_i$ and the disequalities $a_i\ne b_i$.

CaDiCaL refutes the clauses of $G\land\neg T$ once. Its LRAT proof
records which clauses justify each inference. For a clause $A$ of $G$,
the exporter starts with the tautology $\neg G\lor A$. For the denial
it starts with $T\lor\neg r_1\lor\cdots\lor\neg r_k$, the clausal
form of $T\lor\neg T$. Carrying the extra literals through
resolution turns the empty clause into $\neg G\lor T$. This is the
first Boolean theorem, with the row atoms as parameters.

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

The {nestedproofsource}`NestedProof emitter <src/smt/alethe_symmetry.cpp>`
owns row choices, ground spellings and the preceding universal statement
for one export. It reads immutable term IDs after detection. Its branch
table maps LRAT IDs to step names and two flags for the extra literals.
The {nestedproofsource}`driver <src/cli/checked_alethe.cpp>` supplies
the same external SAT callback used by arithmetic export. This is a
specialized reconstruction of the selected clauses. Ordinary DPLL(T)
search is unchanged. The {ref}`command <two-value-uf-proof>` requires
2 to 16 independent pairs for this form.

With $k$ rows there are $k+1$ schemas, $2k$ local applications and
one ground application. The projection steps grow quadratically.
Repeating the guards in full can cost cubic text space. There is no
support here for a single domain with more than two values or arbitrary
guarded symmetry constraints. The original tests counted SAT
invocations and tested corruptions against strict Carcara and
the {download}`v60 translator <../../contrib/patches/micromath/uf-typed-v60/README.md>`.

For a shared three-value domain, follow the
{ref}`adjacent-exchange examples <uf-exchange-examples>`. They use a
separate test driver. The {ref}`v61 replay <uf-object-replay>` closes the
earlier v60 gap for these flat clausal proofs.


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
