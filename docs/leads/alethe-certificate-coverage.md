# Alethe proof development by topic

<span id="alethe-coverage-checklist-for-primo-certificates"></span>

For a first proof, start with [the running examples](../reference/certificate-production.md).
For an assessment of what passed, read [the results by logic](../reference/certificate-results.md).
This index preserves the section links from the original coverage checklist.
Each chapter identifies the revisions used in its experiments.

Read the chapters in order to follow how a theory lemma becomes a proof
of an original input. The first four chapters develop the proof rules.
The next four reconstruct the original Real assertions and check the
first 500 inputs. The remaining chapters follow the native exporter through
the full corpus, proof reuse and the treatment of source syntax.

When reproducing an older experiment, use its paired driver and producer
revisions. For example, `db0cc059` used `--export-alethe` for fragments.
The current command for those files is `--export-alethe-fragment`.
The December 9 prepared driver needed `--split-comparisons` to enable
branch comparisons. The subsequent Python publication driver requested
`--export-source-prefix` and derived those comparisons automatically.

## [From clauses to a refutation](../evidence/alethe-format.md)

- <span id="from-primo-to-the-um-kernel"></span>[From Primo to the uM kernel](../evidence/alethe-format.md#from-primo-to-the-um-kernel)
- <span id="what-must-cross-the-format-boundary"></span>[What must cross the format boundary?](../evidence/alethe-format.md#what-must-cross-the-format-boundary)
- <span id="optional-complete-alethe-output-from-lrat"></span>[Optional complete Alethe output from LRAT](../evidence/alethe-format.md#optional-complete-alethe-output-from-lrat)
- <span id="checked-boolean-example"></span>[Checked Boolean example](../evidence/alethe-format.md#checked-boolean-example)
- <span id="designing-for-source-preprocessing"></span>[Designing for source preprocessing](../evidence/alethe-format.md#designing-for-source-preprocessing)
- <span id="acceptance-checklist-for-an-exporter"></span>[Acceptance checklist for an exporter](../evidence/alethe-format.md#acceptance-checklist-for-an-exporter)
- <span id="sources-and-implementation-status"></span>[Sources and implementation status](../evidence/alethe-format.md#sources-and-implementation-status)

## [Arithmetic lemmas in Alethe](../evidence/alethe-arithmetic.md)

- <span id="experimental-integer-theory-export-and-replay"></span>[Experimental integer theory export and replay](../evidence/alethe-arithmetic.md#experimental-integer-theory-export-and-replay)
- <span id="paired-lia-replay"></span>[Paired LIA replay](../evidence/alethe-arithmetic.md#paired-lia-replay)
- <span id="generated-integer-split-atoms"></span>[Generated integer split atoms](../evidence/alethe-arithmetic.md#generated-integer-split-atoms)
- <span id="real-weighted-clauses"></span>[Real weighted clauses](../evidence/alethe-arithmetic.md#real-weighted-clauses)
- <span id="integrated-qualification"></span>[Integrated qualification](../evidence/alethe-arithmetic.md#integrated-qualification)

## [Equality proofs from the original assertions](../evidence/alethe-euf.md)

- <span id="ground-object-equalities"></span>[Ground object equalities](../evidence/alethe-euf.md#ground-object-equalities)
- <span id="prepared-euf-replay-without-a-version-1-file"></span>[Prepared EUF replay without a version-1 file](../evidence/alethe-euf.md#prepared-euf-replay-without-a-version-1-file)
- <span id="complete-alethe-for-a-prepared-euf-statement"></span>[Complete Alethe for a prepared EUF statement](../evidence/alethe-euf.md#complete-alethe-for-a-prepared-euf-statement)
- <span id="original-euf-assertions-with-conjunctions"></span>[Original EUF assertions with conjunctions](../evidence/alethe-euf.md#original-euf-assertions-with-conjunctions)
- <span id="boolean-gates-in-original-euf-assertions"></span>[Boolean gates in original EUF assertions](../evidence/alethe-euf.md#boolean-gates-in-original-euf-assertions)
- <span id="boolean-equality-and-constants-in-euf-source-proofs"></span>[Boolean equality and constants in EUF source proofs](../evidence/alethe-euf.md#boolean-equality-and-constants-in-euf-source-proofs)
- <span id="object-valued-conditionals-in-euf-source-proofs"></span>[Object-valued conditionals in EUF source proofs](../evidence/alethe-euf.md#object-valued-conditionals-in-euf-source-proofs)
- <span id="original-source-coverage-on-smt-lib-qf-uf-v45"></span>{ref}`Original-source coverage on SMT-LIB QF_UF (v45) <cert-original-source-coverage-on-smt-lib-qf-uf-v45>`
- <span id="shared-let-bindings-in-euf-source-proofs"></span>[Shared let bindings in EUF source proofs](../evidence/alethe-euf.md#shared-let-bindings-in-euf-source-proofs)
- <span id="unused-sort-declarations-in-euf-proofs"></span>[Unused sort declarations in EUF proofs](../evidence/alethe-euf.md#unused-sort-declarations-in-euf-proofs)
- <span id="reflexive-equalities-in-the-source-abstraction"></span>[Reflexive equalities in the source abstraction](../evidence/alethe-euf.md#reflexive-equalities-in-the-source-abstraction)
- <span id="original-euf-proofs-after-basic-or-auto-preprocessing"></span>[Original EUF proofs after Basic or Auto preprocessing](../evidence/alethe-euf.md#original-euf-proofs-after-basic-or-auto-preprocessing)
- <span id="conditional-equality-proofs-from-preprocessing"></span>[Conditional equality proofs from preprocessing](../evidence/alethe-euf.md#conditional-equality-proofs-from-preprocessing)
- <span id="historical-v12-fragment-checks"></span>[Historical v12 fragment checks](../evidence/alethe-euf.md#historical-v12-fragment-checks)

## [Discharging symmetry restrictions](../evidence/alethe-symmetry.md)

For the three forms accepted by the CLI, start with
[the implemented proof constructions](../reference/certificate-symmetry.md#which-writer-should-i-run).

- <span id="deferred-symmetry-breaking-experiment"></span>[How one refutation can cover both choices](../evidence/alethe-symmetry.md#how-one-refutation-can-cover-both-choices)
- <span id="matching-primo-s-value-restrictions"></span>{ref}`Matching Primo's value restrictions <cert-matching-primo-s-value-restrictions>`
- <span id="checking-a-single-two-value-exclusion"></span>[Checking a single two-value exclusion](../evidence/alethe-symmetry.md#checking-a-single-two-value-exclusion)
- <span id="producing-a-two-value-exclusion-proof"></span>[Producing a two-value exclusion proof](../evidence/alethe-symmetry.md#producing-a-two-value-exclusion-proof)
- <span id="lifting-the-restricted-sat-refutation"></span>[Lifting the restricted SAT refutation](../evidence/alethe-symmetry.md#lifting-the-restricted-sat-refutation)
- [Exchanging object constants in a conjunction](../evidence/alethe-symmetry.md#exchanging-object-constants-in-a-conjunction)

The [separate experiments](../evidence/alethe-symmetry.md#experiments-outside-the-command-line-exporter)
study proof sharing and checker behavior.

- <span id="reusing-lemmas-from-one-representative"></span>[Reusing lemmas from one representative](../evidence/alethe-symmetry.md#reusing-lemmas-from-one-representative)
- <span id="one-restricted-proof-for-a-transposition"></span>[One restricted proof for a transposition](../evidence/alethe-symmetry.md#one-restricted-proof-for-a-transposition)
- <span id="sharing-a-boolean-lemma-in-alethe"></span>[Sharing a Boolean lemma in Alethe](../evidence/alethe-symmetry.md#sharing-a-boolean-lemma-in-alethe)
- <span id="replaying-both-alethe-examples-in-um"></span>[Replaying both Alethe examples in uM](../evidence/alethe-symmetry.md#replaying-both-alethe-examples-in-um)
- <span id="nested-substitutions-of-object-values"></span>[Nested substitutions of object values](../evidence/alethe-symmetry.md#nested-substitutions-of-object-values)
- [Several terms sharing one domain](../evidence/alethe-symmetry.md#several-terms-sharing-one-domain)
- <span id="connections-to-certified-sat-symmetry-breaking"></span>[Connections to certified SAT symmetry breaking](../evidence/alethe-symmetry.md#connections-to-certified-sat-symmetry-breaking)

## [Which preprocessing steps need a proof?](../evidence/alethe-preprocessing.md)

- <span id="source-prefix-implementation-checklist"></span>[Source-prefix implementation checklist](../evidence/alethe-preprocessing.md#source-prefix-implementation-checklist)
- <span id="source-audit-of-qf-lra-preprocessing"></span>{ref}`Source audit of QF_LRA preprocessing <cert-source-audit-of-qf-lra-preprocessing>`
- <span id="structural-boolean-conditional-rules"></span>[Structural Boolean conditional rules](../evidence/alethe-preprocessing.md#structural-boolean-conditional-rules)
- <span id="one-sided-real-elimination-in-a-surviving-root"></span>[One-sided Real elimination in a surviving root](../evidence/alethe-preprocessing.md#one-sided-real-elimination-in-a-surviving-root)
- <span id="optional-interval-tightening-and-the-early-source-prefix"></span>[Optional interval tightening and the early source prefix](../evidence/alethe-preprocessing.md#optional-interval-tightening-and-the-early-source-prefix)
- <span id="original-qf-lra-reader-inventory"></span>{ref}`Original QF_LRA reader inventory <cert-original-qf-lra-reader-inventory>`
- <span id="source-reader-after-v35"></span>{ref}`Source reader after v35 <cert-source-reader-after-v35>`
- <span id="gaussian-row-and-substitution-inventory"></span>[Gaussian row and substitution inventory](../evidence/alethe-preprocessing.md#gaussian-row-and-substitution-inventory)
- <span id="preprocessing-in-the-public-native-alethe-exporter"></span>[Preprocessing in the public native Alethe exporter](../evidence/alethe-preprocessing.md#preprocessing-in-the-public-native-alethe-exporter)
- <span id="strategy-guards-for-the-native-auto-development-configuration"></span>[Strategy guards for the native Auto development configuration](../evidence/alethe-preprocessing.md#strategy-guards-for-the-native-auto-development-configuration)
- <span id="native-replay-implementation-checklist"></span>[Native replay implementation checklist](../evidence/alethe-preprocessing.md#native-replay-implementation-checklist)
- <span id="native-replay-of-selected-preprocessing-facts"></span>[Native replay of selected preprocessing facts](../evidence/alethe-preprocessing.md#native-replay-of-selected-preprocessing-facts)
- <span id="query-local-preprocessing-facts"></span>[Query-local preprocessing facts](../evidence/alethe-preprocessing.md#query-local-preprocessing-facts)

## [Reconstructing clauses from a source prefix](../evidence/alethe-prefix.md)

- <span id="replaying-a-source-prefix"></span>[Replaying a source prefix](../evidence/alethe-prefix.md#replaying-a-source-prefix)
- <span id="joining-a-real-theory-clause-to-the-source-prefix"></span>[Joining a Real theory clause to the source prefix](../evidence/alethe-prefix.md#joining-a-real-theory-clause-to-the-source-prefix)
- <span id="equality-substitution-under-qf-lra-preprocessing"></span>{ref}`Equality substitution under QF_LRA preprocessing <cert-equality-substitution-under-qf-lra-preprocessing>`
- <span id="boolean-definitions-real-conditionals-and-affine-comparisons"></span>[Boolean definitions, Real conditionals and affine comparisons](../evidence/alethe-prefix.md#boolean-definitions-real-conditionals-and-affine-comparisons)
- <span id="qualification-on-generated-and-real-inputs"></span>[Qualification on generated and real inputs](../evidence/alethe-prefix.md#qualification-on-generated-and-real-inputs)
- <span id="closing-the-gasburner-source-clauses"></span>[Closing the gasburner source clauses](../evidence/alethe-prefix.md#closing-the-gasburner-source-clauses)
- <span id="ground-comparisons-and-substitution-in-early-contradictions"></span>[Ground comparisons and substitution in early contradictions](../evidence/alethe-prefix.md#ground-comparisons-and-substitution-in-early-contradictions)
- <span id="reconstructing-early-contradictions-from-the-original-boolean-clauses"></span>[Reconstructing early contradictions from the original Boolean clauses](../evidence/alethe-prefix.md#reconstructing-early-contradictions-from-the-original-boolean-clauses)
- <span id="projecting-a-substitution-premise-from-an-original-conjunction"></span>[Projecting a substitution premise from an original conjunction](../evidence/alethe-prefix.md#projecting-a-substitution-premise-from-an-original-conjunction)
- <span id="several-solved-real-constants-in-one-comparison"></span>[Several solved Real constants in one comparison](../evidence/alethe-prefix.md#several-solved-real-constants-in-one-comparison)
- <span id="residual-clauses-on-the-original-challenge"></span>[Residual clauses on the original challenge](../evidence/alethe-prefix.md#residual-clauses-on-the-original-challenge)
- <span id="original-comparison-identities-in-a-theory-sidecar"></span>[Original comparison identities in a theory sidecar](../evidence/alethe-prefix.md#original-comparison-identities-in-a-theory-sidecar)

## [Closing the first 500 Real inputs](../evidence/alethe-frozen.md)

- <span id="earlier-v24-default-result-and-open-obligations"></span>[Earlier v24 default result and open obligations](../evidence/alethe-frozen.md#earlier-v24-default-result-and-open-obligations)
- <span id="reproducing-all-315-proofs-on-one-build"></span>[Reproducing all 315 proofs on one build](../evidence/alethe-frozen.md#reproducing-all-315-proofs-on-one-build)
- <span id="seeking-missing-arithmetic-conflicts-in-the-smallest-original-inputs"></span>[Seeking missing arithmetic conflicts in the smallest original inputs](../evidence/alethe-frozen.md#seeking-missing-arithmetic-conflicts-in-the-smallest-original-inputs)
- <span id="guided-search-on-the-original-boolean-clauses"></span>[Guided search on the original Boolean clauses](../evidence/alethe-frozen.md#guided-search-on-the-original-boolean-clauses)
- <span id="qualification-of-all-500-frozen-original-inputs"></span>[Qualification of all 500 frozen original inputs](../evidence/alethe-frozen.md#qualification-of-all-500-frozen-original-inputs)
- <span id="nested-conditionals-and-equality-by-cases"></span>[Nested conditionals and equality by cases](../evidence/alethe-frozen.md#nested-conditionals-and-equality-by-cases)
- <span id="automatic-completion-on-frozen-originals"></span>[Automatic completion on frozen originals](../evidence/alethe-frozen.md#automatic-completion-on-frozen-originals)
- <span id="how-the-adapter-constructs-a-proof"></span>[How the adapter constructs a proof](../evidence/alethe-frozen.md#how-the-adapter-constructs-a-proof)
- <span id="one-missing-arithmetic-implication-in-the-gasburner-benchmark"></span>[One missing arithmetic implication in the gasburner benchmark](../evidence/alethe-frozen.md#one-missing-arithmetic-implication-in-the-gasburner-benchmark)
- <span id="replay-of-prepared-clauses-from-original-assertions"></span>[Replay of prepared clauses from original assertions](../evidence/alethe-frozen.md#replay-of-prepared-clauses-from-original-assertions)
- <span id="recheck-of-all-113-previously-open-originals"></span>[Recheck of all 113 previously open originals](../evidence/alethe-frozen.md#recheck-of-all-113-previously-open-originals)
- <span id="prepared-proofs-with-v3-real-definitions"></span>[Prepared proofs with v3 Real definitions](../evidence/alethe-frozen.md#prepared-proofs-with-v3-real-definitions)
- <span id="comparing-arithmetic-terms-that-contain-real-conditionals"></span>[Comparing arithmetic terms that contain Real conditionals](../evidence/alethe-frozen.md#comparing-arithmetic-terms-that-contain-real-conditionals)
- <span id="complete-alethe-proofs-on-15-frozen-originals"></span>[Complete Alethe proofs on 15 frozen originals](../evidence/alethe-frozen.md#complete-alethe-proofs-on-15-frozen-originals)
- <span id="independent-alethe-checking-on-frozen-inputs"></span>[Independent Alethe checking on frozen inputs](../evidence/alethe-frozen.md#independent-alethe-checking-on-frozen-inputs)
- <span id="binding-the-generated-real-ite-names"></span>[Binding the generated Real ITE names](../evidence/alethe-frozen.md#binding-the-generated-real-ite-names)

## [Replaying complete Real proofs in the kernel](../evidence/alethe-replay.md)

- <span id="default-cli-on-the-frozen-originals"></span>[Default CLI on the frozen originals](../evidence/alethe-replay.md#default-cli-on-the-frozen-originals)
- <span id="producer-contract-for-the-um-definition-reader"></span>[Producer contract for the uM definition reader](../evidence/alethe-replay.md#producer-contract-for-the-um-definition-reader)
- <span id="replaying-a-complete-alethe-body-against-the-original-challenge"></span>[Replaying a complete Alethe body against the original challenge](../evidence/alethe-replay.md#replaying-a-complete-alethe-body-against-the-original-challenge)
- <span id="default-file-replay-and-the-first-remaining-obligation"></span>[Default-file replay and the first remaining obligation](../evidence/alethe-replay.md#default-file-replay-and-the-first-remaining-obligation)
- <span id="caching-rational-spelling-justifications"></span>[Caching rational spelling justifications](../evidence/alethe-replay.md#caching-rational-spelling-justifications)
- <span id="named-weighted-arithmetic-clauses"></span>[Named weighted arithmetic clauses](../evidence/alethe-replay.md#named-weighted-arithmetic-clauses)
- <span id="replaying-named-resolution-with-the-sat-checker"></span>[Replaying named resolution with the SAT checker](../evidence/alethe-replay.md#replaying-named-resolution-with-the-sat-checker)
- <span id="written-shapes-in-the-default-qf-lra-corpus"></span>{ref}`Written shapes in the default QF_LRA corpus <cert-written-shapes-in-the-default-qf-lra-corpus>`
- <span id="scoped-boolean-and-equality-inferences"></span>[Scoped Boolean and equality inferences](../evidence/alethe-replay.md#scoped-boolean-and-equality-inferences)
- <span id="complete-default-qf-lra-kernel-replay"></span>{ref}`Complete default QF_LRA kernel replay <frozen-real-kernel>`
- <span id="redundant-work-in-the-default-alethe-proofs"></span>[Redundant work in the default Alethe proofs](../evidence/alethe-replay.md#redundant-work-in-the-default-alethe-proofs)
- <span id="implementation-work-following-the-efficiency-review"></span>[Implementation work following the efficiency review](../evidence/alethe-replay.md#implementation-work-following-the-efficiency-review)
- <span id="qualification-of-the-smaller-proofs"></span>{ref}`Qualification of the smaller proofs <cert-qualification-of-the-smaller-proofs>`

## [Moving Real proof production into Primo](../evidence/alethe-native.md)

- <span id="second-batch-of-500-original-inputs"></span>[Second batch of 500 original inputs](../evidence/alethe-native.md#second-batch-of-500-original-inputs)
- <span id="core-reduction-before-arithmetic-reconstruction"></span>[Core reduction before arithmetic reconstruction](../evidence/alethe-native.md#core-reduction-before-arithmetic-reconstruction)
- <span id="independent-model-and-kernel-checks-for-the-original-batch-run"></span>[Independent model and kernel checks for the original batch run](../evidence/alethe-native.md#independent-model-and-kernel-checks-for-the-original-batch-run)
- <span id="reusing-the-native-smt-lib-parse-in-checked-proof-export"></span>[Reusing the native SMT-LIB parse in checked proof export](../evidence/alethe-native.md#reusing-the-native-smt-lib-parse-in-checked-proof-export)
- <span id="native-construction-port"></span>[Native construction port](../evidence/alethe-native.md#native-construction-port)
- <span id="remaining-753-original-inputs"></span>[Remaining 753 original inputs](../evidence/alethe-native.md#remaining-753-original-inputs)

## [Checking Auto preprocessing on the full Real corpus](../evidence/alethe-auto.md)

- <span id="replaying-multi-premise-resolution-on-the-frozen-qf-lra-cohort"></span>{ref}`Replaying multi-premise resolution on the frozen QF_LRA cohort <native-auto-frozen-replay>`
- <span id="written-pivots-and-translated-clauses"></span>[Written pivots and translated clauses](../evidence/alethe-auto.md#written-pivots-and-translated-clauses)
- <span id="full-qf-lra-evaluation-with-auto-preprocessing"></span>{ref}`Full QF_LRA evaluation with Auto preprocessing <cert-full-qf-lra-evaluation-with-auto-preprocessing>`
- <span id="three-satisfiable-local-proof-obligations"></span>[Three satisfiable local proof obligations](../evidence/alethe-auto.md#three-satisfiable-local-proof-obligations)
- <span id="selecting-source-assertions-after-the-compact-term-limit"></span>[Selecting source assertions after the compact term limit](../evidence/alethe-auto.md#selecting-source-assertions-after-the-compact-term-limit)
- <span id="lassoranker-term-limit-qualification-december-18"></span>[LassoRanker term-limit qualification, December 18](../evidence/alethe-auto.md#lassoranker-term-limit-qualification-december-18)
- <span id="arithmetic-witness-reconstruction-on-vpm2-10-december-18"></span>[Arithmetic witness reconstruction on vpm2-10, December 18](../evidence/alethe-auto.md#arithmetic-witness-reconstruction-on-vpm2-10-december-18)
- <span id="why-the-nine-blending-proofs-time-out-during-elaboration"></span>[Why the nine blending proofs time out during elaboration](../evidence/alethe-auto.md#why-the-nine-blending-proofs-time-out-during-elaboration)
- <span id="qualification-of-adjacent-witness-reuse"></span>[Qualification of adjacent witness reuse](../evidence/alethe-auto.md#qualification-of-adjacent-witness-reuse)

## [Sharing arithmetic work in uM](../evidence/alethe-elaboration.md)

- <span id="sharing-arithmetic-proofs-during-elaboration"></span>[Sharing arithmetic proofs during elaboration](../evidence/alethe-elaboration.md#sharing-arithmetic-proofs-during-elaboration)
- <span id="results-at-the-600-second-limit"></span>[Results at the 600-second limit](../evidence/alethe-elaboration.md#results-at-the-600-second-limit)
- <span id="exact-products-in-downstream-um-v38"></span>[Exact products in downstream uM v38](../evidence/alethe-elaboration.md#exact-products-in-downstream-um-v38)
- <span id="which-theorems-survive-a-clause"></span>[Which theorems survive a clause](../evidence/alethe-elaboration.md#which-theorems-survive-a-clause)
- <span id="where-reuse-might-help-next"></span>[Where reuse might help next](../evidence/alethe-elaboration.md#where-reuse-might-help-next)
- <span id="elaboration-after-the-empty-clause"></span>[Elaboration after the empty clause](../evidence/alethe-elaboration.md#elaboration-after-the-empty-clause)
- <span id="comparison-with-v37"></span>[Comparison with v37](../evidence/alethe-elaboration.md#comparison-with-v37)
- <span id="investigating-the-last-kernel-timeout-on-vpm2-10"></span>[Investigating the last kernel timeout on vpm2-10](../evidence/alethe-elaboration.md#investigating-the-last-kernel-timeout-on-vpm2-10)
- <span id="two-opportunities-for-reuse"></span>[Two opportunities for reuse](../evidence/alethe-elaboration.md#two-opportunities-for-reuse)
- <span id="measuring-the-two-operations-separately"></span>[Measuring the two operations separately](../evidence/alethe-elaboration.md#measuring-the-two-operations-separately)
- <span id="where-the-time-goes"></span>[Where the time goes](../evidence/alethe-elaboration.md#where-the-time-goes)
- <span id="correctness-checks"></span>[Correctness checks](../evidence/alethe-elaboration.md#correctness-checks)
- <span id="why-three-arithmetic-commands-stand-out"></span>[Why three arithmetic commands stand out](../evidence/alethe-elaboration.md#why-three-arithmetic-commands-stand-out)
- <span id="certification-with-extended-limits"></span>[Certification with extended limits](../evidence/alethe-elaboration.md#certification-with-extended-limits)

## [Reusing a SAT session for local proofs](../evidence/alethe-incremental.md)

- <span id="retrying-the-15-missing-qf-lra-exports"></span>{ref}`Retrying the 15 missing QF_LRA exports <cert-retrying-the-15-missing-qf-lra-exports>`
- <span id="what-the-90-second-limit-covers"></span>[What the 90-second limit covers](../evidence/alethe-incremental.md#what-the-90-second-limit-covers)
- <span id="why-some-successful-exports-still-take-minutes"></span>[Why some successful exports still take minutes](../evidence/alethe-incremental.md#why-some-successful-exports-still-take-minutes)
- <span id="reproducing-the-deadline-on-the-compute-nodes"></span>[Reproducing the deadline on the compute nodes](../evidence/alethe-incremental.md#reproducing-the-deadline-on-the-compute-nodes)
- <span id="independent-kernel-results"></span>[Independent kernel results](../evidence/alethe-incremental.md#independent-kernel-results)
- <span id="how-much-of-the-exported-lemmas-can-share-a-prefix"></span>[How much of the exported lemmas can share a prefix?](../evidence/alethe-incremental.md#how-much-of-the-exported-lemmas-can-share-a-prefix)
- <span id="incremental-refutations-of-local-prepared-clauses"></span>[Incremental refutations of local prepared clauses](../evidence/alethe-incremental.md#incremental-refutations-of-local-prepared-clauses)
- <span id="reusing-the-common-clauses-in-the-15-retried-exports"></span>[Reusing the common clauses in the 15 retried exports](../evidence/alethe-incremental.md#reusing-the-common-clauses-in-the-15-retried-exports)
- <span id="full-qf-lra-comparison-of-incremental-local-replay"></span>{ref}`Full QF_LRA comparison of incremental local replay <cert-full-qf-lra-comparison-of-incremental-local-replay>`
- <span id="where-reuse-helped"></span>[Where reuse helped](../evidence/alethe-incremental.md#where-reuse-helped)
- <span id="timeouts-and-independent-checks"></span>[Timeouts and independent checks](../evidence/alethe-incremental.md#timeouts-and-independent-checks)
- <span id="default-local-replay-for-qf-lra"></span>{ref}`Default local replay for QF_LRA <cert-default-local-replay-for-qf-lra>`

## [Checking the spelling of assumptions](../evidence/alethe-syntax.md)

- <span id="checking-n-ary-applications-on-the-original-files"></span>[Checking n-ary applications on the original files](../evidence/alethe-syntax.md#checking-n-ary-applications-on-the-original-files)
- <span id="stock-carcara-with-standard-assumption-spellings"></span>[Stock Carcara with standard assumption spellings](../evidence/alethe-syntax.md#stock-carcara-with-standard-assumption-spellings)
