# uM prover fixes and memory changes

Prepared for Mirek; not sent by this workflow.

This six-commit series is based on upstream `4363cf2`. It contains the UART
shuffle-alias repair, the LRAT clause header/payload split, sparse theorem
free-list metadata, the allocator boundary regression, and the handle-only
shared-theorem index. The last commit corrects the design note. Kernel rules,
axioms and the independent checker are unchanged.

The handle-only index uses 8-byte cells instead of 40-byte body/handle cells.
All four targeted NEC cases now independently verify under a 5 GiB per-process
address limit, including the previous shared-table allocation failure. Its
four-control comparison against the prior combined candidate is effectively
neutral on average: 24 verified replays, geometric-mean ratio 0.99997.

The sparse-metadata change has a separate throughput tradeoff: it saved about
255 MiB of virtual address space and 24 MiB RSS at the matched NEC checkpoint,
but added 4.1–8.3% runtime over the clause-only variant on the selected controls.
The handle-only comparison does not claim to remove that earlier cost. The
clause split saved about 716 MiB RSS at that checkpoint with near-neutral
selected-control runtime.

The latest code passed SAT/filter/LRA/LIA/cache tests, ASan/UBSan, and 1,000
generated propositional-CNF cases with 2,000 kernel checks. Those generated
cases are not arithmetic fuzzing; arithmetic coverage comes from the suites and
saved real replays. This is targeted evidence, not a new full-corpus result.
The manifest links the full provenance and per-change evidence in Primo.

The bundle imports the exact tested history when the base is present. Numbered
email patches provide a separate review/application route. The recovery archive
also contains the base source and pending commits for offline restoration.
Please compare against any changes already integrated after the pinned base
before applying the complete series.
