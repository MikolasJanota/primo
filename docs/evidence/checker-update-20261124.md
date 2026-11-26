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
verifies the complete exported-CNF refutation. No checker implementation
diagnosis is attempted.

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
