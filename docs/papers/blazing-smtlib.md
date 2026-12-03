# SMT-LIB parsing: speed and version conformance

**Status: version contract implemented; ordinary tree resource integration accepted.**
The [integration decision](../../benchmarks/parser-tree-integration-decision-20261129.json)
retains payload transfer, byte membership and framing-capacity reuse after the
complete independent repeat and joint production/model comparison. Borrowing/
batching and events are rejected. The adopted commit passes its fresh gate, combined diagnostics are complete,
and all cited isolated source histories are retained without adopting rejected
content. The final closeout below records those checks.

The original audit below describes revision `fcc274c2`. Later sections preserve
successive qualification/submission checkpoints, including their then-pending
states; the integration decision governs current behavior. Version/strict
checking remains limited to Primo's documented supported fragment.

Jan Onderka, Armin Biere and Henrik Böving, *Blazing-Fast SMT-LIB Parsing for
Rust and Lean*, arXiv:2611.00185v1 (30 October 2026)
{cite:p}`onderka2026blazing`. Read §§2–6, especially §§4.1–4.3 and 5–6.
The [paper](https://arxiv.org/pdf/2611.00185) and its
[measurement artifact](https://doi.org/10.5281/zenodo.23362806) are primary
references; the artifact has not been reproduced here.

## What the paper establishes

The Rust library combines push-style handlers, token batches, borrowed input
slices, reusable parser arrays and explicit stacks. Its lexer favors short
tokens and common categories rather than assuming SIMD wins. Lexical mode
changes and `exit` take effect at the consumed-token boundary. The Lean port
is proved to match the authors' formalized interpretation of syntax, with
nonstandard commands rejected; this is not a proof of solver semantics or of
Primo's parser.

The reported geometric-mean parsing advantage exceeds sixfold over previous
libraries on 9,201 selected corpus files of roughly 200 kB–200 MB. Input is
preloaded, timings exclude loading, repetitions use the fastest result, and
errors/timeouts are excluded from timing plots. Lexing, syntax parsing and
well-formedness checking are separate measurements. These conditions do not
predict Primo's speedup or end-to-end solving time.

## Representation and current costs in Primo

The [frontend chapter](../implementation/frontend.md) owns the complete
representation contract. These are source observations, not profile results:

| Owner | Present behavior and implication |
| --- | --- |
| {source}`Lexer and Token <src/smtlib/lexer.hpp>`; {source}`implementation <src/smtlib/lexer.cpp>` | A lexer borrows a string view or stream buffer. Every token owns a string. The stream path repeatedly calls `sgetc`/`sbumpc`; token text is assembled byte by byte. File buffering may already amortize system calls, so count parser overhead separately from disk I/O. |
| {source}`Parser and TokenSExprParser <src/smtlib/parser.cpp>` | The string constructor copies the input; the production CLI instead supplies a stream. `next_command()` creates an explicit stack and an owned `SExpr` tree for one command. `parse_command()` copies assertion/definition subtrees into `Command`. There is already command streaming and iterative nesting support. |
| {source}`SExpr <src/smtlib/ast.hpp>` | Strings and child vectors own their storage. Copying and destruction use iterative algorithms. This prevents syntax-tree recursion from exhausting the call stack, but still allocates syntax objects. |
| {source}`SmtSession <src/smt/smt_session.cpp>` | The active journal retains owned commands for rebuilding/replay. Parameterized definitions also need durable syntax in the frontend. Removing a temporary command tree does not remove all retained syntax. |
| {source}`TermBuilder <src/smt/frontend.cpp>` | A second explicit traversal resolves names and builds manager-owned `TermId`s. Terms remain in the core layer; parser nodes must not enter SAT or theory interfaces. |
| {source}`execute_stream <src/main.cpp>` | Parsing ends at the command's outer closing parenthesis, then the session executes and output is flushed. Existing parse/frontend microsecond counters provide an initial phase split, not a lexer-only measurement. |

The likely opportunities are fewer text copies, fewer temporary vectors, and
less dispatch per byte/token. Their ranking requires profiling. A streaming
rewrite alone is not a new capability here.

## Version conformance: an actual missing dimension

Primo has no language-version state or CLI selector. The `set-info` branch of
the parser validates a generic attribute and returns `CommandKind::Ignored`,
discarding its keyword/value. The session immediately accepts ignored commands.
Consequently `(set-info :smt-lib-version 2.0)` does not change string lexing,
reserved words, command grammar or session defaults. The
{source}`metadata test <tests/unit/smtlib_parser_tests.cpp>` explicitly expects
the 2.6 declaration to be ignored. Accepting that metadata is not version support.

The official [language index](https://smt-lib.org/language.shtml) distinguishes
minor versions from dated revisions. The following is a targeted change map,
not a full conformance inventory. Sources are the linked specifications' §3.1
and change logs, plus benchmark metadata in 2.6 §3.9.3 / 2.7 §3.11.3 and
version reporting in §4.2.9.

| Minor version and inspected revision | Distinction to preserve | Present Primo gap |
| --- | --- | --- |
| [2.0, 2012-09-09](https://smt-lib.org/papers/smt-lib-reference-v2.0-r12.09.09.pdf) | Strings use backslash escapes for quote and backslash. | Lexer uses doubled quotes for every script; legacy quoted text can be split incorrectly. |
| [2.5, 2015-06-28](https://smt-lib.org/papers/smt-lib-reference-v2.5-r2015-06-28.pdf) | Doubled-quote strings; symbol indices and command/option additions relative to 2.0. | No grammar/version gates; `match` is reserved even though it is an ordinary name in this version. |
| [2.6, 2024-09-20](https://smt-lib.org/papers/smt-lib-reference-v2.6-r2024-09-20.pdf) | Datatypes and `match`; later revisions allow reserved tokens inside metadata lists and change the default `:print-success` to false. | Datatypes remain unsupported; `lambda` is prematurely reserved. Current false success-printing default must not be generalized to every older revision. |
| [2.7, 2026-09-09](https://smt-lib.org/papers/smt-lib-reference-v2.7-r2026-09-09.pdf) | `lambda`, sort parameters, `define-const`, map syntax, and generalized assumptions; September adds map-application sugar. | Some vocabulary is reserved, but the corresponding features are unsupported; `define-const` is missing from the reserved-command list. |

For a small concrete regression, this is valid 2.6 input in Primo's otherwise
supported fragment:

```lisp
(set-info :smt-lib-version 2.6)
(set-logic QF_UF)
(declare-const lambda Bool)
(assert lambda)
(check-sat)
```

The current lexer classifies the declaration name as `Reserved` and
`require_symbol()` rejects it. Quoting `|lambda|` avoids that specific rejection;
it does not repair version selection. This conclusion comes from source
inspection, not a newly executed solver test.

Version selection also differs from extension policy. Commas in simple names,
literal backslashes/control bytes in quoted names, and duplicate `let` names
with last-binding-wins behavior are existing compatibility choices. Selecting
2.6 must not imply that these become conforming. Conversely, valid syntax for
an unsupported theory needs a distinct classification from invalid syntax.

The current manual pins the March 2026 2.7 specification. Keep that citation as
historical implementation provenance; this audit additionally reads September
2026. A minor-version label alone is insufficient provenance for future tests:
record the specification release date and content hash with the corpus/tool
versions. In particular, the 2021 and 2024 changes within 2.6 affect conformance
even without changing the minor number.

## Specification contract and implementation acceptance matrix

This section preserves the approved contract against baseline `ea147946`.
Implementation, qualification and rollout are recorded in the later sections.
The four PDF revisions linked above were retrieved on 2026-11-29; their SHA-256
hashes are:

| Version / revision | SHA-256 of source PDF |
| --- | --- |
| 2.0 / 2012-09-09 | `95eea80d0340e463598e3587119e3849eb50f61e6acd1c982f1b21cf26a430ba` |
| 2.5 / 2015-06-28 | `2ce40d6dcb7ad16b05461c498aa549e9a6b8ff3151ea67bf70c071cc911291eb` |
| 2.6 / 2024-09-20 | `d26111c0e49f0c655952d78d15ffab3d80c6160963da7411472ab884c5b5675b` |
| 2.7 / 2026-09-09 | `c01167d7eb9241a02ceb8c93cd37e4854cb8a38529157e0b72b1cdc8ecb4a8fc` |

The paper's pinned v1 PDF has SHA-256
`291b48db33f67aba756187cdcb186643eafb05a033b7500f712b99db21c95969`.
These are content identities, not external-tool qualification. Read the
specifications' lexicon, S-expression, identifier, attribute, sort, term and
command sections, plus binding, response, option and reset semantics. In 2.0
through 2.6 the command grammar is §3.9; in 2.7 it is §3.11.

The following requirements distinguish three outcomes: **invalid** syntax or
session use returns an error; **unsupported** denotes valid language outside
Primo's admitted fragment; **extension** denotes a documented compatibility
choice disabled by strict mode. Unknown commands retain the existing
unsupported response in compatibility mode; strict mode must distinguish them
from standard commands whose implementation is unavailable. This matrix covers
the currently admitted commands and term forms, with explicit boundaries for
the rest of the language. It is not a promise to implement new theories.

| Requirement and specification basis | Implementation owner / baseline gap | Required original fixtures and classification |
| --- | --- | --- |
| Lexical categories, §3.1 of each revision | {source}`Lexer <src/smtlib/lexer.cpp>` currently has one lexicon. | All categories, delimiter adjacency, comments, leading-zero errors, decimal fractions, empty binary/hexadecimal literals, malformed EOF, and each byte boundary through string and stream entrypoints. Illegal bytes are invalid; a valid literal of an unsupported theory remains unsupported. |
| Legacy strings, 2.0 §3.1; modern strings, 2.5–2.7 §3.1 | `Lexer` and {source}`response printer <src/cli/response_printer.cpp>` need explicit language policy. | In 2.0 only quote/backslash escape pairs consume a following character; other backslash sequences remain literal. Modern doubled quotes and literal backslashes must round-trip. Check error text with both quote and backslash, and the revisions' permitted string bytes. |
| Symbols and keywords, §3.1 | `Lexer` and {source}`symbol printing <src/smtlib/printer.cpp>` currently share an unversioned reserved list. | Strict simple symbols exclude comma; strict quoted names exclude backslash and forbidden bytes. Canonical quoted/unquoted names remain equal. Include digit-initial keyword suffixes such as `:56` and quoted reserved names. In 2.5–2.7 the keyword production and the digit-initial examples conflict; Primo follows the explicit examples. Existing comma and quoted-byte acceptance are compatibility extensions. |
| Reserved vocabulary, §3.1 and command grammar | `is_reserved_word` needs a version argument independent of strictness. | `BINARY`/`HEXADECIMAL` enter the basic list in 2.5, `match` in 2.6, `lambda` in 2.7; test each boundary as a name and a construct. Commands require unquoted spelling. `@` and `->` have theory meaning in 2.7, not reserved-word status. Include `define-const` among 2.7 commands. |
| Metadata, §§3.2/3.4 | {source}`attribute checks <src/smtlib/attributes.cpp>` currently accept every list without examining descendants. | Reserved tokens within metadata lists are admitted in the pinned 2.6/2.7 revisions, but absent from the older grammar. Check nested lists without mistaking their contents for terms. A bare reserved attribute value remains invalid. Missing official benchmark headers do not make a general script invalid. |
| Supported commands, command grammar | {source}`Parser::parse_command <src/smtlib/parser.cpp>` frames commands but has no version gates. | Check arity/categories for metadata, logic, options, zero-arity sort declarations, function declarations/definitions, assert, check-sat, model request, scopes, resets and exit. Test 2.5 additions against 2.0. Keep valid positive-arity sorts, structured sorts, recursive definitions, datatype/map commands and unavailable queries explicitly unsupported. Version selection does not enable them. |
| User declaration names, Scripts restrictions in each revision | The language/frontend boundary must check canonical names; `require_symbol` alone does not enforce this. | Strict mode rejects declared/defined sort or function names beginning `@` or `.`, including quoted equivalents. Cover declare-sort, declare-const, declare-fun and define-fun. Compatibility preserves current acceptance as an extension. This does not ban those names as lexical symbols or internal model values. |
| Supported term grammar, §§3.3–3.6 | `Parser` must check syntax before {source}`TermBuilder <src/smt/frontend.cpp>` translates it. | Atomic terms, nonempty applications, nonempty binder lists and annotation sequences need syntax checks. Indexed/qualified identifiers are syntactically distinct from malformed lists; 2.0 indices are numerals, later indices may be symbols. Valid forms outside frontend capabilities remain unsupported. Metadata lists must not undergo term validation. |
| Binding semantics, §3.6 | `TermBuilder::dispatch_let`, quantifier translation and definition expansion already own semantic scope. | Strict mode rejects duplicate parallel-let names, including `x` versus `\|x\|`; compatibility retains last-binding-wins. Test all RHSs in the outer environment, nested shadowing, legal repeated quantifier names, duplicate function parameters, unused malformed definitions and caller-local capture. Syntax checks must also cover retained definition bodies. |
| Output and defaults, response/option/reset sections | {source}`SmtSession <src/smt/smt_session.cpp>` and printers currently assume modern escaping and false success printing. | Initial success printing is true for pinned 2.0/2.5, false for pinned 2.6/2.7. A declaration updates defaults before its response; an explicit subsequent option takes effect immediately, including its own response. Reset restores the selected language's solver defaults. Model identifiers must be representable under that language and policy. |

### State, operations and proof obligations

The implementation should introduce `SmtLibVersion`, `ParserOptions` and a
small input-language state in `smtlib/`, separate from `CheckSatOptions`.
An optional pinned version distinguishes `auto` from explicit 2.7. State records
the selected version, whether a command has been consumed, whether the initial
declaration occurred, strictness, and terminal exit/error status. Both parser
constructors and successive `SmtSession::execute(string)` calls must enforce
the same declaration position. Comments and whitespace do not advance it.
The approved first-command restriction is Primo policy; official-benchmark
metadata requirements are not general-script requirements.

A complete, typed version declaration is validated before changing lexical
state. No token from the next command may have been consumed. Exact spellings
are compared without floating-point conversion; malformed, unknown, repeated,
late or conflicting declarations fail. A declaration does not enter the solver
journal. Push/pop and either reset preserve input-language state; a new input
file creates fresh state. Traversal stops at `exit` even when trailing bytes are
malformed. These operations use constant-size language state; lexical scanning
and supported syntax validation should be linear in the consumed bytes/nodes,
with explicit stacks proportional to nesting depth.

Pass language-dependent semantic and output policy to the frontend/session and
printers explicitly. Keep the owned `Command` journal and definition bodies
through every optimization. A proposed event handler's semantic values belong
to its handler, not to `smtlib/`; core/SAT/theory types must not enter the parser
interface. Before committing translated IDs, the session must validate command
legality and the active frontend generation. Rebuild/replay invalidates the old
generation's IDs. This is an implementation obligation, not a claim that a
generation-checking interface already exists.

Qualification must cross versions, strictness and string/stream/session/CLI
entrypoints. Include guarded interactive input, split tokens, deep nesting,
allocation boundaries under ASan, reset, scopes, definition replay and
independent files. Compare normalized tokens and syntax events with pinned
external parsers and well-formedness with Dolmen; triage disagreements from the
specifications. The existing S-expression tree is only a framing baseline,
so command-count agreement alone cannot establish grammar equivalence.

Before optimizing, freeze a hashed manifest combining the repository's
{source}`parser/session sample <benchmarks/incremental-parser-real-25.json>`
and native incremental manifests with a deterministic stratified 2025 sample.
The predeclared target is typed processing of supported large non-incremental
inputs; retain tiny, incremental, long-token and deep-nesting strata and record
missing strata. Measure lexer, syntax, typed processing without solving and
production solving separately. Use one warm-up and five timed repetitions,
medians, spread, paired geometric means and RSS. A candidate needs at least
10% typed improvement on the target and at most 5% regression in every other
required stratum or production solving, with zero unresolved correctness
failures. Repeat borderline measurements once. Failed candidates leave only
their reproducibility evidence; event promotion additionally needs the approved
3,000-case matrix, solver fuzzing, seed mutation and separate SAT-model checks.

## Approved CLI and ownership contract

The implementation under qualification adds
`--smtlib-version=auto|2.0|2.5|2.6|2.7`, defaulting to `auto`. This selects the
language, separately from binary `--version` and solver profiles. The approved
contract below does not promise complete support for any listed version.

1. In `auto`, start with the documented 2.7 lexical rules for an unversioned
   stream, and honor an initial `(set-info :smt-lib-version <decimal>)` before
   reading the next command. Accept only exact supported version spellings;
   do not parse versions with floating-point arithmetic. Reject unknown versions
   explicitly rather than silently treating them as 2.7.
2. An explicit version pins the stream. A matching declaration succeeds; a
   contradictory declaration is a command error. Require declarations to be
   the first command and reject repetitions/late declarations in the initial
   implementation. This restriction is a proposed Primo policy for general
   scripts; the standard's first-command requirement applies to official
   benchmarks. The paper's more general midstream switching is deferred.
3. Give each input file/stdin parser its own state. Do not roll language rules
   back with assertion `push`/`pop`. Proposed policy: `reset` resets solver
   state but preserves the script's selected language; a new input stream
   restarts selection. Document and test this parser/solver distinction.
4. Define a typed `SmtLibVersion` and `ParserOptions` in `smtlib/`. `Parser`
   owns selection and tells `Lexer` which lexicon to use. Preserve a typed
   version declaration instead of reducing it to `Ignored`; apply a validated
   change at the command boundary for both parser constructors and convenience
   traversal. Carry any version-dependent semantic policy explicitly to the
   frontend/session, outside `CheckSatOptions`' solver-tuning fields. Raw text
   remains confined to the frontend boundary.
5. Keep a separate compatibility/strictness policy. A strict profile needs
   versioned lexical, binding and command checks as well as theory admission;
   disabling three known extensions is not enough to claim conformance.
   `--smtlib-version` by itself must not be documented as strict validation.
6. Advertise a version only after its lexical/grammar behavior and supported
   semantic subset are tested. If legacy string handling is deferred, reject
   2.0 explicitly and omit it from the accepted CLI values until ready. Pin
   one documented specification revision per supported minor version initially;
   a date-selection CLI is unnecessary unless older revision compatibility
   becomes an actual requirement.

This takes priority over performance work: a faster parser that misreads a
versioned input is not an acceptable result. A selector that only stores or
prints a version number would leave the conformance problem intact.

## Implementation checklist derived from the reading

These are proposed Primo adaptations of §§3–5, not implemented paper algorithms.
Keep changes independent so each can be measured and rejected separately.

| Operation / owning layer | Representation and invariant | Cost expectation, counters and proof/test obligations |
| --- | --- | --- |
| Version selection, `smtlib::Parser`/`Lexer` | Typed version and compatibility policy; reserved-word/category tables per version; no lexing beyond the completed declaration or `exit`. | Constant-size selection state. Count declarations/rejections. Test both constructors, conflicting/late declarations, all reserved-name boundaries, legacy escapes and fresh streams. |
| Batched lexing, `smtlib::Lexer` | A byte block and token descriptors containing kind, span and borrowed slice; owned scratch for split/escaped tokens. Borrowed views cannot survive buffer refill, reuse or mutation. | Expected linear scanning; measure bytes/tokens, batches, copied bytes, slow-path tokens and allocations. Compare every token/category/offset against a simple independent specification-based scanner. |
| Short-token dispatch, lexer | A 256-entry byte-class table indexed by unsigned byte; fast paths for parentheses, symbols and whitespace, with a correct fallback. | Measure short/long-token mixes before unrolling or SIMD. Exhaust byte classes and token boundaries; retain exact error positions. No speed estimate follows from table size alone. |
| Parser scratch reuse, `TokenSExprParser` | Reuse explicit frames and temporary arrays without retaining references into growing vectors; preserve complete reset after success and terminal failure after error. | Expected linear traversal with amortized vector growth; count allocations and peak frame depth. Test deep nesting, adjacent commands and malformed EOF at each boundary. |
| Direct syntax handlers, `smtlib/` to `smt/` boundary | Optional events yield frontend-owned values; manager owns terms. Durable journal/definition syntax still needs ownership or a separately designed replay representation. | Count syntax nodes/copies and frontend time. Preserve parallel `let` RHS evaluation, lexical definition scoping, sort checking and replay after pop/reset. Do not remove journal ownership to obtain artificial memory savings. |

The existing guarded-stream tests already forbid asking for a next command's
bytes before responding. A block reader for interactive stdin must retain that
property: a blocking read attempting to fill a large buffer can deadlock a
client. Token prefetch also needs special treatment for version declarations
and `exit`; do not simply bolt eager batching onto the current loop.

## Conformance and speed qualification plan

First write original fixtures from the specifications, not from another
parser's tests. Cover a version/strictness matrix: legacy and modern strings;
quoted/unquoted `match`, `lambda` and new command names; indexed identifiers;
metadata-list reserved words; numeral/decimal boundaries; duplicate bindings;
unknown versions; `exit` followed by invalid bytes; reset and independent files.
The historical {source}`parser corpus walker <tests/parser_corpus.cpp#L29-L72>`
continued after `exit`. The version-aware implementation stops there, like the
production CLI. Its traversal remains a command inventory, not a complete
well-formedness check.

Use separately pinned external tools as behavioral comparators: blazing-smtlib
or BSmtLib for lexical/syntax events, and Dolmen for typing/well-formedness.
Disagreements require specification-based triage; neither corpus agreement nor
Lean syntax proofs establish the semantics of our term translation. Compare
normalized token/structure content, not only command counts. Keep invalid
syntax, valid-but-unsupported input, type errors, reference disagreements,
crashes and timeouts in separate counts. Do not import external parser code,
grammars or fixtures into Primo.

For performance, freeze a reproducible manifest with input hashes and stratify
by file size, logic, incremental/non-incremental use, token lengths and nesting.
Include tiny startup-dominated files and very large files separately. Measure
the same baseline and candidate in three modes: lexer only, command syntax
only, and typed frontend/session processing without solving. Separately report
normal solve time on the supported subset. The syntax probe must validate
the same grammar in both tools, or report the work mismatch rather than treating
the ratio as a parser speedup. Report load-inclusive streaming and preloaded
in-process timings separately, along with peak RSS, allocation/copy counters,
medians/spread and paired geometric means on identical successful inputs.
Retain all failures outside those timing means.

All batch qualification belongs in SLURM, with builds prepared using
`scripts/slurm_prepare_benchmark_workspace.py --build-via-slurm`. Record commit,
commands, manifest, references, seeds, time/memory limits, job IDs, artifacts and
outcome counts in `docs/run-log.json`. Before a behavior change is complete,
run relevant tests, `make lint`, `make check`, memory-sensitive `make asan-test`,
and a fresh applicable fuzz gate on SLURM; version-dependent term/session changes
need at least the merge gate. Broad solving evaluations additionally need the
separate real-corpus model-validation stage. Follow the repository benchmarking,
testing and code-review skills during implementation.

Reject a candidate on wrong answers, invalid models, crashes, untriaged reference
disagreement or broken streaming behavior. Reject a speed optimization if it
does not improve its predeclared workload after accounting for frontend/replay
cost, or materially regresses another required stratum. The original source
audit had no SLURM route and made no experimental claims. The subsequent
language qualification and completed parser/production baselines are recorded
in `docs/run-log.json` and the result sections below. Optimization ranking
remains pending.

## Frozen performance input manifest

[`benchmarks/parser-performance-2025.json`](https://github.com/primo-solver/primo/blob/86184dc6f039d22110d042580cba10b03a6b54b2/benchmarks/parser-performance-2025.json)
freezes 171 full scripts (1,682,097,394 bytes): the 120 distinct inputs named by
existing parser/preservation/native-session manifests and 51 additional sample
winners. No required repository input is missing. The selection reads the twelve
supported-logic archives in the official 2025 non-incremental and incremental
releases, checks their published sizes and MD5 values, and records SHA-256 for
each archive and selected input.

The original workflow is
[`scripts/freeze_parser_manifest.py`](https://github.com/primo-solver/primo/blob/86184dc6f039d22110d042580cba10b03a6b54b2/scripts/freeze_parser_manifest.py),
run inside SLURM.
For each incremental-use/logic/size/structure cell, it selects the minimum
SHA-256 of a fixed salt and canonical path. Size bands are below 64 KiB,
64 KiB to below 1 MiB, and 1 MiB to below 16 MiB. Sample files at or above
16 MiB are excluded and counted;
required repository scripts retain their full contents regardless of size.
Structure signatures, in priority order, are binder spelling, quoted-name
marker, decimal spelling, and plain. These are byte-pattern classifications
including comments and metadata, not a validity test or exact lexer inventory.
The manifest explicitly lists 93 empty cells out of 144 possible cells.

The predeclared typed-processing target is the non-incremental sample winners
in the medium/large bands across all six logics. Use compatibility mode with
`auto` selection: unversioned input begins at 2.7, and declarations retain their
specified language. The required comparisons also cover each logic, size band,
native incremental use, existing-manifest group, both input transports, and
production solving. The selection alone establishes no performance or model
correctness result. Input hashes and the empty/oversize strata remain visible
when interpreting failures and coverage.

## Optional measurement probes

The original [`primo_parser_probe` driver](https://github.com/primo-solver/primo/blob/95b9e282/tests/parser_probe.cpp)
is available as an explicit CMake target; `PRIMO_BUILD_PARSER_PROBE=ON` also
includes it in the default build. Its interface is:

```text
primo_parser_probe MODE preload|stream auto|2.0|2.5|2.6|2.7 compat|strict FILE
```

`lexer` consumes tokens; `commands` constructs and validates owned commands;
`typed` applies them to a normal `SmtSession` while skipping `check-sat` and
`get-model`. The typed probe retains owned journals and definition bodies,
uses normal scope/replay operations, and destroys the session before ending
the timed region. It measures preparation without query-time solving or model
construction, so it does not predict production solve time. The `events` mode
emits token categories and hexadecimal payloads for differential checks; it is
not a timing mode. Lexer/events modes use a fixed initial lexical policy:
`auto` means 2.7 throughout, version declarations do not change it, and scanning
continues to EOF after an `exit` token. Commands/typed instead honor Parser
language declarations and stop at `exit`. Record that work distinction when
comparing modes or external tools. A cheap unit/category checksum in timing
modes is not a content-equivalence proof.

Preloaded input is read before the timer; the parser's own input copy remains
inside it. Streaming includes reads after file opening. Output reports internal
time and process peak RSS; RSS includes input and runtime storage. One process
handles one input. Errors have a nonzero exit and remain outside successful
runtime means. The driver has a compile-time compatibility branch for the
historical API, without changing historical production sources. The historical
command parser provides framing without the current supported-term grammar
validation: those command timings measure different work and cannot alone
establish a syntax-parser speedup. Current candidates must share the qualified
version-aware grammar for that comparison.

[`ParserMetrics` and `ParserMetricsScope`](https://github.com/primo-solver/primo/blob/95b9e282/src/smtlib/parser_metrics.hpp)
provide optional caller-owned counters. `PRIMO_PARSER_METRICS` defaults off,
omitting the counter sink and stores. Optimized builds eliminate the empty
recording calls. When enabled, a thread-local
borrow of the counter object is scoped and restores an outer sink on exit.
It counts non-EOF tokens, token batches, owned fallback/borrowed tokens,
syntax-node creation (including copies), deep-copy nodes, and maximum framing
depth. Payload-byte counts cover lexer token assembly, quoted-name extraction,
parser input copies, and deep syntax copies; they exclude allocator-internal
capacity copying and other frontend string copies. These are diagnostic copy
counts, not total memory traffic. The initial implementation has one owned token
per batch and no borrowed tokens.

Only the counter-enabled probe replaces C++ allocation operators. It records
successful `new` requests and requested bytes in the current thread during the timed region,
including aligned requests; direct `malloc` and GMP allocation are excluded.
Counter-enabled times must not enter headline timing comparisons. Use a separate
counter-disabled build for the warm-up and five measured repetitions, and run
production solving and independent model validation as separate stages.

## Initial independent-comparator triage

The original strict-contract fixture run (SLURM `476011`) recorded 114 matches
and 14 admission differences across 128 versioned cases. All 82 successful
paired token-event streams matched after independent category/payload
normalization, including parentheses; no content mismatch occurred. These counts
are diagnostic evidence, not 128 conformance passes. The exact inputs, tool
identities, observed failure sets and dispositions are retained in
`benchmarks/parser-reference-triage-20261129.json` and the run ledger.

Four differences concern an adjacent quoted symbol and string. The pinned
blazing-smtlib 0.1.0 lexer reports `MissingDelimiter`; Primo admits the distinct
category boundary. The pinned specifications' §3.1 defines the quoted categories
without an additional post-quoted-symbol whitespace rule. Primo retains its
existing interpretation here, and records this as a lexical-boundary policy
difference rather than claiming agreement with the paper's formalized reading.

Two differences concern SMT-LIB 2.0: blazing-smtlib accepts a non-ASCII quoted
name and a literal line break inside a string. Primo strict follows that pinned
revision's §3.1 ASCII-source and printable-ASCII-string restrictions. The later
versions permit these examples. The comparator's broader legacy alphabet does
not override the primary revision.

Eight differences are permissive Dolmen 0.10 typing admissions, all accompanied
by `Shadowing` warnings with `--strict=false`: duplicate parallel-let names and
duplicate function parameters in each version. Primo strict requires unique
parallel-let bindings, consistent with the parallel-substitution contract and
the explicit modern §3.6.1 condition. Unique formal names are also an existing
restriction of Primo's macro fragment; this run does not independently establish
a normative distinct-formal-name requirement for SMT-LIB. The observations are
kept as admission-policy differences, without treating a permissive validator's
acceptance as proof that the strict input contract is satisfied. No solving or
model-validity conclusion follows from this fixture run.

The follow-up qualification run (`476019`) adds one comment-alphabet fixture per
version: 117 matches and 15 admission differences across 132 cases, with all 85
successful paired event streams equal. The extra difference is the same legacy
ASCII rule applied to a comment. Its exact identity-bound audit is
[`benchmarks/parser-reference-triage-qualified-20261129.json`](https://github.com/primo-solver/primo/blob/95b9e282/benchmarks/parser-reference-triage-qualified-20261129.json). The audit helper
cannot waive a Primo verdict failure or any payload mismatch; mismatching
reference-tool identities, input hashes or failure sets, and missing required
diagnostic markers remain unresolved.

## Sources and implementation status

The paper supplies implementation ideas and syntax-proof boundaries; the four
official specification revisions supply conformance requirements. Primo's
command streaming, explicit syntax/translation stacks and owned replay journal
are already implemented independently. Version selection and strict checking
are implemented from the contract above and have Release, ASan, fuzz and
focused independent model evidence in the run ledger;
batched dispatch and direct syntax handlers remain **unimplemented proposals**.
A Rust FFI replacement and a Lean port are deferred:
first measure the C++ frontend and repair its version contract within the
existing layer boundaries.

## Measurement protocol and runner

The frozen decision protocol is
[`benchmarks/parser-performance-protocol-20261129.json`](https://github.com/primo-solver/primo/blob/dfde828f/benchmarks/parser-performance-protocol-20261129.json); its target remains the
21 sampled medium/large non-incremental inputs identified before timing.
[`scripts/benchmark_parser.py run`](https://github.com/primo-solver/primo/blob/4ef2fb909b932ce8f1d30572ad7988d6b50e0634/scripts/benchmark_parser.py) requires SLURM, verifies input and binary
hashes, records the build configuration, and runs one warm-up followed by five
trials per input/profile/mode. Profiles are rotated deterministically to reduce
order bias. A separate counter phase accepts only counter-enabled probes;
probe timing phases require counters disabled. The protocol requires Release
builds for both configurations; the runner checks the build type when an
adjacent CMake cache is available. Production build flags, including disabled
counters, must also be verified from the recorded qualification provenance;
the runner does not infer them from an arbitrary solver executable.
The runner retains each stdout/stderr artifact and flushes every result row.

Each child receives the memory limit and one CPU from the allocation's current
affinity mask. The process wrapper records the exec boundary, the timestamp
immediately after child `wait4`, and child peak RSS. Production wall time spans
exec through child reaping; it excludes usage-report serialization and Python
supervisor shutdown. Launcher time retains the complete wrapper lifetime.
When no completion report is available, wall time falls back to observed
launcher termination after timeout cleanup. A report received before a later
supervisor timeout still supplies the child completion timestamp; all timeout
rows remain outside speed ratios. Historical runs
with the earlier driver included supervisor teardown in production wall time;
they are not measurements of this corrected boundary. Probe comparisons use their
internal timer, with the input/destruction boundaries described above. Timeout
handling kills the process group. Nonzero exits and signals override printed
answers. An original output framer counts only top-level answer atoms; words
inside quoted names, strings or models cannot count as SAT/UNSAT answers.
Incomplete/unbalanced output framing and unexpected bare response atoms are
errors. Balanced parenthesized responses are framed without validating their
full grammar. These checks do not prove a
solver answer or model correct; independent comparison and model replay remain
separate required stages.

`analyze` rejects missing/duplicate shards or rows and mixed configuration,
input or binary identities. It uses complete five-trial medians with a successful
warm-up and stable work checks, reports min/max and median absolute deviation,
and forms paired geometric means per represented stratum. Failed or differing
work stays visible outside those ratios. Production PAR2 is per full script:
all observed answers must be SAT/UNSAT and all repetitions successful; otherwise
the script receives twice the timeout. It is not per-query incremental PAR2.
Counter runs are diagnostic records and cannot enter this timing analysis.
No automatic promotion follows from the report. The protocol requires a
separate repeated comparison near a decision boundary, all correctness gates,
and model coverage before an event-parser default decision.


Before the first corpus timing run, the protocol adds a failure stopping rule:
a non-OK warm-up or trial ends further executions of that same
input/profile/mode/transport. The remaining rows are explicitly
`not-run-after-failure`, with no timing or exit status and a link to the first
failure artifact. Successful pairs still need their successful warm-up and all
five measured trials. Skipped rows stay separate from actual timeouts/errors;
they cannot enter runtime ratios, and a failed production script retains its
PAR2 penalty. The counter-only run exposed large incremental typed timeouts at
120 seconds; the stopping rule avoids repeatedly running pairs that already
cannot qualify. It does not change the input manifest, thresholds or successful
repetition counts.

The initial full counter sweep records 1,002 successful rows and 24 typed
processing timeouts across all 171 inputs. The typed target has counters for
19 of its 21 inputs; two QF_UFLIA samples time out in both transports. The
[`counter summary`](https://github.com/primo-solver/primo/blob/d6a0c97d/benchmarks/parser-counters-20261129.json)
records coverage, resource limits and per-stratum counts. The four scheduler tasks failed because `srun` launched duplicate controllers:
one completed each row set, while the other hit the fresh-directory guard before
executing any native probe. The completed counters are retained as diagnostic
evidence. The array wrapper now fixes both the allocation and `srun` task count
to one; a separate one-input, two-profile integration check completed all 72
rows with a successful scheduler exit. Counter timings remain outside speed
comparisons.

## Diagnostic profile before optimization

The original [`scripts/slurm_parser_profile.sbatch`](https://github.com/primo-solver/primo/blob/d8749979/scripts/slurm_parser_profile.sbatch) uses a separate Release
`-pg` build for three full typed/preloaded runs of the
largest frozen QF_UF target, `QG-classification/qg7/iso_brn_nogen020.smt2`.
The original two-logic profiling job completed that case, then hit the
120-second limit on the largest QF_UFLIA target. Only the completed QF_UF case
has a usable profile. The script now defaults to that QF_UF selection; optional
`PRIMO_PROFILE_LOGICS` selects a comma-separated list of represented target
logics. The second case remains a recorded timeout, not a completed trace.

GNU gprof's recovered flat/call-graph report attributes 16.14% of its sampled
self time to `SExpr::~SExpr`, 8.66% to syntax-vector growth, 5.51% to reserved-word
lookup, and 2.76% exclusively to `deep_copy`. Term construction and its explicit
continuation scheduler also appear among the main entries. These are sampled
symbols from one diagnostic input, with optimization, instrumentation overhead
and shared-library attribution limits; they are not percentages of production
wall time. The counter sweep separately records 8,510,121 deep-copy nodes among
18,164,282 syntax-node creations on the 19 completed typed target inputs in
each transport.
Together these observations motivate testing subtree moves while retaining
owned command journals and definition bodies. They do not establish a speedup.

The initial report command used gprof's execution-count mode. A separate SLURM
postprocessing job recovered flat and call-graph reports from the retained
`gmon` files with `--flat-profile --graph --demangle`; raw reports remain intact.
The reproducible batch script uses those corrected report options. No profiled
or counter-enabled timing enters the acceptance comparisons.

## Complete probe baseline (29 November 2026)

SLURM array `476039` completed all 64 shards over the frozen 171-script
manifest. The [baseline artifact](../../benchmarks/parser-baseline-probes-20261129.json)
retains per-input medians, median absolute deviations, min/max spread, maximum
process RSS, paired geometric means and raw-row hashes. Each usable pair has
one successful warm-up and five actual successful timed repetitions, with
metrics disabled in Release builds. Separate production solves and model
replay are complete in the production-baseline section below.

Lexer and command processing completed on all 171 scripts in both transports.
Typed processing completed on 159 scripts, including 19 of the 21 frozen target
scripts. Both source baselines time out on the same twelve typed inputs in each
transport: ten required large incremental QF_LRA scripts and two sampled
QF_UFLIA targets. The 12,312 rows contain 12,024 successes, 48 first timeouts
and 240 explicitly skipped repetitions after those failures. There are no
parser errors, crashes or cheap work-check differences. The two missing target
pairs remain exclusions; no replacement input or successful timing is imputed.

Historical/qualified geometric-mean ratios over complete pairs are 0.9065 and
0.9089 for lexing, 0.9129 and 0.9148 for commands, and 0.9452 and 0.9482 for
typed processing (preloaded and streamed input respectively). Thus the
qualified version-aware pipeline has measurable overhead. Historical commands
do not perform the new supported-term grammar validation, and the cheap
work checks do not establish identical grammar work. These numbers establish
the comparison baseline; they are neither an optimization result nor evidence
for promoting a parser path. Separate production-answer and SAT-model
qualification is recorded below; it does not validate a new parser candidate.

### Separate production correctness driver

The original [production correctness driver](https://github.com/primo-solver/primo/blob/7d6d24ca/scripts/check_parser_production.py#L21) consumes a complete solve
measurement, validates its shard/row identities, and compares every observed
SAT/UNSAT answer by input and query index. For failed processes it recovers
complete, delimited response prefixes from retained raw stdout before a later
timeout or truncated response; it stops before output that makes subsequent
query indexing ambiguous. Timing failure status is unchanged. It selects every complete five-trial native profile containing
a SAT query; reference profiles are excluded from model replay. Missing, failed
or unstable profiles remain outside successful timing and model claims.

Before replay it checks each measured native binary and input content hash and
independently counts the script's `check-sat` commands. The existing
`validate_incremental.validate` interpreter then requests each actual live
session model with `--check-model`, preserves the query's scoped context, and
requires direct Dolmen acceptance. A changed answer or nonzero final exit
invalidates the replay. The driver writes parent-row hashes, tool identities,
per-profile/query outcomes and expected-versus-completed coverage in a fresh
correctness directory. Each shard stops at its first model failure and retains
that artifact; partial coverage is never complete qualification.

The [current replay driver](https://github.com/primo-solver/primo/blob/4ef2fb909b932ce8f1d30572ad7988d6b50e0634/scripts/check_parser_production.py) hashes one raw input-byte snapshot and decodes UTF-8
without universal-newline conversion. [`validate_incremental`](https://github.com/primo-solver/primo/blob/4ef2fb909b932ce8f1d30572ad7988d6b50e0634/scripts/validate_incremental.py) preserves those
characters in the retained original, commands sent to the live solver, scoped
contexts, and saved model responses. Its invocation hash therefore identifies
the measured original even with CRLF layout. In particular, CR, LF, and CRLF
inside quoted names must not collapse (SMT-LIB §3.1). The [file-only replay
regression](https://github.com/primo-solver/primo/blob/4ef2fb909b932ce8f1d30572ad7988d6b50e0634/tests/python/test_parser_production.py) checks byte/hash identity and both distinct quoted names.
[`scripts/check_smtlib_newlines.py`](https://github.com/primo-solver/primo/blob/4ef2fb909b932ce8f1d30572ad7988d6b50e0634/scripts/check_smtlib_newlines.py) separately exercises all three layout styles,
the four pinned versions, both policies and both session engines. It retains
reference-solver observations separately. Direct Dolmen checks cover live models
with CRLF layout, default version 2.7, strict policy, and both session engines.

The [SLURM model workflow](https://github.com/primo-solver/primo/blob/7d6d24ca/scripts/slurm_parser_models.sbatch) runs this stage in bounded SLURM shards,
after timing has finished. Its 60-second per-response and independent Dolmen
limits are separate from the original production limit; none of this work
enters production medians or PAR2. Unsupported validator commands, timeouts,
changed answers and invalid models remain explicit blockers or incomplete
coverage. SLURM job `476132` passed 324 existing Python tests and five new
audit/selection regressions. The separate full model replay is recorded below;
tooling qualification alone is not model-validation evidence.

## Production baseline and independent correctness

The [production baseline artifact](../../benchmarks/parser-baseline-production-20261129.json)
records all 171 frozen scripts, with one warm-up and five timed repetitions
at a 30-second child limit, independently of the parser probes. SLURM array
`476109` completed all 64 shards. Historical and qualified Primo each complete
the same 142 scripts; Z3 completes 141. Mean PAR2 is 11.36176, 11.36396 and
11.23897 seconds respectively. Failed and unknown scripts count at twice the
limit, with explicit skipped repetitions retained rather than counted as runs.
The 3,078 rows contain 2,551 successes, 84 actual timeouts, four unknowns and
439 skipped repetitions; there are no crashes or parser errors.

Historical/qualified production geometric mean is 0.99456 on 142 mutually
complete scripts. Z3/qualified is 0.62579 on 133 mutually complete scripts.
These ratios describe their paired successful subsets; solved count and PAR2
retain the failures. Per-input medians, median absolute deviations, min/max
spread and maximum process RSS are in the artifact. This establishes baseline
costs and does not accept any optimization or parser default change.

A separate [query audit workflow](../../scripts/slurm_parser_answer_audit.sbatch)
(job `476258`) checks original input hashes and independently counts queries
before `exit`. All 425 complete input/profile pairs, including all-UNSAT and
reference profiles, match their expected query counts: 150 unique scripts and
1,004 query answers. The raw-stdout audit finds no observed decisive answer
disagreement, including complete response prefixes before later failure.
Unfinished or ambiguous output remains outside that prefix claim.

Separate model array `476151` completed all 64 shards after timing and tooling
qualification. Every selected native SAT input/profile pair was replayed:
192 pairs (96 per native profile) and 364 SAT queries. Each actual live-session
model passed direct Dolmen checking against its scoped context; final solver
exit succeeded. Coverage was joined to the exact parent input, binary and row
hashes, with no missing/duplicate profiles, invalid models, changed answers,
unsupported inputs or solver/validator timeouts. Model work does not enter the
production timings or PAR2, and these checks do not certify UNSAT answers.

## Independent candidates qualified for measurement

The [candidate qualification artifact](../../benchmarks/parser-candidates-qualified-20261129.json)
records four isolated source variants of the qualified tree baseline. None is
merged into the default implementation or accepted on performance grounds.

| Candidate | Source snapshot | Mechanism tested | Full gate / static and references |
| --- | --- | --- | --- |
| [Subtree moves](https://github.com/primo-solver/primo/blob/8392a9e2/src/smtlib/parser.cpp#L129) | `f848114b` | Move assertion/definition payloads from consumed command syntax; durable command/journal/definition ownership remains | `476259` / `476266` |
| [Symbol byte table](https://github.com/primo-solver/primo/blob/ef968311/src/smtlib/lexer.cpp#L36) | `932975db` | Unsigned-byte indexing for simple-symbol membership; this is not the paper's complete category dispatch loop | `476261` / `476263` |
| [Framing scratch reuse](https://github.com/primo-solver/primo/blob/52de6a57/src/smtlib/parser.cpp#L82) | `a622336a` | Retain the explicit framing stack's capacity between complete commands; discard it after terminal parse failure | `476262` / `476264` |
| [Contiguous borrowing/batching](https://github.com/primo-solver/primo/blob/108c3536/src/smtlib/lexer.hpp#L43) | `2fb22a8f` | Borrow immutable input slices in batches of at most 64; materialize owned syntax and stop at command boundaries; streams retain owned single-token parsing | `476260` / `476265` |

Every variant passed 46 Release C++/CLI tests, 324 Python tests, the separate
probe smoke test, 47 ASan tests, two counter-enabled Release tests, and a fresh
1,000 generated alias cases against pinned Z3 (125 per version/policy cell).
There were no fuzz wrong answers, crashes, parser/type errors, timeouts,
unsupported outcomes or reference disagreements. The original
[candidate gate workflow](../../scripts/slurm_parser_candidate_gate.sbatch) runs those stages sequentially
in one SLURM allocation. Qualification builds used the required preparation
helper with `--build-via-slurm`; no solver batch ran locally.

Each variant also has five affected translation units scanned with configured
clang-tidy and advisory include-cleaner, ten processes per variant, all with
zero exit status. Existing enum-width/cold-error-copy suggestions and header
provider hints remain in the logs; these are not warning-free scans. The
hints include public types provided through paired headers and a ranges
algorithm despite its direct `<algorithm>` include. Inspection found no real
unused include, dead helper or blocking diagnostic. The prior 134-unit static
baseline and explicit unchanged-native-source hashes cover the retained source.

Pinned independent fixtures again give 117 matches and the same 15 precisely
triaged admission-policy differences in 132 cases for each variant. All 85
successful paired token streams agree in payload, category and parentheses;
no Primo failure or event mismatch is waived. Source hashes, tool identities,
seeds, resource limits and raw-log hashes are retained in the artifact.
These gates permit timing the fixed variants; they do not establish a speed
improvement or candidate-specific real-corpus model coverage.

## Paired candidate timing in progress

The [measurement-start artifact](../../benchmarks/parser-candidate-measurement-start-20261129.json)
pins six unchanged profiles: the original historical and qualified binaries,
plus the four qualified independent candidates. The
[new allocation wrapper](../../scripts/slurm_parser_candidate_measurement.sbatch)
uses one frozen input per controller, with up to eight controllers active and
a three-hour controller limit. Each controller requests one task and CPU;
the scheduler allocates two logical CPUs, and the affinity-bound child step
uses one CPU. Child limits remain 120 seconds and 8 GiB;
successful pairs still require one warm-up and five actual timed trials.
Every profile runs in the same allocation as its comparison baseline.

The [frozen scheduling permutation](../../benchmarks/parser-candidate-schedule-20261129.json)
puts the predeclared 21 target inputs first, then the remaining 150 inputs.
It changes scheduling only: the manifest, within-input profile rotations,
transports, failure policy and acceptance boundaries remain unchanged.
SLURM smoke job `476270_129` mapped to original input 126 and completed all
216 rows successfully, with 36 complete profile/mode/transport groups and
identical work checks across profiles. That 577-byte input qualifies the
workflow, not a performance claim. The schedule's later wording correction
retains the same permutation; the smoke's original schedule hash remains in
its machine log.

Full probe array `476271` and its audit `476299` have completed. The
[complete probe artifact](../../benchmarks/parser-independent-probes-complete-20261129.json)
replaces the earlier eight-input progress snapshot for comparison purposes.
Candidate decisions still need the required repeat and joint-integration
comparisons below. Production comparisons, separate
validation of every claimed
SAT query/profile and workload counter diagnostics follow the probe timings.
Direct-handler build and qualification during these timings must reserve a
separate node exclusively, using the preparation helper's `--build-node`
option for the build and explicit exclusive placement for later jobs.

The [dependent follow-up pipeline](../../benchmarks/parser-candidate-pipeline-20261129.json)
queues production timing after a full probe audit, then a query/answer audit
before scoped model replay. The new
[probe audit wrapper](../../scripts/slurm_parser_comparison_audit.sbatch)
requires complete shard/configuration identities and stable successful work;
unexpected row statuses or work differences block production. Timeouts and
explicit skipped rows remain exclusions. Its workflow smoke reanalyzed the
12,312 retained baseline rows locally without running a solver.
Production uses the same six native profiles plus pinned Z3, with the original
30-second child limit. Every complete native SAT query/profile is selected
for separate live-session Dolmen replay after production and answer auditing.
Counter-enabled diagnostics also wait for production to finish and never enter
speed ratios. The first production and model stages have since completed, as reported
below. Counter diagnostics and the literal repeat remain separate stages.

## Large-input progress and handler qualification checkpoint

The [large-input progress snapshot](../../benchmarks/parser-large-input-progress-20261129.json)
retains 77 complete, successful baseline/subtree phase pairs in the frozen
large-input band, from 5,662 observed rows. Each admitted pair has a successful
warm-up, five actual timed trials and stable matching work checks. Other phases
or profiles of those inputs may still be running; this is not a full-input or
rollout result. The example with the largest currently complete baseline phase
time is a 259,830,794-byte incremental QF_LRA script,
`hybrid_networks/dist_controller_15_3.inter.ind_k100.smt2`: preloaded command
processing falls from 18.8198 to 11.0896 seconds, with maximum process RSS over
timed trials falling from 612,512 to 569,964 KiB. This phase neither translates
terms nor solves. RSS covers the process lifetime, including allocations outside
the timed interval. The snapshot retains all 77 pairs, including unaffected
lexer differences, rather than reporting only the best example. Absolute time
and RSS on the full large band remain part of the final comparison.

The [direct-handler qualification checkpoint](../../benchmarks/parser-events-checkpoint-qualified-20261129.json)
records isolated source `1b426020`, built by job `476306`. Job `476307` passed
46 Release C++/CLI tests, 325 Python tests, the separate two-backend probe smoke,
47 ASan tests, explicit event CLI matrices in Release and ASan, three diagnostic
tests and a fresh 1,000-case event version/policy gate against pinned Z3.
All 125 cases per version/policy cell passed; every non-pass count is zero.
The [event gate](../../scripts/slurm_parser_events_gate.sbatch) explicitly selects
`--smtlib-parser=events`; its default seed is the checkpoint's `2026112901`,
with an override available for later fresh runs.

The [whole-source review workflow](../../scripts/slurm_parser_events_review.sbatch)
in job `476308` scanned all 136 tracked non-generated C++ translation units
with configured clang-tidy and advisory include-cleaner: 272 processes exited
zero. These are not warning-free logs. Existing enum/layout, parameter, test
and provider suggestions remain, including potential-leak notes in unchanged
tactic/shared-pointer code and external CLI11. New ownership, cleanup, borrow
and include paths were inspected; no new blocking defect was diagnosed. The
ASan leak checks cover the tests, not every possible use of unchanged code.
Pinned fixtures for both `tree` and `events` give 117 matches and the same
15 precisely triaged admission differences in 132 cases per backend, with
zero unresolved differences or waived Primo/event failures.

Workflow smoke `476452_129` completed 288 actual rows and 48 complete groups
over eight fixed profiles, with matching work and expected reported backends.
The 577-byte input qualifies the workflow only. No full headline comparison of
`1b426020` started. Before timing, that source was superseded by
[`3ba18f9b`](https://github.com/primo-solver/primo/blob/3ba18f9b/docs/implementation/parser-events.md),
which shares consumed-payload decoding and symbol-byte membership between the
tree and event choices and omits unused handler ID slots. The standalone source
variants remain independently measured. The combined source has since passed its own fresh qualification, recorded
below; earlier checkpoint gates are not its integration evidence. Stronger event
campaigns, complete production/model evidence and all frozen performance gates
still precede any promotion. Main's accepted C++ implementation is unchanged.


## Completed independent probes and combined-handler qualification

The [complete independent probe comparison](../../benchmarks/parser-independent-probes-complete-20261129.json)
contains all 171 scripts and six fixed profiles. There are 36,072 successful
rows, 144 actual first timeouts and 720 explicit skipped rows; no unexpected
status or successful work difference was found. All profiles complete lexer
and command processing on all inputs in both transports. Typed processing
completes on 159 scripts, including 19 of 21 targets. The same 12 scripts exceed
the typed deadline for each profile and transport; they remain exclusions.

Consumed-payload moves give target command ratios of 0.71096/0.71332 and typed
ratios of 0.89149/0.89718 for preload/stream. On all 31 large scripts, preloaded
command phase medians sum to 121.23296 seconds for qualified tree and 70.81483
for subtree moves, a reduction of 50.41813 seconds. The 20 large scripts with
complete typed pairs sum to 189.02992/181.44252 seconds; the other 11 large
scripts are excluded on deadline. These sums describe the paired phase costs,
not full-corpus solver time. The artifact retains every large-file pair,
per-file spread and process peak RSS, including losses.

Byte membership gives target lexer ratios of 0.89243/0.94392. Scratch reuse
gives incremental command ratios of 0.98272/0.98127, within two percentage
points of no benefit. Accordingly, array `476556` repeats the entire original
six-profile probe comparison once on another identical timing host. It uses
the original runner, profile configuration, manifest, rotations and limits;
the separate eight-profile integration run is not treated as this repeat.
The repeat uses the original wording-only schedule predecessor with the same
permutation. Its audit `476588` precedes production `476589`, query audit
`476590` and scoped model replay `476591`; these dependent stages remain pending.
Borrowing/batching regresses its primary preloaded lexer and command workloads;
no candidate is yet accepted. Production/model guards and the single-repeat
rule remain in force.

The [combined-handler qualification](../../benchmarks/parser-events-combined-qualified-20261129.json)
pins source `3ba18f9b`, with shared consumed-payload decoding and byte membership
in both parser choices and unused handler ID-slot omission in the event path.
Build `476466`, gate `476474`, whole-source review `476475` and workflow smoke
`476476_129` all completed. Fresh checks passed 46 Release C++/CLI tests,
325 Python tests, 47 ASan tests, three diagnostic tests, explicit event CLI
matrices in Release/ASan, and 1,000 event version/policy cases (seed
`2026112902`). All 272 configured/advisory whole-source scan processes exited
zero. The retained advisories have the same limitations described for the
checkpoint above; zero exit is not a warning-free claim. Both backend fixture
comparisons again have 117 matches, 15 precisely triaged admission differences
and zero unresolved differences.

Job `476491` separately passed 3,000 explicit-event version/policy cases at seed
`2026112903`, 375 in each of the eight cells, against pinned Z3. Every non-pass
count is zero. The [version-matrix campaign wrapper](../../scripts/slurm_parser_events_matrix.sbatch)
records that component only: structured supported-logic and real-seed mutation
campaigns remain required before event promotion.

Eight-profile probe array `476486` compares the original six binaries with
same-source `prototype-tree` and `prototype-events`; it runs on a physically
separate timing host. Audit `476524` precedes nine-profile production array
`476541` (adding pinned Z3), query/answer audit `476543`, and scoped model array
`476544`. Separate seven-profile counter diagnostics `476592` wait for the
production query audit; their times never enter speed ratios. The artifact
records submitted configuration hashes and sanitized binary/backend identities.
Model replay uses the already-qualified correctness driver and
selects every complete native SAT query/profile, with the original backend
flags. These queued/running jobs provide no full comparison result yet. The
owned replay journal and definition bodies remain present in both timed paths.
Main's accepted C++ implementation and default parser remain unchanged.


## Real-target event mechanism counters

The [target counter artifact](../../benchmarks/parser-events-target-counters-20261129.json)
records a separate diagnostic run of source `3ba18f9b`, array `476736`, on all
21 frozen target inputs. Each backend runs one counter-enabled typed/preloaded
trial, with no solving. Nineteen input pairs complete with matching cheap
command-work checks; both backends exceed 120 seconds on the same two QF_UFLIA
targets. All 42 rows and exclusions are retained. A separate host keeps this
work outside every headline timing allocation.

Over those 19 pairs, the event path performs 2,111,624 direct applications,
34,378 parallel-let scopes and 304,936 prepared-root commits, and omits
1,065,646 unused ID slots. Thus the handler is used on real target workloads.
Both paths still create 10,230,778 syntax nodes and 576,617 deep-copy nodes;
owned syntax for replay and definitions remains present. Cumulative C++
allocation calls fall from 49,581,520 to 39,281,106, with requested bytes falling
from 4,474,435,873 to 4,212,415,231. These are scoped `operator new` counters,
not all malloc/GMP allocations, peak live memory or RSS. Counts alone establish
neither semantic equivalence nor a timing win; no diagnostic time enters the
performance comparison. The [target diagnostic wrapper](../../scripts/slurm_parser_event_target_counters.sbatch)
uses exactly the first 21 slots of the frozen target-first permutation, with
the source-specific two-profile configuration retained in the raw artifact.


## First independent production and scoped model comparison

The [complete first production/model artifact](../../benchmarks/parser-independent-production-20261129.json)
records array `476300`, query audit `476301` and all 64 model tasks in `476302`.
The seven-profile solve run contains 5,958 successful rows, 192 actual timeouts,
12 unknowns and 1,020 explicitly skipped repetitions. Historical, qualified and
all four independent candidates complete the same 142 of 171 scripts; each
has 27 first timeouts and two unknowns. Z3 completes 141, with 30 first timeouts.
No parser error, crash, successful-work instability or decisive answer
disagreement was observed. Failures remain outside paired ratios and receive
60 seconds in PAR2.

Production geometric-mean ratios against qualified tree are 0.99123 for
subtree moves, 0.99933 for byte membership, 0.99792 for scratch reuse and 0.99923
for borrowing/batching, on 142 complete script pairs each. No required
production stratum exceeds a 1.05 ratio. Qualified mean PAR2 is 11.41602 seconds;
subtree moves give 11.40915. Thus this first solve comparison shows a modest
overall change alongside the larger command-phase savings on large files.
It does not decide the repeat or combined default profile.

The independent command scanner verifies all 993 complete profile/input pairs,
including reference and all-UNSAT profiles: 150 unique scripts and 2,444 query
answers, with zero count mismatch. The raw-stdout prefix audit also finds no
observed decisive disagreement before failed processes terminate. Every
complete native SAT profile is selected for separate live-session replay:
576 input/profile pairs (96 per native) and 1,092 SAT query models all pass
direct Dolmen checking. Parent row/metadata hashes, actual native binary hashes
and flags, original script byte hashes, query indices, answers and scoped
context hashes were joined and checked without missing or duplicate coverage.
The 60-second response/Dolmen limits and 1 GiB validator cap belong to this
separate correctness stage. No model time enters the speed measurements, and
these checks do not certify UNSAT or unfinished scripts. The original literal
repeat and its production/model stages remain required before their decisions.

## Tree-only integration qualification and comparison

The [tree-combination qualification artifact](../../benchmarks/parser-tree-combined-qualified-20261129.json)
pins two source variants prepared from main `6b70f6e2`:
[`08484bc2`](https://github.com/primo-solver/primo/blob/08484bc2/docs/implementation/frontend.md#L176)
combines consumed-payload moves and byte membership;
[`846525f6`](https://github.com/primo-solver/primo/blob/846525f6/docs/implementation/frontend.md#L176)
also retains the framing stack's capacity. Their CLI, session, frontend, core,
SAT and theory sources are byte-identical to that accepted baseline. They
contain no event backend flag or preparation/generation machinery. This makes
them distinct implementations from the tree arm of the event prototype.

Both combinations pass 46 Release C++/CLI tests, 331 Python tests, the manual
probe smoke, 47 ASan tests, two counter-enabled tests and fresh 1,000-case
version/policy gates against pinned Z3, with every non-pass count zero.
Whole-source reviews scan all 135 C++ translation units twice each (270
configured/advisory processes per variant), all with zero exit. The retained
logs contain baseline suggestions and test/provider hints; they are not
warning-free. Borrow/destruction/resource paths and changed code were reviewed
without a new blocking defect. Each reference comparison has 117 matches,
15 precisely triaged admission differences and zero unresolved differences.

Workflow smoke `476805_129` completes 144 actual rows and 24 complete groups,
with matching work and the legacy six-argument probe API, on the same 577-byte
input used to check the earlier workflows. Full array `476948` now compares
historical, qualified, `tree-pair` and `tree-triple` on all 171 frozen inputs,
using the same phases, transports, warm-up/five-trial rule and resource limits.
Audit `476971` precedes five-profile production `476972` (adding Z3), query audit
`476973`, every claimed SAT profile/model replay `476974`, and separate
three-profile diagnostics `476976`. Configuration and native binary hashes were
frozen and rechecked after qualification. These running/dependent jobs are not
a completed comparison or default promotion; individual results cannot qualify
the combinations.


## Independent mechanism diagnostics on the complete manifest

The [independent counter artifact](../../benchmarks/parser-independent-counters-20261129.json)
records the separate Release-ON array `476303`: all 171 inputs, five profiles,
three phases and both transports, one actual counter trial each. The 5,130
rows contain 5,010 successes and 120 typed timeouts. Successful and excluded
input sets match across profiles for each phase/transport, and successful cheap
work checks agree. No diagnostic time enters performance ratios.

On all 21 target inputs with preloaded command parsing, subtree transfer removes
all 9,401,381 decoder deep-copy nodes and reduces scoped C++ allocation calls
from 25,567,794 to 14,724,661. Durable semantic syntax still uses its normal
ownership in typed processing. The byte-membership variant records 25,058,138
symbol-membership lookups in preloaded lexer runs on all 21 targets. In command
parsing over all 38 incremental inputs, the scratch variant records 445,596
framing calls starting with retained capacity in each transport separately,
including EOF calls when applicable.

In preloaded lexer runs on all 21 targets, contiguous borrowing handles
15,284,773 borrowed and 33 owned fallback tokens in 238,835 nonempty batches,
totaling 15,284,806 tokens. On that same workload, the ordinary path
records one counter increment per non-EOF token return, also 15,284,806;
EOF calls are excluded. Its scoped allocation
count is only 171 for that workload, yet the first timing comparison regresses
its target lexer and command phases. Mechanism counters do not establish a
speedup. Missing counters in older probe schemas are explicitly unmeasured,
not zero; nesting and process peak RSS use maxima, and requested C++ bytes
are cumulative rather than peak live memory or all malloc/GMP activity.

The standard-library [counter reader](../../scripts/summarize_parser_counters.py)
validates complete shard/configuration identities and one-trial coverage before
forming these summaries. Its output reproduces all 750 retained group records
byte for byte; it reads result files and launches no solver.


## Event primary target outcome

The [complete primary-target result](../../benchmarks/parser-events-primary-decision-20261129.json)
contains all 21 predeclared target inputs from array `476486`. Nineteen have
complete successful warm-up/five-trial typed pairs in both transports; the same
two QF_UFLIA inputs time out in candidate and controls and remain exclusions.
Event/qualified-tree geometric-mean ratios are 0.96124 preloaded and 0.96287
streamed. Both fail the frozen 0.90 threshold by more than two percentage
points, so this is not a borderline event result requiring another comparison.
The context comparison against the same-source tree path gives 1.06315/1.06524;
that control ratio is not a redefinition of the frozen primary baseline.

The completed primary condition rules out event promotion, regardless of
remaining secondary guards. Production array `476541` is held while the full
171-input probe run and audit `476524` finish unchanged. No event production
SAT result or real-corpus model coverage is claimed. Its structured-logic and
real-seed campaigns are pre-promotion requirements, not evidence needed to
reject this source on the failed primary gate. The supported tree remains the default. The final full-probe outcome,
secondary-job closeout and archival of the isolated implementation follow
separately; the independent repeat and tree-only integration pipelines continue.

## Complete tree-only parser measurements

The [complete tree-only probe artifact](../../benchmarks/parser-tree-probes-complete-20261129.json)
records all 171 tasks in `476948` and audit `476971`: 24,048 successful rows,
96 actual timeouts and 480 explicit skipped repetitions, with zero successful
work differences. Every profile completes lexer and command parsing on all
171 scripts in both transports. Typed processing completes on the same 159
scripts, including 19 of 21 targets; the same 12 deadline exclusions remain.
Neither isolated results nor multiplied ratios substitute for this joint run.

Against qualified tree, the pair's target command ratios are 0.68665/0.69149
and typed ratios 0.88537/0.89116, for preload/stream. The triple gives command
ratios 0.66857/0.67581 and typed ratios 0.88061/0.88582. Neither combination
exceeds the 1.05 geometric-mean guard in any represented required parser
stratum. On all 38 incremental scripts, triple/pair command ratios are
0.97810/0.97686: the retained framing resource has a measured additional effect.
The 10% typed threshold is the frozen event-promotion criterion; ordinary tree
mechanisms retain their own workload-benefit and regression requirements.

For all 31 large files, triple preloaded command medians sum to 65.22246 seconds
against 119.69514 for qualified tree, saving 54.47268 seconds of paired command
phase cost. On the 456,430,472-byte `fisher_ring_20_3.inter.ind_k100.smt2`, the
command median changes from 37.6136 to 18.5164 seconds, and the maximum timed
process RSS from 1,108,648 to 1,016,204 KiB. That file's typed phase exceeds the
deadline in both profiles. Among the 20 large files with complete typed pairs,
preloaded typed medians sum to 182.41894/178.20487 seconds; the other 11 large
files remain exclusions. Thus command savings on huge files must not be
presented as equivalent end-to-end solver savings. The artifact keeps every
large pair, per-file spread, peak RSS and exclusion. Sums are paired phase
medians, not corpus wall time; process RSS is never summed.

Production `476972`, query audit `476973`, all claimed SAT models `476974` and
separate diagnostics `476976` still precede adoption. The supported main source
has not adopted either combination from this measurement alone.

## Complete event rejection and secondary-job closeout

The [full event rejection artifact](../../benchmarks/parser-events-rejected-complete-20261129.json)
records all 171 inputs in array `476486` and successful audit `476524`. Across
eight profiles, the 49,248 rows contain 48,096 successes, 192 actual timeouts
and 960 explicitly skipped repetitions. No unexpected status, unstable
successful work or cross-profile work difference was found. Lexer and command
phases complete on all inputs; typed processing completes on the same 159
scripts, including the same 19 targets. All failures and large-file phase/RSS
pairs remain in the artifact.

The full comparison reproduces the completed primary decision: event/qualified
typed target ratios are 0.96124/0.96287, failing the required 0.90 in both
transports by more than two percentage points. Same-source tree context stays
1.06315/1.06524. The required
native UF incremental seed group also regresses in typed processing, with
ratios 1.09030/1.07551 on all ten inputs. There is no borderline repeat or
change of baseline. The prototype is rejected; its isolated source, design, qualified tests, mechanism
counters and complete parser evidence remain available in history. The
supported source adopts no event implementation, preparation API or backend
option.

After audit completion, production `476541`, query audit `476543`, model replay
`476544` and further diagnostics `476592` were canceled before allocation,
with zero elapsed time. The raw scheduler capture and closeout proof are
retained and hashed. No event production performance, solved count, PAR2 or
real-corpus SAT model validation is claimed. Structured-logic and real-seed
mutation campaigns were conditional on promotion and were not run for this
rejected source; the separately passed 3,000-case version matrix does not
replace them. Ordinary tree integration and its complete production/model
guards are a separate decision.

## Complete joint tree solving and SAT-model validation

The [joint production/model artifact](../../benchmarks/parser-tree-production-20261129.json)
records all 171 solve tasks in `476972`, query audit `476973` and all 64 model
tasks in `476974`, each completed with exit zero. The 5,130 production rows
contain 4,254 successes, 138 actual timeouts, eight unknowns and 730 explicitly
skipped repetitions. All four native profiles complete the same 142 scripts;
each has 27 first timeouts and two unknowns. Z3 completes 141, with 30 first
timeouts. No successful work difference or observed decisive answer disagreement
was found. Failures remain excluded from paired ratios and incur 60 seconds
in PAR2.

Pair/qualified and triple/qualified production geometric-mean ratios are
0.99303 and 0.99071 on all 142 complete pairs. No required production stratum
exceeds 1.05. Qualified mean PAR2 is 11.41023 seconds, pair 11.40312 and triple
11.40095. Thus the joint solve result is modest, alongside the larger command
savings already recorded for large files; the solved count is unchanged.

The independent scanner verifies 709 complete profile/input pairs, 150 unique
scripts and 1,724 query answers, with zero query-count mismatch. Decisive raw
stdout prefixes before failed exits also show no observed disagreement.
Separate live-session model replay directly validates all 384 complete native
SAT input/profile pairs, 96 per profile, and 728 SAT query models with Dolmen.
The triple's 182 actual SAT models all pass. Native binary hashes and flags,
all production-parent identities, original script bytes, query indices, answers
and scoped context hashes are joined without missing or duplicate coverage.
These checks do not certify UNSAT or unfinished scripts. Model-checking time
does not enter production ratios or PAR2.

The literal independent repeat, final source checks and combined diagnostic
closeout remain separate from this complete joint production/model result.

## Literal independent repeat: complete result and decisions

The [complete repeated probes](../../benchmarks/parser-independent-repeat-probes-20261129.json)
and [repeated production/models](../../benchmarks/parser-independent-repeat-production-20261129.json)
close the single prescribed repeat. All 171 shard metadata records match the
first run except actual job, host, CPU affinity and child CPU. Every ordered
input/mode/transport/profile/warm-up/trial coordinate also matches. Driver,
configuration, binaries, limits, input hashes and profile rotations are
unchanged. The separate eight-profile event comparison and four-profile joint
tree comparison are not substituted for this literal repeat.

The 36,936 probe rows again contain 36,072 successes, 144 actual timeouts and
720 explicit skipped repetitions, with zero successful work difference. All
171 inputs complete lexer/commands in both transports, and the same 159
complete typed processing, including 19 of 21 targets. On the repeated frozen
workloads, the ratios against qualified tree are:

| Mechanism and workload | Preload | Stream | Decision |
| --- | ---: | ---: | --- |
| Payload transfer, target commands (21) | 0.71196 | 0.71465 | Retain for integration |
| Payload transfer, target typed (19 complete pairs) | 0.89298 | 0.89867 | Retain for integration |
| Byte membership, target lexer (21) | 0.90125 | 0.94639 | Retain for integration |
| Framing capacity, incremental commands (38) | 0.98306 | 0.98150 | Retain for integration |

All primary subtree workloads, including incremental command/typed processing,
improve in both measurements. These three mechanisms pass every required
parser and production stratum in both measurements. Scratch's original
borderline result has its prescribed whole-comparison repeat; results are
neither pooled nor repeated again to rescue a failure. Borrow/batch instead
has repeated preloaded target lexer/command/typed ratios of
1.04809/1.04243/1.01500, and 26 required parser-group regressions above 1.05.
It is rejected despite its allocation reduction. Its source remains isolated.

Repeated production again has 5,958 successful rows, 192 actual timeouts,
12 unknowns and 1,020 explicit skips. Every native completes the same 142
scripts and Z3 completes 141. Production geometric-mean ratios are 0.99175
for subtree, 0.99933 for byte membership, 0.99806 for scratch and 0.99989 for
borrowing; no required production stratum exceeds 1.05. Qualified mean PAR2 is
11.41367 seconds, against 11.40595/11.41065/11.40737/11.40913 respectively.
The query audit verifies 993 complete profile/input pairs, 150 unique originals
and 2,444 answers with zero count mismatch or observed decisive disagreement.
All 576 native SAT profiles and 1,092 actual SAT query models pass separate
direct Dolmen checking with complete parent/binary/flag/original/context joins.
These checks do not certify UNSAT or unfinished scripts, and no validation
time enters the solve comparison.

Jobs `476556`/`476588` cover probes/audit, `476589`/`476590` production/query
audit, and `476591` all 64 model tasks. All completed with exit zero. The
ordinary tree combination has its own complete joint comparison and model
validation; its benefit is not inferred by multiplying independent ratios.
Final source integration and diagnostic closeout are recorded separately.


## Ordinary tree integration and source qualification

The [integration decision](../../benchmarks/parser-tree-integration-decision-20261129.json)
retains the three-change ordinary tree implementation measured as `846525f6`.
All independent primary workloads improve in both original and literal-repeat
measurements; all required parser and production strata pass. The separate
joint run confirms target typed ratios 0.88061/0.88582 and production ratio
0.99071, unchanged 142 solved scripts, and direct validation of all 182 SAT
models for this profile. These are the recorded measurements of that source,
not invented timings for a later version banner. Borrow/batch and event
implementations remain isolated; supported source has no event backend option,
preparation API or generic event-handler machinery.

The [fresh integration qualification](../../benchmarks/parser-tree-integration-qualified-20261129.json)
uses staged source `eddb4ebe`: build `477634`, gate `477659` and whole-source
review `477662` all completed with exit zero. It passes 46 Release C++/CLI,
331 Python and 47 ASan tests, the manual probe smoke, two counter-enabled tests,
and a fresh 1,000-case version/policy gate at seed `20261129`, 125 per cell.
All 135 C++ translation units have configured and advisory scans, 270 processes
with zero exit. The reference comparison has 117 matches, 15 precisely triaged
admission differences and zero unresolved differences. Retained baseline and
provider/test advisories were inspected; zero exit is not a warning-free claim.
The explicit `<cstddef>` test provider removes its previous include hint.
Clean-build future-mtime warnings are retained as a cluster-filesystem advisory.

All 198 runtime, build and probe files match measured `846525f6` byte for byte.
The only additional test change is that direct header include; the review
wrapper removes an unused Python local. Integrated source matches qualified
`eddb4ebe` across those files, the parser unit and the review wrapper. The
[frontend representation](../implementation/frontend.md#parser-resources)
describes ownership, destruction order, resource costs, counters and the
ordinary subset motivated by Onderka et al. The lexer still returns owned
tokens and interactive parsing still stops at the command boundary. Journals
and definition bodies retain owned syntax. Parallel `let` right-hand sides use
the outer environment before the body sees the new scope; the numeric nested
example gives 11 in the version/policy CLI matrix.

The actual adoption commit will receive its own fresh SLURM version/policy
fuzz execution in a new workspace. Combined counter array `476976` is still
closing; after all headline timing/model stages ended its concurrency increased
from eight to sixteen, with input selection, native binaries and per-process
limits unchanged. Those diagnostics provide mechanism counts and never enter
speed ratios. Their final coverage, the adoption-commit gate and source-history
retention closeout remain required before declaring the task complete.


## Final verification and archival closeout

The [adoption-commit gate](../../benchmarks/parser-adopted-tree-fuzz-20261129.json)
qualifies native `55daf321` itself. Required-helper SLURM build `478272`
completes in 2 minutes 21 seconds, with Release `-O3 -DNDEBUG`, parser metrics
off and pinned CaDiCaL. Job `478289` then passes 1,000 fresh generated
version/policy cases at seed `20261129`, 125 per cell, against pinned Z3.
Wrong answers, crashes, parser/type errors, timeouts, unsupported outcomes,
process errors, unknowns and reference disagreements are all zero. The actual
native hash, version preflight, command templates, build settings and case CSV
are retained. This closes the pending adoption-commit check; the earlier full
suite/ASan/static/reference results describe byte-identical staged code.

The [combined diagnostic closeout](../../benchmarks/parser-tree-counters-complete-20261129.json)
contains all 171 inputs and three Release-ON profiles: 3,078 actual one-trial
rows, 3,006 successes and 72 typed timeouts, with 450 group summaries. The
successful/excluded input sets match across profiles for every phase and
transport. Lexer and command phases complete on all inputs; typed processing
has the same 159 successes and 12 deadline exclusions. The standard-library
counter reader validates identities, coverage and successful work before
summarizing. Missing older instrumentation stays unmeasured/null.

On all 21 targets in preloaded command parsing, qualified/triple deep-copy
nodes change from 9,401,381 to zero, scoped C++ allocation calls from 25,567,794
to 12,916,515, and cumulative requested bytes from 3,815,326,790 to
1,897,247,374. On the 19 successful preloaded typed targets, triple still has
576,617 deep-copy nodes: durable journal and definition syntax remains owned.
The triple records 25,058,138 symbol-membership lookups in preloaded lexer
runs on all 21 targets. Its command framing reuse count on all 38 incremental
inputs is 445,596 in each transport separately, including applicable EOF calls.
These are mechanism counts, not all malloc/GMP activity, peak live heap or a
replacement for the frozen speed measurements. Process peak RSS and nesting
use maxima, never sums.

Diagnostic concurrency increases from eight to sixteen after all headline
timing/model jobs end. The pre-update controller snapshot gives local time
22:06:07 from active start time plus runtime, after the latest predecessor end
at 22:05:23. Source, inputs, per-process CPU/memory/timeout limits and completed
rows remain unchanged. No diagnostic time enters parser or solve ratios.

Archival merge `a94ec103` retains 19 isolated source heads, including rejected
and superseded prototypes. Its Git tree is exactly the tree of `55daf321`:
no rejected implementation, option, test or documentation content is adopted.
All required measured, qualified and cited isolated source commits are now
ancestors. The closeout that followed only recorded documentation and evidence. The
[integration decision](../../benchmarks/parser-tree-integration-decision-20261129.json)
has no pending acceptance criterion: the three ordinary tree mechanisms are
retained, borrowing/batching and events are rejected, and the qualified pair
is the retained two-mechanism subset of the selected triple. Commits remain
local; no push was performed.

## Review corrections and newline regression

The [review-correction artifact](../../benchmarks/parser-review-fixes-20261130.json)
records source `4ef2fb90`: replay preserves raw CR/LF input contents, session
dispatch keeps the model string produced by the single timed serializer, and
production timing ends at child reaping rather than supervisor shutdown. The
native lexer required no correction. A regression fails against the former
Python replay driver because its universal-newline conversion merges quoted
names; the corrected driver preserves the original bytes and hash.
A debugger call-count probe compares native `55daf321` with `4ef2fb90`:
model serialization falls from two calls to one per SAT query in both session
engines. This is a count of work, not a runtime comparison.

SLURM qualification passes 46 Release C++ tests, 336 Python tests, 47 ASan tests,
two diagnostic tests, and a fresh 1,000-case version/policy fuzz gate against
pinned Z3. Each of the eight version/policy cells passes 125 cases; wrong
answers, crashes, parser/type errors, timeouts, unsupported cases and reference
disagreements are all zero. All 270 static scans across 135 translation units
finish successfully. Comparing advisory signatures against the previous
whole-tree review finds one new direct-include warning; the follow-up adds
the required header. Both strict syntax checks pass and the preprocessed
solver code is identical before and after that include-only cleanup. Other
advisories remain recorded rather than being described as a warning-free tree.

The newline fixture passes all 48 native combinations: three layout styles,
four revisions, two policies and two session engines. Its query sequence is
SAT, UNSAT in a pushed contradictory scope, then SAT after pop. Four actual SAT
models from strict 2.7 rebuild/assumptions replay pass direct Dolmen checking;
retained originals, scoped contexts and responses preserve the quoted names.
These checks cover the corner case, not a new full-corpus model evaluation.

Pinned Z3 5.1.0 and cvc5 1.3.4 pass all three layouts. OpenSMT 2.9.2 passes
the quoted-name fixture with LF layout but rejects CRLF and CR layout. A minimal
two-command script without quoted names reproduces both rejections at the
first CR; the artifact classifies them as reference parser limitations rather
than native failures. All three tools accept the LF-layout fixture containing
literal CR, LF and CRLF in quoted names. No new production runtime, PAR2 or
throughput improvement is claimed from these correctness checks.
