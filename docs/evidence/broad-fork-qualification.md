# Broad qualification of the parser fork

The small parser benchmark isolates optimization effects. This campaign checks
the accumulated fork against every regular SMT2 input in the six available
SMT-LIB 2025 non-incremental archives. It includes all 32,095 files and retains
the 159 inputs of at least 16 MiB excluded by the earlier sampler. Incremental
sessions remain a separate campaign.

## Sources and scope

The candidate is `5943c58f`. The primary baseline is its common ancestor with
upstream, `fcc274c2`; this isolates the fork's changes. Upstream has advanced to
`c4853e3e` with additional solver changes outside this measured delta. Pinned
Z3 and cvc5 provide fresh independent answer comparisons. The preparation helper
builds both native snapshots in SLURM and preserves them in separate workspaces.
No solver source changes are part of this evaluation workflow.

The corpus counts established by the archive inventory are:

| Logic | Inputs |
| --- | ---: |
| QF_UF | 7,503 |
| QF_LRA | 1,753 |
| QF_LIA | 13,306 |
| QF_UFLRA | 1,284 |
| QF_UFLIA | 659 |
| UF | 7,590 |

The {broadsource}`corpus driver <scripts/broad_smtlib_census.py>` verifies each compressed
archive's size and SHA-256 against the
{broadsource}`frozen 2025 catalog <benchmarks/parser-performance-2025.json>`. It writes only
regular SMT2 members beneath a fresh directory, checks archive paths, preserves
original bytes, and records each file's size, SHA-256 and status from leading
metadata/declaration commands. It stops before formula bodies; query structure
remains unclassified during staging and is checked by execution/replay. Metadata
scanning failures are recorded without dropping the input.
No size threshold filters this manifest. A deterministic path-hash ordering
spreads families across shards.

## Census and stopping conditions

The first pass runs each input once per profile with a 30-second limit and an
8 GiB address-space limit. It has no warm-up or repetitions; it establishes
coverage, decisive-answer agreement, solved counts, and PAR2 under a stated
budget. Small runtime differences are provisional. Significant changes are
selected for separate five-trial measurements after one warm-up.

The {broadsource}`census wrapper <scripts/slurm_broad_smtlib_census.sbatch>`
defaults to `--array=0-63%4`: 64 shards and at most four concurrent
jobs. This campaign expanded to nine concurrent jobs after tasks 0–3 began,
using the nine idle CPU nodes. Worker counts and per-process budgets were
unchanged. Both the original submission and scheduling updates are recorded in
the campaign artifact. A default submission is:

```bash
sbatch --array=0-63%4 scripts/slurm_broad_smtlib_census.sbatch
```

Each timing job
requests 16 CPUs and 160 GiB, running 16 sequential worker loops. Each worker
pins its child processes to one CPU; all profiles for an input use that CPU.
Profile order rotates deterministically. This concurrency serves the census;
it is recorded explicitly rather than being presented as isolated timing.
The existing {broadsource}`measurement supervisor <scripts/benchmark_parser.py>`
controls process groups, deadlines,
address-space limits, and native process timing.

Each completed profile row is flushed to JSONL immediately, including input
identity, arguments, CPU, exit status, stdout and stderr. The associated shard
metadata supplies binary identities and resource limits. A
nonzero exit after an answer never counts as successful. Unknown, unsupported,
resource exhaustion, timeout, protocol error, crash, and wrong-answer outcomes
remain distinct. Successful solving requires one decisive answer and successful
termination. Failed or incomplete results receive twice the limit in PAR2.

A candidate crash, protocol/type/parser error, wrong answer, missing answer, or
unexpected multiple-answer output creates a campaign stop record. Decisive
answer disagreement between profiles with successful decisive answers also
stops the campaign. Worker
loops check that shared record before starting another process. Infrastructure
exceptions stop further work as well. The first stop record is preserved for
triage; incomplete shards are not treated as a completed evaluation. Unsupported
features remain visible in the outcome counts.

## Independent correctness stage

The independent stage follows the census. The {broadsource}`census-to-replay bridge <scripts/broad_smtlib_replay.py>` verifies
complete shard coverage, projects candidate rows into `answers.csv`, and writes
`provenance.json` tied to the original census journals and metadata. The existing
{broadsource}`benchmark/replay adapter <scripts/benchmark_model_replay.py>` then consumes those preserved parent identities; timing
rows remain immutable. Regression tests qualify the projection; full-corpus replay remains pending.
Export job `479788` depends on the entire census array; model array `479789`
depends on that export. Model shards request one CPU and 16 GiB, with a
120-second solve/model budget and a 60-second timeout per Dolmen invocation;
additional input probes or fallback classification can extend total validation time.
Every successful candidate SAT input must be replayed with the same candidate
binary and original assertions, adding model production and internal model
checking. Dolmen acceptance is required separately from the timing pass.
Input/binary hashes, solver options, query identity and coverage must agree with
the parent rows. Unknown, timeout, unsupported checker input and incomplete
coverage remain explicit; none is counted as a model pass. Quantified UF may
need additional classification under the model checker's documented limits.

UNSAT answers are checked against declared status and decisive reference
answers. Model validation does not certify UNSAT. A disagreement or invalid model
blocks an acceptance claim until it is fixed or precisely triaged. Evaluation
work does not authorize an unrelated solver redesign.

The {broadreportsource}`reporting helper <scripts/summarize_broad_smtlib_census.py>`
and its {broadreportsource}`regressions <tests/python/test_broad_smtlib_summary.py>` check journal
coverage and identities, then group outcomes and PAR2 by profile, logic and
family. A solved row requires successful termination and exactly one decisive
answer. An incomplete snapshot requires an explicit triage flag; its PAR2
denominator includes only observed rows and cannot qualify the full corpus.
Reference comparisons use paired inputs; runtime ratios use successful pairs
where the answers agree and at least one run took a second, and remain
provisional. Opposite decisive answers are listed separately. Profile identities,
shard-metadata hashes and discarded fragment sizes are retained in the report.

## Qualification status

The native builds and fresh
{broadsource}`harness/version-policy/generated gates <scripts/slurm_broad_smtlib_preflight.sbatch>`
precede the census. The {broadsource}`staging wrapper <scripts/slurm_broad_smtlib_freeze.sbatch>`
runs archive decoding and inventory in SLURM. The {broadsource}`harness regressions <tests/python/test_broad_smtlib_census.py>` cover unsuccessful termination after SAT/UNSAT,
acknowledgements, error responses, wrong or multiple answers, preservation of the
first stop record, raw CR/LF bytes, and an input larger than 16 MiB.

The [campaign artifact](../../benchmarks/broad-fork-qualification-20261130.json)
and first entry in the [canonical run log](../run-log.json) record exact
source/tool identities, limits, jobs,
manifest/archive hashes, coverage and current status. Census array `479775` is running. The native builds (`479712`/`479713`),
1,000 version-policy cases and 3,000 generated QF_UF cases (`479743`),
and six harness tests plus the four-profile pilot (`479773`) passed.
The full freeze (`479764`) contains 13,957,078,014 bytes, no metadata-scan
errors, and manifest SHA-256
`b02f4047f4c905e9a79859853da1501726d5bd7a39a325be77db93e3aca0589d`.
Its completion-time script hash has the capture limitation documented in the
artifact; timing uses a separate immutable script from `734b7dc1`.

Results remain pending until all selected rows, reference comparisons and the separate SAT-model stage
are summarized. This page describes the procedure, not a completed corpus result.
