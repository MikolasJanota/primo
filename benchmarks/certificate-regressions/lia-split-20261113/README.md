# Integer split-cut reconstruction qualification

`selection.json` freezes 99 historical QF_LIA certificate-reconstruction failures
by corpus path and SHA256. These are unresolved inputs, not a representative
speed benchmark of the full solver. The qualification results, per-case counters
and remote artifact locations are in
[`docs/coverage/lia-split-elimination-20261113.json`](../../../docs/coverage/lia-split-elimination-20261113.json).

`example.smt2` and `example.sexp` are the first translated/rescaled regression
from `scripts/fuzz_lia_split_certificates.py`, seed `202611130`, case zero.
The 809-byte version-3 certificate uses six ordinary integer cuts to refute its
four premises. It contains no split assumption or new proof instruction.
The generated gate checked Z3 agreement, independent integer-cut replay and
propositional UNSAT with CaDiCaL. This example has not separately been checked
by Micromath; six real cases in the ledger have been kernel-verified.

Replay the arithmetic with:

```sh
python3 scripts/check_lia_certificate.py benchmarks/certificate-regressions/lia-split-20261113/example.sexp
```

This checks the certificate boundary; it does not prove the source-to-CNF
translation. See the
[design note](../../../docs/leads/lia-split-elimination.md) for the assumption
discharge rule and current search limits.
