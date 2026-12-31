# Discharging symmetry restrictions

The {download}`finite-domain experiment <../../scripts/qualify_uf_orbit.py>`
starts with a function $f:U\to U$ and three constants $x,v_0,v_1$ of
sort $U$. In its smallest function example, `source(2, False)` generates
three assertions. We want to prove that their conjunction $F$ is unsatisfiable.

$$
F = (x=v_0 \lor x=v_1)
    \land f(x)\ne f(v_0)
    \land f(x)\ne f(v_1).
$$

The first assertion limits the choices for $x$. The other two exclude
both corresponding values for $f(x)$. The constants $v_0$ and $v_1$
may denote the same object.

Suppose we first try $x=v_0$. Equal arguments must have equal function
values, so $f(x)=f(v_0)$ contradicts the second assertion. Can we reuse
that argument to rule out $x=v_1$?

(why-a-restricted-proof-needs-a-second-argument)=
## How one refutation can cover both choices

Exchanging $v_0$ and $v_1$ preserves $F$. It reverses the order of
the two choices and exchanges the two disequalities.
Any model with $x=v_1$ would give us a model with $x=v_0$ simply
by exchanging the interpretations of the two constants. The contradiction above
rules out such a model. Both choices are now impossible.

The crucial step is checking that the exchange preserves the input.
Consider the three assertions $x=v_0\lor x=v_1$, $v_0\ne v_1$ and
$x\ne v_0$. The exchange changes the last assertion to $x\ne v_1$.
Here $x=v_1$ satisfies the original input even though adding $x=v_0$
makes it inconsistent.

The first experiment below copies individual lemmas for each possible
value of $x$. The next one shows how to use a single theorem twice.
The {ref}`worked exchange examples <uf-exchange-examples>` extend this
idea to object values. For the current CLI and a checked SMT-LIB example,
see [the symmetry chapter](../reference/certificate-symmetry.md#which-writer-should-i-run).

### Reusing lemmas from one representative

Returning to the function example $F$, Primo solves a separate
query. It combines the first choice for $x$ with the second assertion of $F$.

$$
x=v_0 \quad\land\quad f(x)\ne f(v_0).
$$

Here is how to read the resulting Alethe proof. An **anchor** opens a
local proof. In `(anchor :step L)`, `L` names the step that will close
it. Inside the block, Primo assumes the two formulas and derives the
contradiction. The closing `subproof` step discharges those assumptions.
Outside the block the checker can use the resulting lemma, which says
$x=v_0\Rightarrow f(x)=f(v_0)$. It cannot cite the local assumptions.

The script keeps this lemma and copies its proof with $v_0$ renamed
to $v_1$ and fresh labels for the proof steps. The copy proves
$x=v_1\Rightarrow f(x)=f(v_1)$. Together with the two disequalities
in $F$, the lemmas rule out both alternatives in the first assertion.
For larger examples the script makes one instance per choice.
The restriction $x=v_0$ never becomes a premise of the original query.

CaDiCaL must refute the full abstraction of the original assertions with
these lemmas. Carcara checks against the original bytes and uM checks the
original typed challenge. A mistaken permutation cannot waive either check.

The two checkers verified five function examples (2, 3, 4, 6 and 8 values)
and four pigeonhole examples (2 through 5 values). Leaving out the last
copy prevented completion in all nine. All nine satisfiable controls also
produced no proof. The experiment enumerates one orbit explicitly. Multiple
successive choices could require factorially many copies. It supplies
neither a general coverage proof nor a production symmetry rule.

### One restricted proof for a transposition

Instead of copying the proof for each choice, we can prove a conditional
statement once and apply it twice. The second application exchanges two
variables.
Let $p$ mean $x=\mathit{one}$ and $q$ mean $y=\mathit{one}$. The constant
`one` is an arbitrary object. The
{download}`original QF_UF input <../../scripts/qualification/uf_swap/original.smt2>`
has two assertions whose conjunction is

$$
F=(p\lor q)\land(\neg p\land\neg q).
$$

The breaker $B=p\Rightarrow q$ occurs only inside the proof. Under the
transposition $x\leftrightarrow y$ it becomes $C=q\Rightarrow p$.

1. The {download}`C experiment <../../scripts/qualification/uf_swap/swap.c>`
   acquires one uM `BooleanLemma` proving $B\Rightarrow\neg F$.
   It treats the occurrence of $\neg p$ as an independent atom $r$.
   The branch therefore has to work even with $r$ true. Without $B$,
   $p=r=\top$, $q=\bot$ satisfies the abstract conjunction. The experiment
   checks that removing the guard defeats the abstract proof.
2. Apply the same retained theorem to $(p,q,\neg p)$ and $(q,p,\neg q)$.
   The second instance proves $C\Rightarrow\neg\sigma(F)$. The v58
   `boolean_lemma_apply` packs arguments and calls
   `proof_template_instantiate`. Release the handle after both applications.
   Their results remain valid in the surrounding scratch scope.
3. Commute the disjunction and the conjunction of negative literals.
   Congruence proves $\sigma(F)=F$ and rewrites the second instance.
   Prove $B\lor C$ propositionally. The final case split treats $F,B,C$
   as opaque and consumes coverage and both implications.
4. Align the original assertion wrappers by checked equations and finish
   with an explicit kernel substitution proving the original challenge.
   The sliced exporter follows the last recorded fact. A proof handle
   alone does not select the export root.

The ordinary run used 3,832 kernel operations to acquire the lemma and
25 and 27 to apply it. These counts exclude symmetry, coverage and final
assembly. The complete sliced certificate has 3,420 steps and 30,115 bytes.
Substitution traverses the statement and its arguments. The proof body
is shared. The experiment uses only the native Boolean prover. It does
not yet parameterize an arbitrary Alethe or LRAT refutation, permute
function declarations or certify Primo's production preprocessing.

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

### Sharing a Boolean lemma in Alethe

The {download}`44-line Alethe proof <../../scripts/qualification/uf_swap/swap.alethe>`
uses the same two QF_UF assertions. It shares a smaller fact than the
native experiment. Write $R(p,q)=((p\lor q)\land(p\Rightarrow q))\Rightarrow q$.
The quantifiers occur only in the proof. The
[Alethe specification](https://alethe-proofs.github.io/specification.pdf)
gives the relevant rules in entries 18, 21 and 81.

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
* Run {download}`check-alethe.sh <../../scripts/qualification/uf_swap/check-alethe.sh>`
  with Bash from the fixture directory on SLURM with `CARCARA` set.
  Carcara 1.1.0 at `819f309` accepted the proof with strict parsing
  and checked the elaborated proof. Swapping only the arguments of `i1`
  failed at `forall_inst`. Removing a resolution premise failed at `s5`.

This construction establishes a reusable statement under fresh variables.
It gives no permission to rename a ground conclusion while retaining
assumptions about the old constants. Any dependency moved by the
permutation must be discharged, parameterized or independently justified.
The v58 native reader does not implement this quantified proof fragment.
The native and Alethe certificates were built independently.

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
a changed challenge and an incorrect substitution. See run-log entry
`2026-12-23-uf-boolean-lemmas`. Those measurements used hand-written input proofs.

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

In {download}`preprocessing.cpp <../../src/smt/preprocessing.cpp>`,
`UfSymmetryBreaker::break_symmetries` checks invariance for the input
and for constraints from earlier groups. This check guides the solver.
A proof still needs to establish each required equality. The swap fixture
(`uf_swap/original.smt2`) lacks explicit pairwise disequalities and does not trigger this pass.

For a group of distinct values, consider the ordinary restrictions
$t_i\ne v_j$ with $j>i$ in emission order, starting at zero. Exchange
$v_i$ and $v_j$. The fixed term $t_i$ stays fixed. Earlier rows exclude
both values and the earlier exclusions in this row mention neither.
Coverage now needs the premise $v_i\ne v_j$ from the input, since
$t_i\ne v_i\lor t_i\ne v_j$ is not a propositional tautology.
A certificate could discharge the exclusions in reverse order using
this premise and proved invariance at each step.

The optional value-precedence mode also emits guarded clauses. The same
argument does not apply directly. For example, after $t_0\ne v_1$,
exchanging $v_0,v_1$ to handle a later guard need not preserve that
earlier restriction. The first experiment left this case open. The later
[three-value proof](../reference/certificate-symmetry.md#why-the-order-matters-for-three-values)
shows how adjacent exchanges and the order of discharge handle guarded precedence.

### Checking a single two-value exclusion

The {download}`two-value input <../../scripts/qualification/uf_swap/exclusion.smt2>`
has $p=(a=t)$, $q=(b=t)$ and three assertions

$$
p\lor q,\qquad(p\Rightarrow q)\land(q\Rightarrow p),\qquad a\ne b.
$$

Primo with Basic preprocessing and UF symmetry breaking reports one
constraint both with and without value precedence. The
{download}`control <../../scripts/qualification/uf_swap/coincident.smt2>`
omits the disequality. It has the model $a=b=t$ and gets no breaker.
The counter checks how many constraints Primo generated. The certificates
below are independent of the solver trace.

Choosing $t\ne b$ leaves a branch refuted by the domain and the forward
implication alone. The shared theorem $R(p,q)$ above states exactly
that these premises force $q$. Swapping the arguments gives $p$ using
the reverse implication. Both instances are needed. Equality symmetry
turns $b=t$ into $t=b$, and transitivity gives $a=b$. This contradicts
the last original assertion. Equivalently, that assertion supplies
coverage $\neg p\lor\neg q$. No breaker is assumed in the challenge.

The {download}`Alethe proof <../../scripts/qualification/uf_swap/exclusion.alethe>`
uses the same quantified lemma as the Boolean example. Independently,
`swap ex.umd ex.ump --exclusion` uses one retained uM lemma with two argument orders.
The closing Boolean proof treats the two implications as opaque atoms
and uses checked `eq_symmetry` and `eq_transitivity` instances. Both
fixtures share `instantiate_pair`. Its counters start after statement
construction. The older 3,832-operation measurement above included
two operations for constructing the statement.

In the fresh build described above, after `bash test.sh`, run
{download}`exclusion.sh <../../scripts/qualification/uf_swap/exclusion.sh>`
with Bash and absolute paths in `Z3`, `CARCARA` and `PRIMO`. The fixture
requires three assertions in this order. Missing the third stops the
generator at the count check. Separately, the standalone checker must
reject the original proof on the satisfiable challenge. The test also
checks the swapped arguments in both proof routes. This is a small
example of the coverage argument, without a general symmetry exporter.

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
disequality in either order. The earlier Boolean swap fixture lacks
an explicit disequality, so it does not trigger this exporter. The separate
{ref}`multi-group exporter <lifting-restricted-sat>` handles a different row shape.

### Nested substitutions of object values

With several independent pairs, each pair contributes a restriction.
The proof removes them one at a time, starting with the last. At each
step the exchange must preserve every restriction still in force.
For each group write $p_i=(a_i=t_i)$, $q_i=(b_i=t_i)$ and $r_i=(t_i=u_i)$.
A row asserts the domain $p_i\lor q_i$, both implications to $r_i$
and $a_i\ne b_i$. Let $H$ assert all rows and deny the conjunction of
the $r_i$. Let $G_0=H$ and $G_i=G_{i-1}\land\neg q_i$.

Build a single proof of $\neg G_k$ using only $p_i\Rightarrow r_i$
of the two implications in each row. Exchanging the two values turns
this premise into $q_i\Rightarrow r_i$.
For each decreasing $i$, keep that theorem and specialize it with the
two object projections exchanged. Prove row invariance by congruence,
commutativity and equality symmetry. Lift it through the conjunction
to recover the same $G_{i-1}$ on both sides. The two refutations imply
$p_i$ and $q_i$ under this guard, contradicting $a_i\ne b_i$ by equality
transitivity. Keep just the proof of $\neg G_{i-1}$ across the scratch reset.

The {download}`native experiment <../../scripts/qualification/uf_swap/nested.h>`
uses v59's existing `proof_template_instantiate`. The declarations of
each row are ordered $a_i,b_i,t_i,u_i$. All are object constants.
The typed challenge builder assigns them projections of the kernel
argument $X$. Repack the same balanced pair tree with two leaves
exchanged and leave $Y$ fixed. The original theorem handle supplies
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
In a SLURM compute job, use a private v59 build with the equality tools.
Copy the contents of
`scripts/qualification/uf_swap`, build `make -f Makefile -f swap.mk swap`
and run {download}`bash nested.sh <../../scripts/qualification/uf_swap/nested.sh>`
with absolute paths in `PRIMO` and `Z3`. Each size checks the original
challenge, omits the final swap as a negative test and separately
checks rejection against a satisfiable input in which a second
$p_1\Rightarrow r_1$ replaces $q_1\Rightarrow r_1$. See run-log entry `2026-12-23-uf-nested-substitutions`.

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

For the independent rows above, name the retained equality $p$, the
excluded equality $q$, the consequence $r$ and the domain $D=p\lor q$.
Order Boolean slots by input row and map each detector exclusion to
its row by object IDs. Write $T$ for the conjunction of consequences.
Start with a flat conjunction $G$ of triples $D,p\Rightarrow r,\neg q$.
The smaller branch omits redundant implications and disequalities.
Ask CaDiCaL once about the corresponding clauses and the denial of $T$.
Keep its LRAT dependencies. Lift input clauses to tautologies with
the extra literal $\neg G$ or $T$, propagate those literals through
resolution, and close the first Boolean schema $G\Rightarrow T$.

To discharge a row, replace its last conjunct by $q\Rightarrow r$.
For this substitution, list slots in retained, excluded and consequence
order regardless of their order in the domain. Under the new guard,
instantiate the old theorem at $(p,\bot,r)$
and $(q,\bot,r)$ for that row only. The first old guard follows if $p$
holds and the second follows if $q$ holds. Resolve against the domain.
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
guarded symmetry constraints. The original SLURM tests counted SAT
invocations and tested corruptions against strict Carcara and
the {download}`v60 translator <../../contrib/patches/micromath/uf-typed-v60/README.md>`.
See run-log entry `2026-12-23-uf-nested-export`.

For a shared three-value domain, follow the
{ref}`adjacent-exchange examples <uf-exchange-examples>`. They use a
separate test driver. The {ref}`v61 replay <uf-object-replay>` closes the
earlier v60 gap for these flat clausal proofs.
