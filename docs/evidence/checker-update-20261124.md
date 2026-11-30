# Focused Micromath update comparison

This comparison tests checker `058886d0` against the preserved `62353d2d`
build on identical saved inputs. Primo is not rerun. It is a selected regression
sample, not a full sweep or a solver-performance comparison.

## Selection and acceptance

The {download}`13-case selection <../../benchmarks/checker-regressions/checker-update-20261124/selection.json>`
contains ten complete proof replays and three explicitly partial probes:

- Four NEC allocation failures with complete saved certificates: free-list,
  SAT, shared-theorem and node-page diagnostics.
- One passing NEC control and five application-derived passing controls:
  FISCHER fairness, WiSA, CIRC, UART and clock synchronization.
- One large NEC challenge-builder allocation case, tested only through
  challenge construction.
- Two NEC challenge-loading/Boolean-selection cases without complete saved
  certificates. These use an empty certificate stream to observe diagnostics;
  they are not proof replays and cannot increase verification coverage.

The [allocation inspection](../coverage/checker-allocation-inspection-20261115.json)
supplies the NEC identities, streamed statements and failure diagnostics.
The [full inventory](../coverage/full-arithmetic-certificates-20261108.json)
pins the complete saved native certificates. The
[medium-case ledger](../coverage/checker-medium-20261111.json) supplies the five
other application controls and their earlier verified outcomes. The new
selection preserves those file identities and available input hashes; its
`previous_stream_index` or control name identifies the corresponding source row.

Both profiles rebuild their own challenge from the same saved exported-CNF
statement. For complete replays, the same saved native certificate is streamed
to the producer; only the existing LIA version-3 to version-2 envelope mapping
is applied. The producer constructs the proof consumed by the independent
kernel. Raw producer output is piped into that kernel, without a proof file.
Verification requires both process exits zero, an exact
`challenge proven` line, and no `Inconsistency proven!` line. Passing a partial
probe is never counted as verification of a refutation.

Each child receives a 5 GiB address-space limit. The whole SLURM task has 5 GiB
and two CPUs, matching the recorded streamed-run memory allocation. There is
no external stage deadline or file-size cap. Native reconstruction guards are
irrelevant because no native solving is performed. Saved-input byte sizes and
available historical hashes are checked. Both profiles hash their statement;
collection must check equality where no earlier statement hash was recorded.

## Replay workflow

The {checkerupdatesource}`replay runner <scripts/replay_checker_update.py>`
validates the checker revision, clean tracked sources, completed build report,
six executable hashes and the original LRAT-capable CaDiCaL hash before running
each case. `saved_file` restricts input paths to the saved-artifact root.
It checkpoints stage starts and outcomes through `write_json`, and records
child exit codes, wall times and `wait4` resource measurements. The resource
high-water marks are per waited child and descendants, not summed concurrent
memory or the size of a rejected allocation. Source file hashes identify the
runner and its imported replay helpers.

The {arithmeticstreamsource}`streaming helpers <scripts/stream_arithmetic_certificate.py>`
own `certificate_chunks` for bounded-block transport, `limited` for child
resource limits, and `stop_group` for process cleanup. A broken
pipe is recorded as transport evidence; it cannot override failed producer or
kernel exits. Child groups are killed before pipe handles are closed during
cleanup, including interruption. The result stores diagnostic tails using
{remainingcheckersource}`tail <scripts/replay_checker_handoff.py>`, not a
retained raw proof. Complete kernel output is scanned for acceptance markers
by `kernel_markers`; diagnostic truncation does not define acceptance. The
{remainingcheckersource}`pipeline_status <scripts/replay_checker_handoff.py>`
helper combines those markers with both process exits.

The {checkerupdatesource}`SLURM wrapper <scripts/slurm_replay_checker_update.sbatch>`
assigns even array tasks to the old build and odd tasks to the new build,
with the case index equal to the task index divided by two. Checker roots,
build reports and saved-artifact locations are supplied through environment
variables. No private connection details are part of the selection.

## Results

The [comparison ledger](../coverage/checker-update-20261124.json) records all
26 original paired outcomes, build fingerprints, per-stage resources and the
isolated UART confirmation. The new checker builds cleanly. Both profiles
verify the FISCHER qualification input before the remaining sample is launched.
Across ten complete proof cases, the old checker verifies six and the new
checker five. All six are previously passing controls; none of the four NEC
allocation representatives is recovered.

The control timings below measure the producer/kernel pipeline after challenge
construction, including certificate transport. Steps are the producer's
reported exported raw-proof instructions. Concurrent jobs and shared input/cache
effects make these wall times indicative, not isolated CPU speed measurements.

| Control | Old seconds | New seconds | Old exported steps | New exported steps |
| --- | ---: | ---: | ---: | ---: |
| NEC medium `checkpass_pwd` | 83.7 | 57.8 | 16,121,823 | 16,104,825 |
| FISCHER fairness | 44.6 | 43.6 | 59,401,547 | 56,023,419 |
| WiSA | 28.4 | 25.5 | 57,924,848 | 51,305,035 |
| CIRC simple bit adder | 99.4 | 39.5 | 216,066,677 | 95,794,275 |
| UART serial decoder | 29.1 | fails | 57,483,148 | incomplete |
| Clock synchronization | 69.6 | 27.3 | 162,602,600 | 57,442,093 |

The CIRC and clock examples show substantially smaller completed proofs. The
update does not solve the tested large-input allocation problems:

| NEC case | Replay scope | Old diagnostic | New diagnostic |
| --- | --- | --- | --- |
| `large/getoption_directories/prp-7-46` | Complete proof | Free-list allocation | Free-list allocation |
| `large/getoption_directories/prp-5-50` | Complete proof | SAT allocation | SAT allocation |
| `large/getoption_directories/prp-7-47` | Complete proof | Shared-theorem allocation | SAT-vector allocation |
| `large/getoption_directories/prp-7-50` | Complete proof | Node-page allocation | Shared-theorem allocation |
| `large/checkpass_pwd/prp-38-37` | Challenge only | Term-index allocation | Term-index allocation |
| `med/checkpass_pwd/prp-32-33` | Empty-certificate probe | Challenge loading: out of memory | Challenge loading: out of memory |
| `large/checkpass/prp-37-46` | Empty-certificate probe | Boolean-selection allocation | Challenge loading: out of memory |

Different allocation labels do not establish different correctness behavior or
prove a scheduler OOM. Large challenge-building wall times also include
substantial waiting: the first NEC pair takes about 373 seconds in that stage
but about 17 seconds of recorded CPU time per profile. This observation does
not identify the cause of the wait.

### UART regression and author replay

`uart/uart-28.base.cvc.smt2` verifies with the old producer/kernel pair. With
identical statement and certificate hashes, the new producer reports
`Logic failure: rearrangement preserves sum output`, both processes exit one,
and the kernel prints `invalid solution`. The new failure repeats in a separate
isolated job, so it is not classified as an allocation failure or a timeout.
An independent {checkerupdatesource}`exact-rational validation <scripts/check_lra_certificate.py>`
passes all 5,671 arithmetic witnesses
(45,602 coefficient entries) in that same native certificate. The check does
not invoke a second propositional SAT solve; the old kernel replay already
verifies the complete exported-CNF refutation. The 24 November sample does not diagnose the implementation; the 26 November
follow-up below does.

The {download}`author replay bundle <../../benchmarks/checker-regressions/checker-update-20261124/uart-regression.tar.gz>`
is 338 KB compressed. It contains the saved exported-CNF statement, the complete
2.31 MB native certificate, input fingerprints, observed old/new outcomes,
instructions and `replay.sh`. It includes no executables or raw Micromath proof.
The {download}`bundle manifest <../../benchmarks/checker-regressions/checker-update-20261124/uart-regression-manifest.json>`
records every payload hash. The bundled script itself was replayed on SLURM
against both builds: the old replay succeeds and the new replay reproduces
the same diagnostic. The bundle is ready for the author to replay. The old
qualified checker is retained; these results do not qualify the new version
as its replacement.

### Workflow qualification and provenance

The {download}`metadata archive <../../benchmarks/checker-regressions/checker-update-20261124/results-metadata.tar.gz>`
retains sanitized paired receipts, build metadata, terminal scheduler accounting,
validation results and the exact measured runner. The comparison ledger records
its archive fingerprint and the feedback payload hashes.
The sample used runner hash `f9c5f481`; the
{checkerupdatesource}`committed runner and regression tests <tests/python/test_checker_update.py>`
subsequently strengthen complete-output marker scanning and interrupted-pipe
cleanup. The two focused tests pass on SLURM. Sample kernel output files are
only 17 bytes each and were rescanned completely during collection, so the
stronger marker scan does not change their acceptance. The isolated UART
confirmation uses the committed runner.

The initial qualification submission failed before checker execution because
of a replay-wrapper argument mismatch. The corrected qualification and sample
are recorded separately; that setup error is not counted as a checker failure.
No native source, solving, or certificate minimization is changed. This sample
adds no new cumulatively verified case.

## Interpretation boundary

Positive controls can reveal regressions or changes in proof cost. Allocation
representatives can show whether particular previous failures persist; they
do not estimate a full-family recovery rate. Freshly rebuilt challenge bytes
may differ between checker revisions. The original exported-CNF statement and
certificate must remain identical across each pair. Kernel verification does
not check Primo's original-SMT-to-CNF transformation.

## 26 November: gate before the full evaluation

Upstream advanced to `4363cf2a8501bbaab3e2e48f303b7bc019b245f9`. Before the
requested full 3,849-case evaluation, a
{download}`four-case gate <../../benchmarks/checker-regressions/checker-gate-20261126/selection.json>`
replays the UART regression and three passing controls. All four must verify
before the sweep is launched. The
{checkergatesource}`gate wrapper <scripts/slurm_checker_regression_gate.sbatch>`
uses the same qualified replay runner, saved certificates, raw producer/kernel
pipe and 5 GiB limits; it performs no native solving.

The first build completes with a make clock-skew warning. The
{checkergatesource}`build job <scripts/slurm_build_micromath_update.sbatch>`
runs `make clean` before compilation. A second build has empty build stderr,
including no clock-skew warning; only that second build is used for the gate. The
[gate ledger](../coverage/checker-gate-20261126.json) and
{download}`metadata archive <../../benchmarks/checker-regressions/checker-gate-20261126/results-metadata.tar.gz>`
record both builds, all four input fingerprints, diagnostics and terminal job
accounting.

| Gate case | Latest checker result |
| --- | --- |
| `uart/uart-28.base.cvc.smt2` | Producer logic failure: `rearrangement preserves sum output`; producer/kernel exits 1/1 |
| FISCHER fairness | Verified; exits 0/0 |
| CIRC simple bit adder | Verified; exits 0/0 |
| Clock synchronization | Verified; exits 0/0 |

The UART statement and native-certificate hashes match the existing author
bundle and the earlier isolated failure. The regression therefore persists on
`4363cf2`; no checker-internal diagnosis is attempted. The gate fails, so the
full evaluation is **held and was not launched**. This is a four-case readiness
result, not new full-corpus coverage. The existing replay bundle remains the
input handoff; the gate ledger supplies the new revision's failure receipt.

## 26 November: locate and repair the UART regression

The newly failing UART case stops in Micromath's
[`rearrange` in `smt/linear-normalize.c`](https://git.olsak.net/mirek/Micromath/src/commit/4363cf2a8501bbaab3e2e48f303b7bc019b245f9/smt/linear-normalize.c#L370), during the four-argument `SHUFFLE` operation. This is arithmetic
proof construction after Primo has already reported UNSAT and exported the
saved certificate. The producer aborts; the downstream kernel then rejects the
incomplete stream. It is not a new kernel rejection of a completed proof.

Instrumentation on upstream `4363cf2` records these application theorems,
written as `output = operator(left, right)`:

```text
parent: 1610517 = add(1608541, 1555107)
left:   1608541 = add(1457966, 1498)
right:  1555107 = add(1457966, 1498)
result: 1610550 = add(1610548, 1610549)
```

The two children have distinct output symbols but identical application heads.
[`proof_recipe_apply_facts` and its fact lookup](https://git.olsak.net/mirek/Micromath/src/commit/4363cf2a8501bbaab3e2e48f303b7bc019b245f9/prover/core/recipes.c)
match supplied facts by
exact operator and arguments, taking the first match. The [recipe header](https://git.olsak.net/mirek/Micromath/src/commit/4363cf2a8501bbaab3e2e48f303b7bc019b245f9/prover/core/recipes.h#L134)
explicitly specifies that this is not congruence closure. Substituting the shuffle therefore
uses the left output for both occurrences of the common child application.
The original parent fact still contains the right output, so it no longer
matches the instantiated input sum. A new output is constructed and the
`rearrangement preserves sum output` invariant fails. The old checker verifies
these same saved inputs; the newer normalization exposes this alias case.
The first introducing upstream commit has not been bisected.

The proposed repair is local to `rearrange`. When both child facts have the
same operator and arguments but different outputs, first prove `right = left`
by composing their application equations. Rewrite the parent's right argument
using that equality. Its output remains unchanged, while its arguments now
match the recipe's first-match spelling. Then invoke the existing recipe and
retain the invariant check. This uses ordinary checked equality/transitivity
and [application rewriting](https://git.olsak.net/mirek/Micromath/src/commit/4363cf2a8501bbaab3e2e48f303b7bc019b245f9/prover/logic/bool.c#L375);
`rewrite` in the normalizer checks the application and retains its output.
The patch changes no kernel code, axiom or challenge.
It copies theorem bodies before proof-building calls can grow storage.

The {download}`11-line candidate patch <../../benchmarks/checker-regressions/checker-uart-alias-20261126/parent-alias.patch>`
applies to upstream `4363cf2a8501bbaab3e2e48f303b7bc019b245f9` with
`git apply --unidiff-zero parent-alias.patch`. An isolated external checkout
records it as `35d18f040b58fab5a2f42be9efe7b9224b895e8d`; that commit is local
to the cluster and has not been published upstream. The existing UART replay
bundle remains the reproducer. After applying and rebuilding the patch,
run its `replay.sh /path/to/Micromath /path/to/cadical /fresh/output` inside
SLURM.

| Candidate replay | Complete kernel result | Replay wall time |
| --- | --- | ---: |
| UART | Verified; producer/kernel exits 0/0 | 20.6 s |
| FISCHER fairness | Verified; exits 0/0 | 43.5 s |
| CIRC simple | Verified; exits 0/0 | 39.1 s |
| Clock synchronization | Verified; exits 0/0 | 26.9 s |

The candidate UART proof emits 39,573,613 kernel steps. All four checks use the
saved statement/certificate hashes, `--raw`, direct producer-to-kernel pipes,
5 GiB child address-space limits and 5 GiB SLURM tasks, with no external stage
or file-size caps. Replay times include axiom and challenge construction. They describe these
runs, not a controlled speedup claim.
The clean candidate build is job 473578; replay array 473579 covers the four
cases. Job 473584 runs Micromath's `make -j4 check-lra check-lia` successfully,
including normalization stress, saved theories and invalid-witness rejection.
The {checkeraliasfixsource}`arithmetic test wrapper <scripts/slurm_check_micromath_arithmetic.sbatch>`
puts the pinned CaDiCaL on `PATH`. An earlier test job skipped the end-to-end
checks because CaDiCaL was absent from `PATH`; it is not qualification evidence.
Two stalled debugger jobs were cancelled and one stopped on an unsupported GDB
command; the diagnosis comes from explicit instrumentation in job 473576.
A separate producer-only probe succeeds but is not used as kernel acceptance.
The {checkeraliasfixsource}`diagnostic wrapper <scripts/slurm_diagnose_checker_rearrangement.sbatch>`
records the instrumented diff and discards proof stdout. The archived measured
wrapper predates added environment checks and header-selection cleanup in the
committed wrapper; no timing or correctness claim depends on those edits.

The [candidate ledger](../coverage/checker-uart-alias-20261126.json) and
{download}`sanitized receipts <../../benchmarks/checker-regressions/checker-uart-alias-20261126/results-metadata.tar.gz>`
retain the theorem trace, measured diagnostic insertions (as a zero-context
patch), build/source/binary fingerprints, complete gate receipts, checker test
output and terminal scheduler accounting. A labelled provenance receipt links
the diagnostic diff’s base-file blob to upstream `4363cf2`; the original probe
wrapper did not capture a historical clean-status receipt. The candidate’s
revision and clean tracked-source status were collected after the runs. These results
support this specific repair proposal. They do not qualify a full replacement
checker, launch the full sweep or repair the historical NEC allocation failures.
No Primo source or certificate format changes in this experiment.

The {download}`combined author handoff <../../benchmarks/checker-regressions/checker-uart-alias-20261126/mirek-handoff.tar.gz>`
contains the patch, saved UART input and replay script, validation receipts,
checksums and a proposed PR description. It is 356 KB compressed. The local
candidate branch is `fix/uart-shuffle-alias`; no fork or PR has been published.

## Patched full sweep: launched 26 November

The user authorized the full arithmetic evaluation with the isolated patched
checker `35d18f0`, without waiting for upstream integration. Array 473646 runs
64 workers with two CPUs and 5 GiB each. This is a candidate evaluation;
upstream `4363cf2` and the previously qualified baseline remain separate.
The run has now finished. The [30 November terminal audit](um-coverage-20261130.md#completed-earlier-sweep)
records 3,394 independently verified cases, 345 uM failures and 110 native
failures, with no unfinished cases. The following paragraphs describe its
launch configuration; the original progress snapshots remain historical.

The {download}`complete selection <../../benchmarks/checker-regressions/checker-full-20261126/selection.json>`
covers all 3,849 historically solved UNSAT cases: 605 QF_LRA and 3,244 QF_LIA.
The {checkerfullsource}`selection builder <scripts/prepare_checker_full_sweep.py>`
consumes the original inventory and partitions it by availability of recorded
certificate and exported-CNF sizes/hashes. It preserves each logical file and
input hash. There are 3,309 saved-pair replays (577 LRA, 2,732 LIA) and 540
fallback exports (28 LRA, 512 LIA). A deterministic greedy assignment balances
historical time estimates across the
{download}`64-worker plan <../../benchmarks/checker-regressions/checker-full-20261126/plan.json>`;
it is scheduling machinery, not a new solver algorithm.

The {checkerfullsource}`full-sweep wrapper <scripts/slurm_checker_full_sweep.sbatch>`
checks the native executable hash, pinned CaDiCaL, checker revision, clean
tracked sources and six build hashes. Each worker runs its cases serially,
writing a separate durable result and a completion receipt per case. Saved
pairs use `replay_checker_update.py`, which checks both input hashes and sizes
before building the challenge and streaming the raw proof to the kernel.
Fallbacks use `stream_arithmetic_certificate.py` and qualified native `0b00c309`:
the original input snapshot is hashed, then exported with CORE minimization.
Only the CNF prefix is temporarily spooled; the certificate and proof streams
are not retained in RAM or written as whole files. Generated statements and
checker challenges remain case artifacts. Neither path invokes Yices or adds
external stage deadlines or file-size caps. Native reconstruction guards remain
unchanged. Failed or incomplete exports must remain distinct from checker
failures; only complete kernel acceptance counts as verified.

The {checkerfullsource}`qualification wrapper <scripts/slurm_qualify_checker_full_sweep.sbatch>`
passes four focused workflow tests on SLURM job 473645 and checks all selected
saved files exist, saved-pair sizes agree, and every case appears exactly once
in the plan. The checked-in
{checkerfullsource}`partition tests <tests/python/test_checker_full_sweep.py>`
exercise missing-input fallback coverage and duplicate-identity rejection.
The previously passed four-case patched-checker gate and `check-lra check-lia`
remain the proof qualification before submission. No SAT-model stage applies:
this selected cohort contains only historical UNSAT cases. No native solver
implementation or format changes are part of the launch.

The [full-sweep ledger](../coverage/checker-full-20261126.json) records the
qualified revisions, binary hashes, manifests, qualification receipt, resource
policy and run location. The first snapshot was provisional. Saved-pair results
can be compared on identical certificates; fallback results also depend on a
fresh native export and cannot alone establish checker regressions. No
upstream promotion follows from this candidate sweep.

## Four logic labels reclassified as allocation failures

The four `projection` and `signed SAT SUB1/SUB2` failures in the first full-sweep
progress snapshot are theorem-storage allocation failures. They do not supply
evidence of four additional proof-construction bugs. This diagnosis covers
these four cases only; the full sweep was still active at diagnosis time.

| NEC `large/getoption_directories` case | Repeated producer message | Observed allocation result |
| --- | --- | --- |
| `prp-6-48` | `signed SAT SUB2` | `ENOMEM`, kernel theorem-array growth |
| `prp-12-48` | `projection` | `ENOMEM`, kernel theorem-array growth |
| `prp-13-48` | `projection` | `ENOMEM`, kernel theorem-array growth |
| `prp-7-48` | `signed SAT SUB1` | `ENOMEM`, kernel theorem-array growth |

The {umdiagnosticsource}`allocation observer <scripts/um_allocation_probe.c>`
wraps `reallocarray` at link time, delegates the call unchanged, logs failures,
and restores `errno`. It records the requested element count and size,
`get_thm_limit()`, `RLIMIT_AS`, a caller address and `/proc/self/status`.
It changes no uM kernel, axiom or tracked checker source. A separate checkout
at `35d18f0` prevents interference with the ongoing sweep. The
{umdiagnosticsource}`diagnostic build wrapper <scripts/slurm_build_um_allocation_probe.sbatch>`
builds that executable in SLURM job 473740.

Before replay, the
{umdiagnosticsource}`capture adapter <scripts/capture_um_logic_inputs.py>`
regenerates the four complete native streams with qualified Primo `0b00c309`.
All four mapped certificate hashes match their original failing runs exactly;
only the established version-3 to version-2 envelope mapping enters that hash.
The complete originals are retained gzipped. A separate diagnostic copy omits
only the duplicated CNF body. The
[pinned uM certificate parser](https://git.olsak.net/mirek/Micromath/src/commit/4363cf2a8501bbaab3e2e48f303b7bc019b245f9/smt/lra-encoding.c#L60)
ignores that duplicate, and the saved original challenge remains unchanged.
The signature and integer witnesses are retained. This copy is a uM input
adapter, not a standalone native certificate of the omitted CNF.
The independent integer checker validates all 416 conflict witnesses and
3,647 named premises. This is witness validation, not a new propositional
SAT check or a complete kernel verification.

The {umdiagnosticsource}`producer probes <scripts/slurm_probe_um_logic.sbatch>`
replay those copies against the saved challenges on SLURM array 473750.
Each original message repeats immediately after a failed `reallocarray` with
`errno=12` (`ENOMEM`). Caller addresses resolve to
[`_set_thm`, `kernel.c:33`](https://git.olsak.net/mirek/Micromath/src/commit/4363cf2a8501bbaab3e2e48f303b7bc019b245f9/kernel.c#L28).
The theorem array attempts to grow from about 16.15 million slots to 24.23 million,
32 bytes per slot: roughly 493 MiB to 739 MiB. The requested additional
246 MiB exceeds the remaining address space in every case. Recorded virtual
sizes are 4.81–4.91 GiB against the unchanged 5 GiB limit; resident sizes are
reported separately in the receipts. These measurements do not sum concurrent
process memory or report a successful allocation.

The
[projection and substitution rules](https://git.olsak.net/mirek/Micromath/src/commit/4363cf2a8501bbaab3e2e48f303b7bc019b245f9/kernel.c#L71)
propagate theorem-storage failure as `false`. For substitution, reaching that
allocation also means the kernel's premise-shape conditions passed. The
[`theory_require` helper](https://git.olsak.net/mirek/Micromath/src/commit/4363cf2a8501bbaab3e2e48f303b7bc019b245f9/prover/core/theory.c#L113)
then prints `Logic failure` for the failed Boolean result. The proposed author
fix is to distinguish resource failure from an inapplicable inference in this
error path, preserving both rejection conditions. Reducing theorem-storage
memory is separate work; this diagnostic instrumentation does not fix the
5 GiB exhaustion or alter validation.

Empty-file probes in array 473741 stop at parser rejection and are excluded
from the allocation diagnosis. The real capture/validation array is 473745.
All producer-only probes discard proof stdout and add **zero verified proofs**.
The [diagnosis ledger](../coverage/um-logic-allocation-20261126.json) and
{download}`sanitized receipts <../../benchmarks/checker-regressions/um-logic-allocation-20261126/results-metadata.tar.gz>`
retain original messages, exact-input fingerprints, integer-check counts,
allocator traces, caller locations, measured workflow source and terminal
scheduler accounting. The original 736-completed snapshot therefore has a
reviewed classification of 530 verified, 174 uM allocation failures and 32
native failures/incomplete exports. Its raw historical message labels remain
available; this is a classification correction, not additional coverage or a
completed full-sweep result.

The subsequent [standard memory profiles](um-memory-profile-20261127.md)
attribute the retained heap of one of these cases and identify compact LRAT
records as the first proposed memory target. They add no verified proofs.
