# uM coverage retry, 30 November

This experiment compares Mirek's upstream `e43fd81` with our previously measured
patched checker `05cda86`. It replays saved arithmetic inputs at the same
5 GiB per-process address limit. Primo is not rerun. The paired allocation
replays and six slow controls are still running; this page records the method
and the completed earlier sweep that defines the selection.

## Completed earlier sweep

The 26 November full sweep, job **473646**, has finished all 3,849 cases and
all 64 workers. Its checker is `35d18f0`, before our later storage changes.
These are historical results, not a full sweep of the new upstream checker.

| Logic | Independently verified | uM failure | Native incomplete | Native error | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| QF_LRA | 605 | 0 | 0 | 0 | 605 |
| QF_LIA | 2,789 | 345 | 97 | 13 | 3,244 |
| Total | 3,394 | 345 | 97 | 13 | 3,849 |

Every saved-pair replay succeeded: **3,309/3,309**. The remaining 540 cases
required a fresh native stream; 85 verified, 345 failed in uM and 110 stopped
in native export. The 345 uM failures are all NEC software benchmarks.
Their receipts contain 105 challenge-construction failures and 240 failures
after successful challenge construction: 158 transport `BrokenPipeError`
workflow failures and 82 `process_error` pipeline failures. A wrapper status
such as `workflow_error` is not itself a native failure: stage receipts and
diagnostics determine the attribution.

The [historical ledger](../coverage/checker-full-20261126.json) now retains both
the original progress snapshots and a terminal audit. Its
{download}`final case index <../../benchmarks/checker-regressions/checker-full-20261126/final-audit-20261130.tar.gz>`
contains classifications, input identities, measured stages and the collection
script. It contains no giant proof or CNF payloads. The earlier sweep verified
the exported CNF, not the implication from the original SMT-LIB formula.

## Which failures can be replayed without rerunning Primo?

Only 43 of the 345 cases have a complete original native certificate with a
recorded hash. Four already passed the
[upstream qualification](um-upstream-20261130.md#focused-qualification), leaving
**39** new paired cases. Their original CNF conversions had timed out, so those
partial files must not be reused. Four have separately completed saved CNFs;
the other 35 need a new conversion of the intact certificate into a full CNF
statement. This conversion is token streaming and invokes no solver.

The {umcoveragesource}`preparation helper <scripts/prepare_um_retry_selection.py>`
checks native sizes and hashes before deriving any missing statement with
{umcoveragesource}`convert_certificate <scripts/certificate_cnf_statement.py#L148>`.
That converter checks the
complete certificate envelope and balanced conflict syntax, writes through an
exclusive output file, and removes handled incomplete output. It does not
validate the arithmetic witness. Preparation is limited to one derived
statement per output prefix; the CLI prepares one case per SLURM task. The
helper copies metadata rather than mutating the source selection, confines
paths to the saved-artifact root and pins the completed CNF hash.

Preparation array **479046** completed all 39 cases. The
{download}`draft selection <../../benchmarks/checker-regressions/um-coverage-20261130/allocation-draft.json>`
records which statements needed conversion; the
{download}`ready selection <../../benchmarks/checker-regressions/um-coverage-20261130/allocation-ready.json>`
contains both hashes. The fresh baseline array **479094** runs all 39. Upstream
pilot **479042** supplies four results and array **479095** the remaining 35.
The pilot's actual statement hashes must match the ready selection before its
results are combined. The historical fallback exporter and the saved original
exporter differ, so gains against the old full sweep alone cannot be attributed
to the newest uM changes. The fresh pair isolates the checker version on the
same saved certificate, CNF and SAT backend.

A further **63** failures have a complete saved CNF and recorded zero
reconstructed theory lemmas. They have no complete saved native certificate.
For these, an explicit
{download}`empty theory envelope <../../benchmarks/checker-regressions/um-coverage-20261130/zero-theory.sexp>`
supplies the required certificate sections. This is an input adapter, not a
standalone native certificate: the saved external CNF is authoritative. The
[uM integer parser](https://git.olsak.net/mirek/Micromath/src/commit/e43fd815e257b2405b234774fa4fa02ae89c8d3d/smt/lia-certificate.c#L165)
requires the section names, accepts an empty conflict list and ignores the
duplicated CNF body. With no conflict terms, it needs no signature declarations
from the envelope. The existing
{umcoveragesource}`certificate transport <scripts/stream_arithmetic_certificate.py#L60>`
rewrites the native version-3 tag to version 2, as required by this uM parser.
The recorded lemma count is only a selection hint. A result
counts as verified only when the ordinary producer and independent kernel
successfully prove the saved CNF. If theory witnesses are actually needed,
a failed replay cannot establish a checker bug. Pilot **479091** runs two
cases; array **479128** tries the other 61. These 63 do not overlap the 43 saved
certificate cases.

The other **239** historical uM failures lack replayable theory inputs under
these two methods. This task leaves them untested rather than rerunning Primo.
The 110 historical native failures are also outside this checker-only retry.

## Slow controls and interpretation

The {download}`six-control selection <../../benchmarks/checker-regressions/um-coverage-20261130/slow.json>`
uses successful historical cases from MIPLIB, blending, CIRC multipliers,
Calypto, incremental scheduling and LassoRanker. Their previous producer times
range from roughly 70 to 832 seconds. Array **479047** runs one trial of each
checker on each saved pair, alternating which version goes first by case.

The {umcoveragesource}`paired wrapper <scripts/slurm_compare_um_sharing.sbatch>`
now accepts a selection, repetition count, candidate label and output prefix;
its previous four-case, three-repeat defaults remain unchanged. The
{umcoveragesource}`summary script <scripts/summarize_um_efficiency.py>`
can require an explicit case/repetition matrix and record unequal proof-step
counts when requested. It still rejects missing, duplicate, unverified or
input-mismatched receipts. Its default continues to require identical proof
work. A single trial supports a descriptive comparison, not a general speedup
claim. Unequal proof counts are reported as changed work, not allocator speed.

## Reproduction and resource policy

The {umcoveragesource}`selected-replay wrapper <scripts/slurm_replay_um_selection.sbatch>`
uses the existing strict
{umcoveragesource}`replay input validator <scripts/replay_checker_update.py#L26>`:
it verifies the clean checker revision, qualified executable hashes and
SAT-backend hash. Ready certificate/CNF pairs have expected hashes checked
before replay. The zero-theory cohort's historical CNFs have recorded sizes
but no expected hash; the worker checks size and captures their current digest
in each receipt. This is weaker provenance than historical hash anchoring.
It streams `prove-lra`/`prove-lia --raw` output to `check-solution`.
Both exit codes must be zero, `challenge proven` must appear and
`Inconsistency proven!` must not appear. Challenge-only or load-only probes do
not count. The empty-theory trials use the full proof path, not those probes.

Every replay requests two CPUs and 5 GiB of SLURM memory, with **5 GiB of virtual
address space per child process**. This is not a strict aggregate 5 GiB cap on
the producer/kernel pipe. There are no added stage deadlines, file-size caps,
Yices calls or native solver runs. Job allocation remains subject to scheduler
policy. Arrays use at most 16 concurrent tasks each. Preparations also run on
SLURM, without imposing the old CNF-conversion deadline.

Private SSH routes and installation paths are supplied outside version control.
The prepared manifests and pinned build receipts are the replay inputs. Build
**474042** qualifies `05cda86`; build **479030** qualifies upstream `e43fd81`.
The existing [release, sanitizer and generated-CNF gates](um-upstream-20261130.md)
qualify the unchanged upstream binaries. No native C++ or uM implementation is
changed by this experiment. SAT-model validation is inapplicable to this
historical UNSAT cohort; source-to-CNF correctness remains outside the check.

The [retry ledger](../coverage/um-coverage-20261130.json) records exact revisions,
commands, selections, limits, jobs and result state. Workflow regression job
**479146** checks saved-input preparation, comparison summarization and the
existing replay/build guards. Lint and batch syntax validation run locally;
solver and checker execution remains on SLURM.
