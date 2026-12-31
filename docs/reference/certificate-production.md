# Producing and checking certificates

A normal `unsat` answer tells you what Primo concluded. To check the
reasoning independently, ask for a proof and keep it beside the input.
For checked Alethe export Primo invokes Carcara before publishing.
For an independent kernel check, build a uM challenge from the **same input**,
translate the proof into a solution, and run `check-solution`. The examples
below take both routes to completion.

Start with [three Real inequalities](#real-inequalities). Follow
[the proof step by step](certificate-reasoning.md), then see how
[symmetry changes the argument](certificate-symmetry.md). The
[results chapter](certificate-results.md) explains how far the methods
have been tested. The format references and the
[development chapters](../leads/alethe-certificate-coverage.md)
give the detailed rules, implementation history and reproduction commands.

## Choose the statement to prove

| Requested output | What the producer writes | What still needs checking |
|---|---|---|
| [Checked export](options.md#checked-proof-export) | `--export-alethe FILE` publishes a complete proof against the original QF_LRA assertions. Explicit symmetry breaking selects [three specific QF_UF forms](options.md#two-value-uf-proof). | Carcara has checked the proof. Independent uM replay is separate. |
| [Theory fragments](../evidence/alethe-format.md#from-primo-to-the-um-kernel) | `--export-alethe-fragment FILE` writes a prepared statement and theory proofs in `FILE.alethe` for supported UF, LRA or LIA inputs. | Close the Boolean refutation. An original-input claim also needs a derivation of the prepared clauses from the source. |
| [Source prefix](../evidence/alethe-prefix.md#replaying-a-source-prefix) | `--export-source-prefix FILE` records signed clauses, bindings and applicable witnesses for QF_LRA. | Replay the obligations against the original challenge and reconstruct the refutation. |
| [UF v1](qf-uf-conflicts.md), [LRA v2](qf-lra-certificates.md), [LIA v3](qf-lia-certificates.md) | `--export-cnf FILE` records prepared clauses and theory conflicts. | Check the theory witnesses and propositional contradiction. This establishes the exported problem. The source conversion remains a separate obligation. |

Use one query per example. For intermediate exports,
`--export-cnf-reduction=core` or `mus` can reduce retained theory lemmas
with the input clauses fixed. Reducing the set of lemmas cannot establish
the source conversion.

## Run the examples

Run each Bash block from the Primo repository root in a SLURM compute job.
Export absolute executable paths in `PRIMO`, `CADICAL` (with LRAT support)
and `CARCARA`. Set `UM` to the absolute root of a built
{download}`uM v62 checkout <../../contrib/patches/micromath/uf-typed-v62/README.md>`.
Follow its recovery and build instructions. Each block prints a fresh
output directory and keeps its files. For Carcara alone, stop after
`"$CARCARA" check` and omit the uM setup.

SLURM job `679239` ran all three blocks with Primo `a0408bfc`,
Carcara `819f309` and uM v62. All five solutions passed the independent
kernel check. The [symmetry chapter](certificate-symmetry.md#testing-a-smaller-proof)
explains how the reader checks the local guard in the second proof.

### Real inequalities

In {download}`qf-lra-export.smt2 <../examples/qf-lra-export.smt2>`,
$x \ge 2$ and $y > 0$ force $x+y>2$, contradicting $x+y \le 2$.
The strict inequality matters. With $y \ge 0$ instead, $x=2,y=0$
would satisfy every assertion.

```bash
set -eu
out=$(mktemp -d "$PWD/cert.XXXXXXXX")
echo "$out"
src=docs/examples/qf-lra-export.smt2
"$PRIMO" --quiet --export-alethe "$out/real.alethe" "$src"
"$CARCARA" check --allow-int-real-subtyping --expand-let-bindings \
  --apply-function-defs "$out/real.alethe" "$src"
"$UM/build-axioms" --fragment finitary "$out/real-axioms.umd"
"$UM/smt/build-lra-challenge" "$out/real-axioms.umd" "$src" "$out/real.umd"
"$UM/smt/prove-lra" "$out/real.umd" "$out/real.alethe" "$out/real.ump" --alethe
"$UM/check-solution" "$out/real.umd" "$out/real.ump"
```

Look for `unsat` from Primo, `valid` from Carcara and `challenge proven`
from the final kernel invocation. The finitary axioms and original assertions
determine `real.umd`. The prover reads that challenge and the Alethe steps
to produce `real.ump`. Only the last command checks the solution independently.
The {ref}`frozen QF_LRA results <frozen-real-kernel>`
record which proofs and checker versions were tested.

### Two independent UF pairs

The {download}`generator <../../scripts/qualification/uf_swap/generate_nested.sh>`
creates two rows. Each requires $P \lor Q$ and both implications
$P \Rightarrow R$ and $Q \Rightarrow R$. Here $P$ and $Q$ equate the row's
term to one of two distinct values. Each row forces its own $R$, yet the
input denies that both consequences hold.

```bash
set -eu
out=$(mktemp -d "$PWD/cert.XXXXXXXX")
echo "$out"
src="$out/pairs.smt2"
bash scripts/qualification/uf_swap/generate_nested.sh 2 unsat > "$src"
"$PRIMO" --quiet --uf-symmetry-breaking --export-alethe "$out/pairs.alethe" "$src"
"$CARCARA" check --strict-parsing "$out/pairs.alethe" "$src"
grep -c ':rule forall_inst ' "$out/pairs.alethe"
"$UM/build-axioms" --fragment equality "$out/eq.umd"
"$UM/smt/build-typed-challenge" "$out/eq.umd" "$src" "$out/pairs.umd" --typed-source
"$UM/smt/translate-typed-uf" --bool-lemmas "$src" "$out/pairs.alethe" \
  "$out/pairs.umd" "$out/pairs.ump"
"$UM/check-solution" "$out/pairs.umd" "$out/pairs.ump"
```

Expect `unsat`, `valid`, a count of `5` and a final `challenge proven`.
The explicit `--strict-parsing` command adds a qualification check.
Primo internally uses the Real example's Carcara flags for both exports.
The count measures theorem applications. The
{ref}`nested construction <lifting-restricted-sat>` uses one restricted
CaDiCaL refutation, then two applications per row to remove its exclusion
and one final application to the original equalities. The typed challenge
uses equality axioms. The v62 translator reconstructs the Boolean lemmas
and their substitutions before the kernel checks the resulting solution.
The {download}`qualification script <../../scripts/qualification/uf_swap/check_nested.sh>`
also changes a resolution premise, a substitution and the challenge to test rejection.

For the [SEQ032 example](certificate-symmetry.md#starting-with-an-smt-lib-problem), use the public CLI and uM v64.
For other **shared domains**, use the {ref}`separate test examples <uf-exchange-examples>`.
That writer binds object parameters and discharges adjacent exchanges.
The {ref}`object replay introduced in v61 <uf-object-replay>` also works in v62. It handles
the ten archived proofs that v60 rejected. Both Carcara and the independent
kernel accepted them against the original inputs. The public nested exporter still requires
2 to 16 independent pairs.

### Replay the three intermediate exports

Use the same Real input with preprocessing off to see where the proof
starts. The three assertions become unit clauses. The arithmetic witness
adds the clause saying that at least one of the three must be false.
The fragment ends at that lemma. Checking it as a complete proof in
Carcara gives `proof does not conclude empty clause`. The uM prover can
supply the missing Boolean refutation using CaDiCaL.

```bash
set -eu
out=$(mktemp -d "$PWD/cert.XXXXXXXX")
echo "$out"
src=docs/examples/qf-lra-export.smt2
"$PRIMO" --quiet --preprocessing-mode=off --export-cnf "$out/conflicts.sexp" "$src"
"$PRIMO" --quiet --preprocessing-mode=off --export-source-prefix "$out/source.prefix" "$src"
"$PRIMO" --quiet --preprocessing-mode=off --export-alethe-fragment "$out/prepared.smt2" "$src"
"$UM/build-axioms" --fragment finitary "$out/ax.umd"
"$UM/smt/build-lra-challenge" "$out/ax.umd" "$src" "$out/source.umd"
"$UM/smt/build-lra-challenge" "$out/ax.umd" "$out/prepared.smt2" "$out/prepared.umd"
"$UM/smt/prove-lra" "$out/source.umd" "$out/conflicts.sexp" "$out/conflicts.ump" --cadical "$CADICAL"
"$UM/check-solution" "$out/source.umd" "$out/conflicts.ump"
"$UM/smt/prove-lra" "$out/source.umd" "$out/source.prefix" "$out/source.ump" \
  --source-prefix --cadical "$CADICAL"
"$UM/check-solution" "$out/source.umd" "$out/source.ump"
"$UM/smt/prove-lra" "$out/prepared.umd" "$out/prepared.smt2.alethe" "$out/prepared.ump" \
  --alethe --cadical "$CADICAL"
"$UM/check-solution" "$out/prepared.umd" "$out/prepared.ump"
```

Expect three `unsat` results and three successful kernel checks.
The first two solutions use `source.umd`. For the conflict file, the
[original-source prover](qf-lra-certificates.md#micromath-verification-from-the-original-source)
reconstructs the clauses itself. For the prefix, it justifies the recorded
clauses from the assertions. The last solution proves `prepared.umd`,
whose assertions come from Primo's generated statement. Even in this
small example, record which input the challenge builder read.

## How a checked proof reaches disk

1. The {certsource}`CLI <src/cli/checked_alethe.cpp#L213>` refuses an existing
   destination and snapshots the input. A worker constructs a private
   candidate. Explicit UF symmetry selects
   {guardsource}`construct_symmetry_alethe <src/smt/alethe_symmetry.cpp#L825>`,
   which checks the input pattern and the symmetry detector's result.
   The following two steps describe the Real route.
2. During the Auto query, the {certsource}`exporter <src/smt/cnf_export.cpp#L748>`
   captures the source assertions, preprocessing facts, SAT variable bindings,
   clauses and weighted arithmetic conflicts. The
   {certsource}`AletheProblem <src/smt/alethe_problem.hpp#L25>` owns these records
   after the clausifier and SAT backend go away. Its term IDs refer to the
   frontend's term manager for the duration of the consumer call.
3. {certsource}`construct_alethe <src/smt/alethe_replay.cpp#L1509>` can close
   clauses derived directly from the source or justify the prepared clauses
   used in the final refutation. The
   {certsource}`LRAT slice <src/smt/alethe_lrat.hpp#L29>` records dependencies
   back to the ordered SAT inputs. Input ID 1 selects the first label.
   Resolution steps use these labels and the corresponding atom spellings.
   If construction reports unsupported input or checking fails, Primo can
   try the other [reconstruction route](options.md#checked-proof-export).
4. Carcara reads the candidate and the snapshot. The worker requires exit
   status zero and exactly one recognized verdict, `valid`. After worker
   success the parent publishes by hard link. The private files are temporary.
   Preserve the original yourself for replay.

## Diagnose a missing or rejected proof

- A satisfiable QF_LRA query prints `sat` and produces no proof. The experimental
  UF command reports an error on the satisfiable control. An export error
  alone gives no satisfiability verdict.
- If Carcara rejects a recheck, compare the input bytes and parser flags
  with the example. A fragment's companion statement can differ from the
  original even when both filenames end in `.smt2`.
- If translation stops, record the first rejected step and the translator
  revision. A missing solution leaves the kernel verdict open.
- If the kernel rejects a solution, retain the exact input, axioms, challenge,
  proof and solution together with tool revisions. A solution for one
  challenge cannot establish a changed challenge without rechecking.
