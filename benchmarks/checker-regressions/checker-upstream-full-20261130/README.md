# Full upstream uM regression sweep

See [the evidence page](../../../docs/evidence/checker-upstream-full-20261130.md)
and [ledger](../../../docs/coverage/checker-upstream-full-20261130.json).

- `additional-draft.json`: four intact native certificates needing complete CNF
  conversion; preparation runs on SLURM without solving again.
- `saved-pairs.json`: 43 fully pinned replacement pairs, supplementing the
  original 3,309 pairs in the historical inventory.
- `workspace-pairs.json`: 63 saved CNFs with the explicit empty-theory adapter;
  CNF hashes were captured in the completed focused retry.
- `selection/selection.json`: all 3,739 scheduled cases, with original inventory
  indices retained as `full_sweep_index`.
- `selection/fallback.json`: the 324 cases requiring native re-export.
- `selection/plan.json`: 64 deterministic worker assignments.
- `selection/excluded.json`: 110 historical native failures, outside this run.
- `selection/empty-replay.json`: disables historical-status skipping in the
  existing streaming CLI; every explicitly selected fallback must run.

The full selection partitions the earlier 3,849 cases into 3,739 scheduled and
110 excluded identities. Paths inside records are relative to one of the two
externally supplied artifact roots. Large native certificates, CNFs and
challenges remain on the cluster; frozen workflow and result receipts preserve
provenance. Array 479346 finished all 3,739 cases and 64 workers:
3,434 verified, 305 failed; 40 gains, no regressions against the earlier full sweep.

`results.csv` records every case and diagnostic; `results.json` summarizes
cohorts, recoveries and remaining failure classes. `terminal-metadata.tar.gz`
preserves all primary case receipts, raw kernel output, bounded log tails,
original stream receipts, completion/machine data, scheduler accounting and
the metadata-only `analysis.py` recipe. Extract that member to a temporary file
and run it from the repository root to reproduce both result files. The launch
archive remains an initial snapshot, not the final result.
