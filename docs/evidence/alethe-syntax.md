# Checking the spelling of assumptions

A source assertion and a logically equivalent binary expansion can have different syntax. This chapter follows the original input through both checkers and records the fixed and generated tests for n-ary applications.

## Checking n-ary applications on the original files

For checked QF_LRA export, [`src/main.cpp`](https://github.com/MikolasJanota/primo/blob/3b12249c26c2dee34af8a8cae99408dc5b21a44a/src/main.cpp) opens the file in binary mode.
[`src/cli/checked_alethe.cpp`](https://github.com/MikolasJanota/primo/blob/3b12249c26c2dee34af8a8cae99408dc5b21a44a/src/cli/checked_alethe.cpp) takes a byte snapshot of the input stream.
Both source and prepared proof attempts go to Carcara against that
snapshot. The checker expands lets and definitions and allows Int/Real
subtyping. Publication requires exit zero and the single verdict `valid`.
The separate uM builder reads the original assertions and constructs the
challenge from their negated conjunction. Replay must identify each
assumption or prove the change of spelling. The kernel checks the
resulting challenge. Its verdict still depends on correct translation
from SMT-LIB to that challenge.

SLURM job 585133 compared source and proof hashes with the archived
manifests before checking, ran Carcara on the original paths, rebuilt
the uM challenges and checked the input hashes again. All 661 default
and 458 frozen records passed. These overlap in 185 source/proof pairs,
giving 934 pairs on 661 inputs. Every challenge matched a historical
digest for that source. The default triples match earlier kernel receipts.
The frozen proofs have separate v50 kernel results, including nine
retries. This audit reused those kernel results.
See the {download}`per-record audit <../evidence/data/alethe-original-audit.jsonl.gz>`.

The older UF diagnostic and oracle workflows had a different boundary.
[`uf_source_audit.py`](https://github.com/MikolasJanota/primo/blob/3b12249c26c2dee34af8a8cae99408dc5b21a44a/scripts/uf_source_audit.py) removed metadata and the final exit for legacy tools.
Carcara still read the original. [`uf_source_probe.py`](https://github.com/MikolasJanota/primo/blob/3b12249c26c2dee34af8a8cae99408dc5b21a44a/scripts/uf_source_probe.py) also tried dropping
unused sorts in a diagnostic. Such runs cannot establish that both readers
accept the original bytes. Native UF completion and replay use the original
path, as do Carcara and the independent challenge builder. Internally the
translator writes a private projection for Boolean replay after justifying
the changes in the proof. Checks of prepared fragments alone do not qualify
as original-file certificates.

Job 585381 counted applications with more than two operands in assertions
and definitions across 1,753 QF_LRA files. Among the operators surveyed,
632 files used wide `and`, 550 used wide `or` and 554 used wide `+`.
The groups overlap. Existing solver tests included ternary `<=` and
subtraction, but required rejection of a three-factor product.
They did not establish end-to-end proof coverage.

The [v52 test driver](https://github.com/MikolasJanota/primo/blob/5727035d9d940b75e5c35016fb333bd9f06c8126/scripts/qualification/source_prefix/check_nary.py)
pairs SAT and UNSAT at arities three and four. It checks original bytes
after each process. Job 585493 used Carcara 1.1.0 at `819f309` and the
v52 uM reader. Ordinary Primo and Z3 agreed on all 108 cases.

| Logic | SAT without proof | UNSAT accepted by both | UNSAT blocked at Carcara |
| --- | ---: | ---: | ---: |
| QF_LRA | 34 | 22 | 12 |
| QF_UF | 20 | 18 | 2 |

Both logics failed on wide `xor`. LRA also failed on all four ordered
relations and division. The isolated tests in jobs 584865 and 585379
show that this checker rejects `nary_elim` for those operators. The
division example also failed arithmetic checking without elimination.
LRA stops at checked export, before uM replay. Both UF exclusive-or
proofs passed uM alone. The v52 driver exited unsuccessfully on these
14 cases and kept the failure directories. Thirty mutations of proof
steps were rejected. See the {download}`case results <../evidence/data/nary-core.jsonl.gz>`
and record `2026-12-22-nary` in `docs/run-log.json`.

### Stock Carcara with standard assumption spellings

With Primo `d5381dce` and the v53 uM reader, all 14 failures above
are resolved on the **same 108 inputs**. Each input hash matches its
v52 record. Neither the Carcara executable nor the uM kernel changed.
The standard Carcara check used here allows equivalent spellings when
matching assumptions. This result does not cover its stricter
`--elaborated` mode.

| SLURM job | Logic | SAT without proof | UNSAT checked by Carcara and uM |
| --- | --- | ---: | ---: |
| 586056 fixed | QF_LRA | 34 | 34 |
| 586056 fixed | QF_UF | 20 | 20 |
| 586062 generated | QF_LRA | 510 | 490 |
| 586062 generated | QF_UF | 503 | 497 |

The {download}`v53 test driver <../../scripts/qualification/source_prefix/check_nary.py>`
uses arities three through eight for generated cases. It now includes
exclusive or and ordered comparisons and requires proof checking for
division too. This changes the sample relative to v52. All 66 generated
UNSAT division cases passed both checkers. In the fixed suite both
checkers rejected a wrong multiplier in each division proof. Job 586059
also checked three damaged assumptions, requiring Carcara to reject
each at the assumption step.

See the {download}`fixed cases <../evidence/data/stock-nary-matrix.jsonl.gz>`,
{download}`generated cases <../evidence/data/stock-nary-generated.jsonl.gz>`
and the [proof construction](../implementation/frontend.md#matching-the-standard-spelling-of-an-assumption).
The run record is `2026-12-22-stock-nary`.
