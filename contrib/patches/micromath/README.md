# uM changes for Mirek

The [v54 source identifier queue](uf-typed-v54/README.md) checks reserved words and theory names in the UF and arithmetic readers. It includes v53.

The [v51 native Alethe queue](uf-typed-v51/README.md) indexes written Boolean gates in the source prover and includes v50.

The [v50 native Alethe queue](uf-typed-v50/README.md) adds C completion and replay for original QF_UF proofs and shares the Alethe lexer with QF_LRA. It includes the v49 builder.

The [v49 typed QF_UF queue](uf-typed-v49/README.md) reads validated query status directly from the shared parser. Use the matching Primo revision listed in the queue.

The [v48 typed QF_UF queue](uf-typed-v48/README.md) adds an optional original-source challenge builder using Primo’s standalone C reader. The previous challenge and proof readers remain available.

The [QF_LRA responsibility ledger](QF_LRA-ledger.md) records the source-proof changes for Mirek, their qualification, and the alternatives that place work in Primo. The [v25 queue](alethe-proof-definitions-v25/README.md) adds inline proof-local definitions to the Alethe reader. The [v24 queue](native-real-definitions-v24/README.md) contains the original-CNF Real ITE experiment and its independently recoverable history. The [v26 queue](alethe-original-units-v26/README.md) connects assumptions to original assertions and closes the three-line example. The [v27 queue](alethe-default-replay-v27/README.md) replays the 604-byte default file against the same challenge. The [v28 queue](alethe-cached-rationals-v28/README.md) caches the proof equations for rational spellings and their enclosing formulas. The [v29 queue](alethe-weighted-clauses-v29/README.md) checks named clauses with supplied inequality and equality weights. The [v30 queue](alethe-resolution-v30/README.md) reuses signed LRAT for named resolution chains. The [v31 queue](alethe-boolean-v31/README.md) records the focused constant and disjunction fixtures. The [v32 queue](alethe-guarded-v32/README.md) covers scoped gate and equality inferences and closed 320 of 395 frozen proofs. The [v33 queue](alethe-complete-v33/README.md) closes all 395, including conditional Real equalities and signed constant residuals. The [v34 queue](alethe-demand-v34/README.md) prepares theorem schemas on demand for whole Alethe replay.

The [v35 source reader](smtlib-source-reader-v35/README.md) builds challenges for original SMT-LIB definitions and lexical scopes. The [v36 named-resolution queue](named-resolution-v36/README.md) groups eligible multi-premise resolution steps in the elaborator and retains the v35 standalone kernel and challenge builder for qualification.

The [v37 resolution queue](written-resolution-v37/README.md) preserves distinct written pivot identities through resolution even when the uM encoding merges their symbols.

The [v38 arithmetic queue](arithmetic-sharing-v38/README.md) shares exact rational products across clauses within one calculator. It includes a bounded normalization probe and separates replay from proof finalization.

The [v39 linear sharing experiment](linear-sharing-v39/README.md) tests reuse of normalized arithmetic trees and minimum-variable extraction independently on `miplib/vpm2-10`. Both tables are opt-in.

The measured memory baseline is [go-growth-v8](go-growth-v8/README.md),
uM commit `f7d01659`, with the 256-slot growth crossover. The full upstream
sweep verified 3,434 of 3,739 checker-eligible inputs. Targeted v8 replays
verified eight additional QF_LIA cases, bringing cumulative coverage to
3,442 of 3,739. [Full sweep and replay evidence](../../../docs/evidence/checker-upstream-full-20261130.md)

The [Alethe LIA v10 queue](alethe-lia-v10/README.md) extends that baseline
with checked integer theory proofs. Its [qualification record](../../../docs/evidence/alethe-lia-baseline.json)
covers five paired kernel replays and a separate 1,000-input fuzz gate.

Primo is maintained on the owner's GitHub fork. uM is maintained separately on
Mirek's server. These versioned patch queues preserve our proposed uM changes
and provide a handoff that does not require a pull request or access to that
server.

Upstream incorporated the cumulative handoff on 30 November in `d5bbcde`,
followed by further changes through `e43fd81`. The
[integration record](upstream-status.json) separates source incorporation from
the new revision's qualification. The prepared memory series is no longer a
pending patch to apply on that upstream revision.

The preserved queue is [prover-memory-v1](prover-memory-v1/README.md). Its
[manifest](prover-memory-v1/manifest.json) records the upstream base, exact
candidate and measured revisions, dependency order, evidence and checksums.
The older dated patches under `benchmarks/checker-regressions` remain historical
experiment records; this directory is the consolidated author handoff.

For one attachment and one patch, use the
[29 November cumulative delivery](hand-offs/20261129-prover-memory/README.md).
It includes the previous unmerged patch and all follow-up changes against the
same pinned base. The original six-commit queue remains intact for recovery
and provenance.

Keep active uM work in `contrib/src/micromath-primo-memory`. That ignored
checkout is convenient working storage. The committed queue and the pushed
Primo branch are its backup. No required change should exist only in `/tmp`
or only in an ignored checkout.

For a new code revision or base, prepare a new queue version rather than
replacing an older measured payload:

1. Commit uM changes on a named local branch. Record the upstream base and
   distinguish the measured revision from any later documentation-only commit.
2. Export all pending commits in dependency order with `git format-patch` and
   record their names in `series`. Export the named branch with `git bundle
   create`, declaring the upstream base as an exclusion if using a small
   incremental bundle. Record that prerequisite in the manifest.
3. Preserve a standalone Git recovery archive containing the base source and
   pending commits. A shallow boundary at the pinned base is sufficient;
   preserve that boundary file and all reachable objects. Avoid filesystem
   alternates or links to an ephemeral checkout.
4. Extract the recovery archive into a fresh location, run `git fsck --full`,
   clone it, and compare the recovered commit and tree with the recorded tip.
   Verify the bundle in that recovered repository. Apply the numbered patches
   separately from the base and compare the resulting tree; `git am` may assign
   different commit IDs because of committer timestamps.
5. Record checksums, evidence references, tested limits and the actual handoff
   state. Commit and push the queue on the Primo working branch. Check the
   pushed branch before reporting a remote backup.

Before refreshing a queue against a newer upstream base, inspect what Mirek
has integrated and preserve the old evidence. Rebasing changes commit identities;
do not relabel old benchmark receipts as measurements of the new commits.
Sending a package and upstream acceptance are separate events: preparing or
pushing a queue to Primo does not mean Mirek received or merged it.

The [SAT text reader diagnostic](reader-oom-v1/README.md) is a separate
single-patch queue against e43fd81.

The [combined producer diagnostic queue](producer-oom-v2/README.md) includes
the reader patch followed by the theorem-array allocation diagnostic.

The [replay reclamation queue](replay-reclamation-v3/README.md) includes both
diagnostics and adds streamed LRAT deletions with pin-aware header release.

The [definition index queue](definition-index-v4/README.md) adds patch 0004
to v3. The [theorem array retry queue](array-retry-v5/README.md) includes
both changes. Each directory preserves the exact measured revision.

The [slot growth queue](slot-growth-v6/README.md) adds patch 0006 to reduce
the geometric reserve of the four large theorem-slot bookkeeping arrays.

The [scaled smooth growth](smooth-growth-v7/README.md) and
[256-slot smooth growth](go-growth-v8/README.md) queues preserve the two
measured alternatives to v6.

The [v12 Alethe queue](alethe-real-uf-v12/README.md) adds real arithmetic
and object equality proofs to the v10 integer reader.

The [v13 source-prefix queue](source-prefix-v13/README.md) checks signed
QF_LRA clauses and Boolean preprocessing contradictions against the original
source challenge.

The [v14 mixed-prefix queue](source-prefix-v14/README.md) connects retained
Alethe Real theory clauses to original-source LRAT replay.

The [v15 source preprocessing queue](source-prefix-v15/README.md) checks
equality substitutions, affine normalization, early contradictions and scoped
Real conditional definitions against the original QF_LRA challenge.

## Accounting for the downstream source-proof changes

The local v17 path inventory (`_external/source-prefix-v17/inventory.tsv`) records the exact
files and Git blobs touched by every patch since upstream base `e43fd81`.
Each numbered patch in the local ordered series
contains its commit identity and diff.

| Patches | What changed in uM |
|---|---|
| 0001–0008 | SAT-text and theorem-array allocation diagnostics, replay reclamation, definition indexing and slot-array growth. The kernel allocation changes are in 0002 and 0005. |
| 0009–0013 | Scoped Alethe integer, Real and object-equality checks, declaration validation, and prepared assertion references. |
| 0014–0016 | Original-source SAT input proofs, retained arithmetic clauses, equality transport, Boolean and affine normalization, and typed Real conditional definitions. |
| [0017](source-prefix-v16/README.md) | Proves a common order consequence by splitting a source disjunction. Includes the six-file delta from v15 and an inventory anchored at that measurement. |
| 0018 (local v17 queue) | Proves both order directions by cases and uses the resulting equality to rewrite a different assertion. The local queue contains the four-file delta from v16. |

To compare any two preserved revisions, restore the latest queue and run
`git diff OLDER NEWER` in the recovered uM checkout. The inventory can be
regenerated with the command in the queue guide.
