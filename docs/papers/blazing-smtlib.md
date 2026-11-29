# SMT-LIB parsing: speed and version conformance

**Status: paper and source audit; version selection and the optimizations below
are proposals.** No parser behavior changes or new measurements accompany this
note. The audit uses Primo revision `fcc274c2`.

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
and change logs, plus §3.11.3/§4.2.9 in 2.6 and 2.7.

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

## Proposed CLI and ownership contract

Introduce `--smtlib-version=auto|2.0|2.5|2.6|2.7`, with `auto` as the proposed
default. This is a language selector, separate from binary `--version` and solver
profiles. The spelling and policy below are a design recommendation, not an
available option or a promise of complete support for any listed version.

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
The {source}`parser corpus walker <tests/parser_corpus.cpp#L29-L72>` currently
continues after `exit`, unlike the production CLI; make that difference explicit
when comparing command hashes. Its generic
S-expression traversal is not a full SMT-LIB term-grammar validator.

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
cost, or materially regresses another required stratum. No SLURM SSH route was
supplied for this audit, so there are no new jobs, timings, fuzz results or
run-log entries. Performance ranking and version-selector implementation remain
follow-up work; the source findings above do not depend on those experiments.

## Sources and implementation status

The paper supplies implementation ideas and syntax-proof boundaries; the four
official specification revisions supply conformance requirements. Primo's
command streaming, explicit syntax/translation stacks and owned replay journal
are already implemented independently. Batched zero-copy dispatch, version
selection, a strict conformance profile and direct syntax handlers are **not
implemented** by this note. A Rust FFI replacement and a Lean port are deferred:
first measure the C++ frontend and repair its version contract within the
existing layer boundaries.
