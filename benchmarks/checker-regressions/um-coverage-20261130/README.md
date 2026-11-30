# uM saved-input coverage retry

See [the evidence page](../../../docs/evidence/um-coverage-20261130.md) and
[the ledger](../../../docs/coverage/um-coverage-20261130.json).

- `pilot.json`: four complete saved pairs, retried before the full preparation.
- `allocation-draft.json`: 39 remaining saved native certificates; 35 require
  full CNF conversion. Original timed-out CNFs are audit references only.
- `allocation-ready.json`: all 39 completed pairs with both hashes pinned.
- `allocation-upstream.json`: the 35 cases outside the upstream pilot.
- `slow.json`: six successful application controls, one paired trial each.
- `zero-lemma.json`: 63 saved-CNF cases whose old native logs recorded zero
  reconstructed lemmas. These use the explicit empty-theory adapter rather
  than claiming a recovered native certificate.
- `zero-lemma-pilot.json`: the first two of those 63 cases.
- `zero-theory.sexp`: empty theory envelope for the saved external CNF. Only
  full independent proof acceptance can count as success.

Large certificates and CNFs remain on the cluster. Paths in selections are
relative to the artifact root supplied to the worker; the zero-theory cohort
uses the qualified workspace's result root, whereas native-certificate cases
use the original saved-artifact root. Do not substitute partial original CNFs
or restage an active frozen workflow directory.

`results.json` is the complete case index and paired-control summary.
`results-metadata.tar.gz` contains all 153 terminal replay receipts, stage logs,
frozen workflow/test sources, terminal scheduler accounting and `analysis.py`.
Run the extracted analysis recipe from the repository root to regenerate the
index using the recorded workflow. `launch-and-preparation.tar.gz` preserves
the initial preparation and regression evidence. Both archives omit proof/CNF
payloads and replace private installation roots with placeholders.
