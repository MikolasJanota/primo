# Command-line options and output

Run `./build/primo --help` for the complete option inventory of your binary.
The {download}`captured help <../examples/primo-help.txt>` belongs to the
previous captured implementation; it does not yet include `--export-source-prefix`, `--export-alethe-fragment`, `--export-cnf-reduction` or
`--experimental-export-erase-sorts`.
Source metadata is centralized in the review ledger. This page explains the
common controls; the frozen inventory below supplies accepted values and defaults
for that capture.
[Effective policies](policies.md) explains automatic selection and option dependencies.

## Everyday use

| Option | Default | Use and boundary |
| --- | --- | --- |
| `--help`, `-h` | Off | Print grouped CLI help and exit. |
| `--version` | Off | Print revision/build information and exit. |
| `--quiet`, `-q` | Off | Suppress the startup banner; SMT-LIB responses remain enabled. |
| `--stats` | Off | Write query statistics to stderr. See [](../reference/statistics.md). |
| `--export-cnf FILE` | Off | Write one UNSAT CNF/conflict artifact for QF_UF (version 1), experimental QF_LRA (version 2), or bounded experimental QF_LIA (version 3). See [](qf-uf-conflicts.md), [](qf-lra-certificates.md) and [](qf-lia-certificates.md). Incremental solving is unsupported. |
| `--export-alethe FILE` | Off | For one QF_LRA query or the [two-value QF_UF pattern](#two-value-uf-proof), publish a complete Alethe proof at a new path after Carcara checks it against the original assertions. See [checked proof export](#checked-proof-export). |
| `--export-alethe-fragment FILE` | Off | Write the prepared SMT-LIB statement and its retained theory proofs to `FILE` and `FILE.alethe` for one UNSAT query. Supports bounded integer proofs, affine real inequalities and ground object equalities. See [](../leads/alethe-certificate-coverage.md). |
| `--export-source-prefix FILE` | Off | Write signed SAT input clauses and their formulas for one UNSAT QF_LRA query. uM replays them against the original assertions. Mutually exclusive with `--export-cnf` and `--export-alethe-fragment`. Projection records select v5, derived facts select v4, fresh Real conditional definitions select v3, and retained affine Real conflicts alone select v2. Otherwise the producer emits v1. Source export disables UF symmetry breaking. See [](../evidence/alethe-prefix.md#replaying-a-source-prefix). |
| `--export-cnf-reduction=none\|core\|mus` | `none` | With `--export-cnf`, `--export-alethe-fragment` or `--export-source-prefix`, retain all theory lemmas, an UNSAT core, or a subset-minimal set relative to fixed input CNF. See [](qf-uf-conflicts.md#reducing-theory-lemmas). |
| `--experimental-export-erase-sorts` | Off | Temporary QF_UF external-checker experiment; requires `--export-cnf`. Print one fresh object sort, preserving `Bool`; QF_LRA rejects it. See [](qf-uf-conflicts.md#temporary-object-sort-erasure). |
| `--check-model` | Off | Check original assertions against a requested model. Set `:produce-models true` separately; see [](../guide/models.md). |
| `--incremental-mode` | `rebuild` | Choose `rebuild` or the restricted `assumptions` session engine. See [](../guide/sessions.md). |
| `--preprocessing-mode` | `auto` | Choose `auto`, `off`, `basic`, or `strong`. `off` does not bypass required lowering. Assumptions mode admits only `auto` or `off`. |
| `--initial-theory-phase=MODE` | `negative` | Initial SAT truth-value preference: `negative`, `positive`, `none`, `polarity`, or `auto`. See [phase policies](policies.md#initial-phase-hints) for route coverage. |
| `--arithmetic-model-phase=MODE` | `auto` | Refresh arithmetic truth-value preferences from the tableau: `on`, `off`, or `auto`; see {ref}`automatic-lra-heuristics`. |
| `--monotone-elimination`, `--no-monotone-elimination` | `auto` | Enable or disable one-sided Real elimination under the same policy; assumptions sessions reject explicit enabling. |
| `--max-theory-conflicts=N` | Unlimited | Positive budget, up to 1,000,000,000. Counts aggregate SMT-reported conflicts across supported routes; see [conflict-limit accounting](statistics.md#uniform-conflict-budget-implementation-contract). Exhaustion returns `unknown` with `ResourceLimit`. |
| `--qf-uflia-tableau-equalities[=MODE]` | Off | Experimental pre-integer equality delivery: `off`, `scan`, `names`, `fixed`, or `all`. Bare flag selects `all`; use `=MODE` for explicit values. See [policy meanings and limitations](../implementation/uflia-equality-ablation.md) and [prior results](../implementation/uflia-equality-propagation.md). |
| `--qf-uflia-lia-equality-producer=MODE` | `legacy` | Select `legacy` exact-offset rules or `model-unit` current-model-filtered unit rows from CAV 2024 §3.2. Requires equality delivery to be enabled separately; see [integration checklist](../implementation/uflia-equality-propagation.md#cav-2024-model-unit-discovery-integration-checklist). |
| `--lia-cube=MODE` | `uniform` for QF_LIA | Pure QF_LIA model attempt: `off`, `uniform`, or `difference`. QF_UFLIA is unaffected. See {ref}`lia-cubes`. |
| `--lia-cube-steps=N` | `1000` | Repair-step cap for the optional cube LP; exhaustion resumes existing integer search. |
| `--lia-branch-limit=N` | `100000` | Bound integer branch-and-bound nodes; reaching the bound can return `unknown`. See [](../implementation/lia.md). |
| `--lia-branching=MODE` | `hybrid` for QF_LIA; `private` for QF_UFLIA | `hybrid` hands bounded private integer exploration to SAT; see {ref}`lia-hybrid-branching`. Applies to QF_LIA and QF_UFLIA. |
| `--lia-private-branch-factor=N` | `1` | Hybrid private-node factor per original Int term; zero hands off after the preceding integer stages. |
| `--lia-split-atom-limit=N` | `0` | Fresh hybrid SAT-bound cap per solve; zero is unlimited, exhaustion returns `unknown`. |
| `--euf-conflict-ackermann` | Off | Emit bounded conflict-selected congruence clauses in QF_UF and online QF_UFLIA; ordinary checking remains authoritative. |
| `--euf-conflict-ackermann-diagnostics` | Off | Inspect full missing-atom opportunities; alone it emits no clauses. |
| `--euf-conflict-ackermann-atoms=MODE` | `existing` | Opt-in `demand` can name missing non-Boolean equalities at a detached driver boundary; see [scope and ownership](../implementation/euf.md#conflict-selected-ackermann-prototype). |
| `--euf-conflict-ackermann-atom-limit=N` | `4096` | Per-query fresh equality-atom budget in demand mode; zero is unlimited. Whole instances over budget are skipped; this optional cap does not return `unknown`. Auxiliary encoding atoms are excluded. |
| `--cancel-grace-seconds=N` | `1` | Cooperative cancellation grace period after SIGINT/SIGTERM, from 1 to 3600 seconds. This is not a solve-time limit. |

For example:

```bash
./build/primo --quiet --stats docs/examples/first-solve.smt2
./build/primo --quiet --check-model docs/examples/model.smt2
./build/primo --quiet --incremental-mode=assumptions docs/examples/session.smt2
```

Options accept only their declared values/ranges. A name beginning with
`experimental` or a diagnostic switch does not identify a qualified default.
For component-specific controls, use [](../implementation/preprocessing.md),
[](../implementation/euf.md), [](../implementation/lra.md), [](../implementation/quantifiers.md), and
[](../reference/policies.md). The help snapshot includes the options registered at its captured revision;
new controls are documented above until it is refreshed. The prose above is
intentionally a practical subset.

The two automatic-budget options, `--euf-prop-budget` and `--euf-prop-delivery`,
accept exactly `auto`, `unlimited`, or unsigned decimal digits fitting in
`std::size_t`. Zero and leading zeros are accepted; signs, whitespace, trailing
characters and overflow are CLI errors detected before solving by
{repairsource}`parse_auto_budget <src/main.cpp>`. The options'
different zero meanings are described in [effective policies](policies.md).

## Checked proof export

See [Producing and checking certificates](certificate-production.md) for complete
QF_LRA and QF_UF examples through independent kernel checking.

```sh
primo --export-alethe proof.alethe problem.smt2
```

Pass a file or standard input with an explicit QF_LRA logic and one `check-sat`.
Choose a new output path. The query uses Auto preprocessing. SAT prints `sat`
and creates no proof. It skips proof construction and external tool calls. For UNSAT,
Primo checks a candidate against a private snapshot of the input and publishes
the proof atomically once Carcara reports `valid`. If neither route produces a
checked refutation, the command returns an error and leaves the path uncreated.

The Linux executable constructs the proof in C++. Put CaDiCaL and Carcara on
`PATH`, or set `CADICAL` and `CARCARA` to their executable paths. For QF_LRA, only
`--quiet` can accompany this command. Ordinary solving requires neither tool.

By default, local prepared-clause justifications share one in-process
CaDiCaL session per replay when the build includes the CaDiCaL 3 tracer.
Without the tracer, each local call uses the external executable.
Global refutations still require the executable in both modes. Run
`make contrib-cadical` and rebuild Primo to add the matching tracer
header to an older installation.

Set `PRIMO_ALETHE_INCREMENTAL=0` to use fresh external processes for
local calls. Set it to `1` to require the tracer if a local call is
needed. Other explicit values retain the external path. Leave the
variable unset for automatic selection. Set `PRIMO_ALETHE_PROFILE=1`
to report session, base clause and query counts on standard error
when a local session is used. Each incremental
solve uses a cooperative 20-second limit. Loading the common clauses
and translating the resulting proof are outside that interval.

Primo parses the snapshot once. The query owns the declarations and the
original assertion trees, preserving simultaneous `let` bindings and the
distinction between the symbol `|286|` and the numeral `286`. It keeps the
prepared input CNF fixed. After UNSAT, the optional core reduction checks a
five-second budget at solver interruption points. If the budget interrupts
reduction and the query is still active, reconstruction uses all captured
arithmetic conflicts. Cancellation ends the export.

The source route combines clauses from the original assertions with the
retained arithmetic witnesses. The prepared route derives the cited prepared
CNF clauses from the original assertions and replays the final refutation.
Normally Primo tries the source route first. If core reduction exhausts its
budget, Primo tests the preceding arithmetic witness against each new
conflict. When a strict majority of conflicts pass that exact check,
Primo tries the prepared route first. If the first route is unsupported
or Carcara rejects its proof, Primo tries the other route. Both routes render the
cited lemma bridges and include their transitive proof-local definitions.
Both routes use the same Auto query and its recorded source facts. Carcara
reads the original snapshot when it checks each candidate.

If compact prepared replay reaches its 100,000-node syntax limit, Primo
can [select source assertions](../evidence/alethe-auto.md#selecting-source-assertions-after-the-compact-term-limit)
using the final LRAT dependencies and retry within the same limit. This
requires a prepared refutation. Direct preprocessing contradictions have
no such slice. If the selected assertions cannot justify a required
clause, export fails.

To recheck a published proof with the same parser settings, run

```sh
carcara check --allow-int-real-subtyping --expand-let-bindings --apply-function-defs proof.alethe problem.smt2
```

Primo expands supported nullary `define-fun` bodies in their declaration
scope. Parameterized applications remain unsupported by native proof
replay. A `let` shadowing a free name in a definition can cause Carcara
1.1.0 to reject an assumption. Primo then withholds the proof.

The initial query has a 90-second limit. Each CaDiCaL call has 20 seconds and
each Carcara call has 30 seconds. An export can require several calls. Use
`--export-alethe-fragment` for a prepared statement and separate theory lemmas.
[Native ownership, pruning and qualification](../evidence/alethe-native.md#native-construction-port)

(two-value-uf-proof)=
### Two-value UF proof

Explicitly combining `--uf-symmetry-breaking` with `--export-alethe`
selects the experimental QF_UF exporter. Ordinary solving and the default
QF_LRA proof command are unchanged.

```sh
primo --uf-symmetry-breaking --export-alethe exclusion.alethe scripts/qualification/uf_swap/exclusion.smt2
carcara check --strict-parsing exclusion.alethe scripts/qualification/uf_swap/exclusion.smt2
```

Use one final `check-sat`. The first supported form has three assertions over object constants.
For $P=(a=t)$ and $Q=(b=t)$, assert their disjunction, the conjunction
of the forward and reverse implications, and `(not (= a b))`.
The detector must produce a single two-value exclusion. This form
needs no external SAT solver.

The second form uses one assertion over 2 to 16 independent pairs.
For each row use four distinct constant symbols of object sort, disjoint across rows.
Write $R=(t=u)$. The row is
`(and (and (or P Q) (and (=> P R) (=> Q R))) (not (= a b)))`.
Assert the conjunction of the row conjunction and the negation of
the conjunction of the corresponding consequences in row order.
Each row must yield one exclusion. Set `CADICAL` to a CaDiCaL executable
with LRAT support, or put `cadical` on PATH. For example, generate
a four-pair instance and export its {ref}`shared proof <lifting-restricted-sat>`.

```sh
bash scripts/qualification/uf_swap/generate_nested.sh 4 unsat > four.smt2
primo --uf-symmetry-breaking --export-alethe four.alethe four.smt2
```

The independent-pair form uses one local assumption per Boolean theorem.
For kernel replay use [the v62 reader](certificate-symmetry.md#testing-a-smaller-proof).
Versions through v61 reject the inner scope.

The third form is a [single projected conjunction](certificate-symmetry.md#starting-with-an-smt-lib-problem)
beginning with binary object `distinct`, optionally inside `let` bindings.
It supports the SEQ032 example with unary and binary functions. It needs
one two-value group, one exclusion (`c3 ≠ c_1` in SEQ032), clauses the writer can project
directly, and external CaDiCaL. Use uM v64 for independent replay of both SEQ032 and SEQ015.

In all three cases Primo writes a proof only after Carcara checks the original input. This mode accepts
`--quiet` and has no SAT reporting path.
An unsupported query, including a satisfiable control, returns an error
without publishing a proof. See the
{ref}`derivation <producing-a-two-value-exclusion-proof>`.

## Phase option names and compatibility

`--initial-theory-phase` chooses the policy installed at initialization;
`--arithmetic-model-phase` controls later tableau-based preferences for
arithmetic atoms. Both control truth values, while SAT keeps variable
selection. Neither option introduces numeric assumptions or a target-value
search policy. The rename preserves defaults and route behavior.

The arithmetic option already uses the current assignment without additional
pivots for phase selection. Its [implementation and paper basis](../implementation/arithmetic/lra/search.md#model-phase-hints)
describe this existing mechanism and its delivery differences from the literature.

The old `--theory-phase` spelling is an alias of
`--initial-theory-phase`. Legacy `--lra-model-phase` (including
`--lra-model-phase=false`) and `--no-lra-model-phase` remain accepted in the
help's compatibility section. If both legacy flags are supplied, the negative
form retains precedence. Do not mix the new arithmetic policy with either
legacy flag: this is a command-line error, even when their values agree.
Use `--arithmetic-model-phase=auto` explicitly to request automatic selection.
C++ policy fields and existing statistic keys keep their names. The
{phaseclisource}`CLI implementation <src/main.cpp>` performs the rename
and compatibility resolution; [phase-control literature](../papers/arithmetic-phase-control.md)
explains the separate heuristic investigation.

## Preprocessing strengthening and diagnostics

`--preprocess-bound-tightening` (default off) enables actual unconditional bound
strengthening after required lowering in rebuild sessions. Its
`--preprocess-bound-work-limit=N` defaults to 100,000 operations; zero emits no
new bounds. Exhaustion continues normal solving with sound partial deductions.
At most 4,096 improved endpoints are emitted. Assumptions sessions reject the
option. See [the implementation](../implementation/preprocessing.md).
This option is experimental; [end-to-end acceptance is blocked](../leads/preprocessing-bound-tightening.md#qualification-is-blocked)
by a memory-exhaustion cleanup abort reproduced on both the baseline and candidate.

`--preprocess-only` stops before search. Use it with `--stats` to inspect
preprocessing cost and formula-size counters independently of solving. It
returns `unsat` if ground preprocessing proves a contradiction and `unknown`
otherwise, including when simplification leaves no assertions. It does not
print the transformed formula. With quantified `UF` input it stops after the
frontend: ground preprocessing does not support binders, and neither
instantiation nor SAT/theory search runs. Unsupported inputs remain unsupported.
The option defaults off and is not accepted in assumptions mode.

For numeric bound opportunities in the original unconditional arithmetic input,
add `--arithmetic-bound-diagnostics` (also default off):

```sh
./build/primo --quiet --arithmetic-bound-diagnostics --preprocess-only --stats input.smt2
```

This reads explicit input bounds before rewriting and counts stronger bounds
derivable from one constraint at a time, including integer rounding. It only
records statistics; it does not add bounds or change solving decisions. See
[the detector's scope](../implementation/preprocessing.md) and
[counter definitions](statistics.md#root-bound-opportunity-counters).
`--preprocess-only` avoids SAT search; `--max-theory-conflicts=N` instead allows
search but limits reported theory conflicts, not all SAT conflicts or wall time.

## Output and exit status

SMT-LIB answers, models and errors go to stdout. Diagnostics, startup information
and optional statistics go to stderr. Use `--quiet` when scripting.

The command loop returns zero when it finishes without a command/unsupported
failure; this includes normal `sat`, `unsat` and `unknown` responses. It returns
2 for a command error or an unsupported command/solving result. File-opening and
most explicit option-validation failures return 1. The incompatible combination
of `--qf-uflra-online-euf` and `--model-equality-branching` returns 2; CLI parsing
can return its own nonzero status. Cancellation and external termination need separate treatment.
An exit code alone never distinguishes SAT from UNSAT.

Each input file creates a fresh session. A command error stops the current
stream; an unsupported response marks a nonzero status but can allow later
commands to be processed. For reliable automation, capture the full response
sequence and stderr, and identify which `check-sat` each answer belongs to.

These conventions come from {source}`src/main.cpp` and
{source}`src/cli/response_printer.cpp`.

## Where defaults live

CLI registration and validation currently live in {source}`src/main.cpp`, enum
spellings in {source}`src/cli/option_names.hpp`, and solver defaults in
{source}`src/smt/check_sat.hpp`. Strategy selection can determine whether a
particular option takes effect. The placeholder {source}`src/cli/options.cpp` and
{source}`src/cli/options.hpp` are not the authoritative option implementation.

The documentation example checker compares the captured help with the built
binary. Update the help snapshot only after reviewing changed defaults and the
affected manual pages; it is evidence for this revision, not a substitute for
explaining new behavior.

## Complete CLI inventory

The snapshot is checked by the existing documentation example checker. The
word “scaffold” in the banner is the current CLI description, not a capability
classification. Experimental split counts are bounded by the available atoms,
as explained in [tactics](tactics.md).

```{literalinclude} ../examples/primo-help.txt
:language: text
```

The QF_UFLIA component route enforces all registered EUF assignments online,
including both polarities of demand atoms. `--pure-theory-filter` does not
weaken that component contract; standalone UF retains its documented filtering
and filtered-fact model reconstruction. See [EUF filtering](../implementation/euf.md#when-pure-theory-filtering-is-sound).
