# Native export memory diagnostics

`selection.json` freezes three historical `std::bad_alloc` failures, choosing
the fastest recorded failure from each NEC family, plus the single native
SAT-adapter API-state crash. It records original input hashes and paths within
the saved full-sweep snapshot. Selection uses historical failure duration only;
this is a diagnostic sample, not a representative speed benchmark.

[The native replay harness](../../../scripts/replay_native_export_failures.py) runs the baseline and candidate
sequentially for each input, under a 5 GiB virtual-address limit. Its
[SLURM wrapper](../../../scripts/slurm_native_export_memory.sbatch)
allocates 5 GiB for the whole task. Neither run has an external timeout
or file-size cap. Both use `--quiet --stats --export-cnf-reduction=core` and
write their native certificate to `/dev/null`. No checker is started.

An `exported` result requires a successful exit, exactly one `unsat` answer and
the final-write statistic. It establishes native export completion, not an
independently verified certificate: the output is discarded. The harness
retains stdout, stderr, Linux `wait4` per-child resource usage, binary hashes and per-variant
checkpoints so an interrupted pair does not hide the completed baseline.
It classifies a nonzero exit before accepting any printed answer.

See [the storage/diagnostics design](../../../docs/leads/cnf-export-memory.md)
for phase IDs, ownership and limitations. Qualification outcomes will be
recorded in `docs/run-log.json`; no results are asserted by this selection.

`remaining-selection.json` freezes all 43 other historical native allocation
failures. Their replay uses `--candidate-only`, retaining the historical
baseline metadata without running it again. The SLURM wrapper accepts
`PRIMO_NATIVE_SELECTION` for this manifest and `PRIMO_NATIVE_CANDIDATE_ONLY=1`;
submission overrides its default four-task array. This replay uses the same
qualified C++ binary and 5 GiB limits, writes no certificate file and starts no
checker. Its outcomes are separate from the four paired qualification cases.

[The allocation stack probe](../../../scripts/slurm_native_export_bad_alloc.sbatch)
selects original cases 3 and 488 (positions 18 and 19 in the frozen remaining
selection). It asks GDB to stop at `std::bad_alloc` before exception cleanup,
then records the stack and process status. The native child retains its 5 GiB
address-space limit; debugger and child share a 5 GiB SLURM allocation. These
instrumented runs diagnose allocation sites and are not benchmark timings.
