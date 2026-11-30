# Frontend: syntax, names, and typed terms

The frontend turns each supported SMT-LIB command into typed core terms.
The parser recognizes syntax; `Frontend` resolves names and checks sorts;
`SmtSession` decides whether the command is legal in the current session.
The SMT layer translates these terms into SAT literals and clauses and passes
theory literals to theory solvers. Neither interface exposes parser nodes;
the SAT backend does not inspect core terms.

## Representation and ownership

| Owner | State and lifetime |
| --- | --- |
| {parsersource}`Parser <src/smtlib/parser.hpp>` | Owns a copy of string input, or borrows an input stream, plus `InputLanguage` state and a private framing-capacity owner. The parser cannot be copied. The stream must remain alive while parsing. |
| {parsersource}`Lexer <src/smtlib/lexer.hpp>` | Borrows input storage or a stream buffer; each returned token owns its text and byte offset. |
| {parsersource}`SExpr <src/smtlib/ast.hpp>` and {parsersource}`Command <src/smtlib/commands.hpp>` | Own syntax, including lexical category and canonical symbol text. Session journal entries own commands. |
| {parsersource}`Frontend <src/smt/frontend.hpp>` | Owns the symbol table, term manager, definition bodies, binding environments, and scope trails through its implementation object. |
| {parsersource}`TermBuilder <src/smt/frontend.cpp#L57>` | Translates syntax during a command using an explicit work stack. Its syntax references do not escape that translation. Results are manager-owned `TermId`s. |

Term creation goes through `TermManager`; the [core chapter](core.md) explains
identity, hash-consing, and storage invalidation. The frontend returns IDs, not
borrowed references into a growing term vector. A term ID remains meaningful
only with its owning manager. Replaying a session can create a different manager
and different IDs for the same input text.

## Reading a command from a live stream

{parsersource}`TokenSExprParser::parse_one <src/smtlib/parser.cpp#L25-L75>` keeps
one frame per open parenthesis. Closing a list moves its elements into an
`SExpr`; closing the outer list returns the command immediately. It does not
request the next token first. This matters for an interactive client that sends
`(check-sat)` and waits for the answer before sending more bytes.

The {parsersource}`CLI loop <src/main.cpp#L93>` parses one command, passes it
to the session, prints its response, and flushes output. There is no separate
framing parser. A truncated list or quoted token is a syntax error; clean EOF
between commands ends input. Parsing uses space proportional to the syntax
being retained and explicit nesting frames, rather than C++ recursion per list.
This does not establish stack safety for every later solver operation.

## Names and lexical categories

The {parsersource}`lexer <src/smtlib/lexer.cpp>` distinguishes symbols, reserved
syntax, numerals, decimals, strings, keywords, and binary/hexadecimal tokens.
Recognizing a token does not mean its theory is supported: bit-vector literals
can be lexed while bit-vector solving remains unsupported.

`gate` and `|gate|` have the same canonical name. In contrast, numeral `12`
and symbol `|12|` retain different categories. Similarly, quoted `|let|` is a
name, not the binding construct. Symbol lookup must use both the grammatical
role and the canonical name; removing delimiters without preserving category
would conflate these cases.

CR, LF, and CRLF inside a quoted name remain distinct character sequences;
the lexer removes only the enclosing pipes. SMT-LIB §3.1 permits these
characters in quoted symbols and, since 2.5, string literals. Whitespace
outside quoted tokens separates tokens; it does not justify normalizing their
contents. The [parser regression](https://github.com/primo-solver/primo/blob/4ef2fb909b932ce8f1d30572ad7988d6b50e0634/tests/unit/smtlib_parser_tests.cpp) checks memory and stream input under every
pinned version and policy. [Session tests](https://github.com/primo-solver/primo/blob/4ef2fb909b932ce8f1d30572ad7988d6b50e0634/tests/unit/smt_session_tests.cpp) give the three names different Boolean
constraints and check SAT, a scoped contradiction, and SAT after pop.

The implemented compatibility policy accepts commas in simple names and literal
backslashes/control bytes inside quoted names. A backslash does not escape a
closing pipe. It rejects leading-zero numerals and decimal integer parts,
and recognizes TAB, LF, CR, and space as whitespace. Comments end at LF or CR.
These choices are explicit extensions or restrictions, not a claim of complete
SMT-LIB conformance. UTF-8 well-formedness is not separately checked.

{parsersource}`ParserOptions, LanguagePolicy and InputLanguage <src/smtlib/language.hpp>`
separate input policy from solver tuning. An absent pinned version means auto,
initially 2.7. The parser preserves a typed `SetVersion` command, validates its
position and exact decimal spelling, then updates lexer policy after consuming
the closing parenthesis. It never lexes the next command under the old policy.
The selected version governs string escaping, reserved vocabulary and metadata
lists. `next_command()` returns no more commands after `exit` or a parsing error.
The [version contract](../papers/blazing-smtlib.md) pins the specification hashes
and the qualification obligations. The resource representation below describes the integrated ordinary tree parser;
its measured comparison and qualification evidence are linked there.

{parsersource}`Syntax validation <src/smtlib/syntax.cpp>` traverses immutable syntax
with an explicit task stack before term construction. Its tasks distinguish
terms, sorts, identifiers and qualified identifiers. It checks binder and
annotation shape and identifies valid unsupported structured/indexed forms.
Strict policy additionally checks canonical declaration names and duplicate
parallel-let bindings. Metadata-list traversal is separate from term traversal.
The parser and frontend retain owned syntax; validation constructs no core terms.
Version/strict checks within this fragment have Release, ASan, generated-input
and independent-fixture evidence in the [run ledger](https://github.com/primo-solver/primo/blob/dfde828f/docs/run-log.json). This is
not evidence of complete SMT-LIB support. In particular, the frontend still does not implement maps,
datatypes, structured sorts or recursive definitions.

{parsersource}`Attribute validation <src/smtlib/attributes.hpp>` checks the generic
keyword/value grammar for metadata and annotations. Accepting an annotation's
syntax does not implement its semantics: named assertions do not provide an
unsat-core service. Quantifier patterns have the limited role described in
[quantifiers](quantifiers.md).

## Binding and definition expansion

{bindingsource}`Local lookup <src/smt/frontend.cpp#L312>` searches visible
binding scopes before global declarations. Each binding records its term or
binder level. Quantified variables become the indexed representation described
in [quantifiers](quantifiers.md#what-a-de-bruijn-index-means).

### Indexed lexical bindings

This section is Primo's original design note and implementation checklist for
the index that replaces the measured scope-chain baseline. It is an ordinary hash-table and
undo-trail representation, not a claimed implementation of a paper's optimized
algorithm. SMT-LIB's binding semantics remain the specification cited below.

{bindingsource}`Frontend::Implementation <src/smt/frontend.cpp#L120>` owns a
name-to-trail-position hash table, a flat
trail of binding entries, and a vector of scope-start positions. Each
{bindingsource}`BindingEntry <src/smt/frontend.cpp#L533>` owns its name and binding payload, its scope number, and the preceding position
for that name (or an absent sentinel). Positions are numeric indices, not
references into a growing vector. A payload holds a manager-owned `TermId` and
its construction depth, or a quantified variable's sort and binder level.

The implementation obligations are:

- Entering a scope records the current trail size. Installing a name appends
  an entry and replaces that name's index position. Exiting a scope undoes its
  entries in reverse order, restoring the preceding index position or removing
  the name. The index always identifies each name's newest active entry.
- Lookup performs one index query. A definition's visibility boundary is a
  scope number: an indexed entry below it is invisible. All older entries for
  that name are also below the boundary, so lookup needs no backward search.
- All `let` right-hand sides are translated before installing the new scope.
  Shadowing and compatibility-mode duplicate names retain the last binding;
  strict syntax validation still rejects duplicate `let` names.
- Lookup copies the binding payload before any term-creating operation. Existing
  quantifier-level adjustment and capture avoidance remain unchanged.
- A failed top-level translation unwinds newly installed binding scopes and
  definition visibility barriers and restores the incoming quantifier depth.
  No index entry may outlive its trail entry.
- Installation and removal take expected amortized constant time per binding;
  lookup takes expected constant time in active scope depth, plus the existing
  cost of shifting a bound term. Hashing still depends on name length and hash
  collisions retain `unordered_map`'s worst-case behavior. Space is linear in
  peak active bindings, distinct active names, scopes, and stored name bytes;
  vector and hash-table
  capacity can be reused after scopes exit.

The {bindingsource}`frontend tests <tests/unit/quantifier_frontend_tests.cpp>`
cover parallel RHS evaluation, nested shadowing and restoration,
quoted aliases, compatibility duplicates, nested definition barriers, quantified
values/patterns, and recovery after a rejected translation. The
{bindingsource}`syntax tests <tests/unit/smtlib_parser_tests.cpp#L644>` check
strict duplicate rejection. The optional
{bindingsource}`measurement sink <src/smtlib/parser_metrics.hpp>` counts binding
lookups, index queries, scope installations,
and maximum scope depth. A deep global-name probe checks one index query
per lookup regardless of nesting depth. Metrics are compiled out of timing
builds. Paired non-incremental measurements must retain identical completed
work; full-solver correctness and model checks remain separate from timing.

### Let bindings

`let` is resolved during term construction; it does not introduce a core term
node. At the same quantifier depth, a use of a bound name reuses the stored
`TermId`. Inside additional quantifiers, lookup adjusts bound-variable indices;
that adjustment can create new hash-consed terms through the term manager.
The local lookup above implements these scope and index rules.

`let` is parallel: every right-hand side is built before the new bindings become
visible. For example, with global `a`, `(let ((a true) (b a)) b)` denotes the
global `a`, not `true`. In compatibility mode, duplicate names in one `let` use
the last-binding-wins extension; strict mode rejects them. All their right-hand
sides use the outer environment. Thus `(let ((x 10)) (let ((x 1) (y x)) (+ x y)))`
denotes 11: the inner `y` uses the outer `x`, while the body uses inner `x = 1`.
The [version/strict CLI regression](https://github.com/primo-solver/primo/blob/eddb4ebe/tests/smtlib_versions.py#L38)
checks this in all four versions and both policies. See {parsersource}`dispatch_let <src/smt/frontend.cpp#L780>`.

### Definition expansion

A parameterized `define-fun` stores its body syntax and parameter sorts. Primo
requires unique formal names in both policies as a retained restriction of this
macro fragment; this is separate from legal repeated quantified variables.
Arguments are translated in the caller's environment, then the definition body
is translated with only its own parameters and body-local bindings visible.
{parsersource}`Definition expansion <src/smt/frontend.cpp#L1156>` records a
visibility boundary so caller-local names cannot capture free names in the body.
Consider:

```lisp
(set-logic QF_UF)
(declare-const a Bool)
(define-fun f ((x Bool)) Bool a)
(assert (not a))
(assert (let ((a true)) (f a)))
(check-sat)
```

The argument to `f` is `true`, but its body still denotes global `a`. The last
two assertions therefore require both `not a` and `a`: the answer is `unsat`.
The existing {parsersource}`lexical-binding regression
<tests/unit/smt_session_tests.cpp#L672>` exercises this distinction.

{parsersource}`Nullary definitions <src/smt/frontend.cpp#L436>` are compiled
once per frontend generation and reused by ID. Their generated side assertions
are retained with the compiled result and replayed when needed. Scope rollback
also rolls back the record of already-emitted side assertions; otherwise a later
use could reuse an auxiliary whose defining constraint was popped.

The session validates parameterized definitions immediately. Rebuild mode uses
an isolated frontend so checking an unused definition does not alter query term
numbering. Assumptions mode validates in the persistent frontend using fresh
internal parameters. Recursive definitions, duplicate formal parameters, and
wrong argument/result sorts are rejected.

## Type checking and conversion

The frontend resolves declared sorts and function signatures before calling
typed core constructors. Assertions must have sort `Bool`. Function application
checks argument count and sorts; equality requires compatible operands.
Chained comparisons become conjunctions of adjacent comparisons. `distinct`
uses pairwise disequalities, which can create quadratically many pairs.

Arithmetic syntax is limited to the supported linear fragment: multiplication
requires a literal coefficient and Real division requires a nonzero literal
divisor. Integer `div`, `mod`, and `abs` reach the
[extended-term transformations](preprocessing.md); parsing them does not add
nonlinear arithmetic support. General mixed Int/Real input is not admitted.

Term construction may also create Boolean argument proxies and side assertions.
The [EUF explanation](euf.md#connecting-boolean-terms-to-sat) describes their
meaning; [preprocessing](preprocessing.md) owns the later transformations.

## Failures and limitations

Lexical errors report byte offsets; many command-shape diagnostics use offset
zero. The stream interface does not distinguish every device-level I/O failure
from EOF. There is no recovery after a malformed command.

The distinction between `unsupported`, a terminating command error, and a
solver's `unknown` belongs to the [session interface](sessions.md#responses).
In particular, an `UnsupportedInput` exception during translation is caught as
a session error; the exception's C++ name is not itself the wire response.

## Parser resources

The ordinary tree parser combines consumed-payload moves, byte membership
and framing-capacity reuse. The independent comparison and its prescribed
literal repeat retain all three mechanisms; the joint tree comparison measures
them together. The [joint production/model result](../../benchmarks/parser-tree-production-20261129.json)
has the same 142 solved scripts, no required production-stratum regression and
all 182 SAT models of this profile directly checked. These are modest overall
solve changes alongside larger command-phase savings on large inputs.

`Parser::next_command` exclusively owns its temporary framing `SExpr`.
`Parser::parse_command(SExpr&)` moves assertion and definition payloads into
`Command` after copying the surrounding header fields. Validation then reads
the command-owned payload. The temporary syntax is consumed once and discarded;
no reference into it escapes. Journals and parameterized definitions retain
normal owned syntax, so replay and definition lifetimes do not depend on input
or parser storage. The removed deep copy costs linear work in subtree nodes
and bytes; moving the vector/string owners into empty payloads costs constant
container transfer work, including bounded small-string storage.

The lexer's `symbol_char` indexes an immutable 256-entry membership table by
`unsigned char`. Strict mode uses the standard alphabet; compatibility mode
also permits comma. This changes simple-symbol membership only. Version gates,
reserved-word recognition, owned tokens and interactive stream reads use their
existing paths. Optional `symbol_classifications` counts these lookups. The
lifetime fixture and exhaustive 256-byte policy/transport fixture both remain.

`Parser` additionally owns private `Scratch` through `unique_ptr`. Its
`TokenSExprParser` borrows that parser's live lexer and retains the explicit
framing vector's capacity between commands. Scratch is declared after the
lexer, so it is destroyed first. The parser remains non-copyable. Completing a
command pops every frame; child syntax remains owned by `SExpr`/`Command`, not
by a scratch arena. A terminal parse/validation error resets scratch and drops
partial syntax immediately. No frame reference survives a vector mutation.
`frame_scratch_reuses` counts calls starting with retained capacity, including
an EOF call when applicable. The dedicated fixture checks multi-command reuse in both transports and
terminal-stop behavior through the string entrypoint. Each parser adds one heap owner;
repeated commands can amortize framing allocations, while single-command input
can pay extra overhead. The declaration boundary still updates the same lexer
before the next call, with no cached tokens or read ahead.

These are original ordinary C++ ownership/table/resource-reuse adaptations motivated by
Onderka et al., §§4.1–4.3; the paper's complete byte dispatch, arenas, unrolled
loop and semantic handlers are not implemented by this integration. In
particular, it has no event-parser API, preparation lease or backend option.
Its fresh suite, ASan, fuzz, reference and static checks qualify staged source
`eddb4ebe`; all 198 runtime, build and probe files match measured `846525f6`.
The parser unit adds only an explicit `<cstddef>` provider. This source mapping
keeps measured binary evidence separate from a new commit/version banner.
Native `55daf321` also passes its own [fresh 1,000-case gate](../../benchmarks/parser-adopted-tree-fuzz-20261129.json).
The [complete combined counters](../../benchmarks/parser-tree-counters-complete-20261129.json)
and [integration decision](../../benchmarks/parser-tree-integration-decision-20261129.json)
close the recorded evaluation and source-history requirements.

See the combined [consuming decoder](https://github.com/primo-solver/primo/blob/b1b24bf2/src/smtlib/parser.cpp#L146) and
[byte membership table](https://github.com/primo-solver/primo/blob/b1b24bf2/src/smtlib/lexer.cpp#L27), with the
[owned-payload lifetime](https://github.com/primo-solver/primo/blob/b1b24bf2/tests/unit/smtlib_parser_tests.cpp#L64) and
[full-byte alphabet](https://github.com/primo-solver/primo/blob/b1b24bf2/tests/unit/smtlib_parser_tests.cpp#L101) regressions. The
[scratch owner](https://github.com/primo-solver/primo/blob/b1b24bf2/src/smtlib/parser.cpp#L82) and
[framing loop](https://github.com/primo-solver/primo/blob/b1b24bf2/src/smtlib/parser.cpp#L36) are covered by the
[reuse/cleanup fixture](https://github.com/primo-solver/primo/blob/b1b24bf2/tests/unit/smtlib_parser_tests.cpp#L146). The
[whole-source review workflow](https://github.com/primo-solver/primo/blob/b1b24bf2/scripts/slurm_parser_tree_review.sbatch#L1) pins
this combination. The [staged qualification](../../benchmarks/parser-tree-integration-qualified-20261129.json)
records fresh checks and the source mapping; the [comparison note](../papers/blazing-smtlib.md)
records accepted and rejected mechanisms.

## Large non-incremental inputs

The [non-incremental inventory and profile](../../benchmarks/nonincremental-frontend-20261130.json)
covers the six already available 2025 logic archives. Of 32,095 input members,
1,192 are at least 1 MiB and 159 are at least 16 MiB; the largest is about
162 MB. The frozen performance sample contains 15 large non-incremental inputs;
its sampling limit excluded the 159 oversized inputs. The
[inventory workflow](https://github.com/primo-solver/primo/blob/b4c23a26/scripts/slurm_nonincremental_inventory.sbatch)
checks archive hashes and reads member sizes, without extracting or solving
those oversized inputs.

A tractable target is the 3.8 MB QF_LIA
`cggmp2005_variant-O0.smt2`. On the scope-chain baseline, a fresh command pass
takes 0.188 probe seconds and typed translation takes 55.963 seconds. The historical pinned-Z3 solve median
is 0.472 seconds for the same input hash; these are separate runs, not a paired
speedup measurement. The completed GDB profile captures 110 stacks, all in
`TermBuilder`, with no session-replay frame. Its five assertions contain 28,605
`let` expressions, with maximum syntactic `let` nesting of 25,909, and no
`push`/`pop`. The scanner counts syntax, including outer `let` forms whose
bindings are not yet installed while their right-hand sides are translated;
it does not measure the runtime depth of the binding maps.

The [controlled let probe](https://github.com/primo-solver/primo/blob/b4c23a26/scripts/slurm_let_lookup_probe.sbatch)
compares references to a global name with references to the nearest bound name.
For nested singleton lets on that baseline, the former traverses an increasing
number of local maps. Doubling nesting from 2,000 to 4,000 to 8,000 gives diagnostic typed times
of 0.052, 0.203 and 0.804 seconds; the nearest-local controls take 0.0045, 0.0092
and 0.0183 seconds. Both patterns denote the same global Boolean value, although
their spellings differ. This supported lexical lookup as a non-incremental
optimization target. Each original timing is one trial. The indexed environment
above preserves parallel RHS evaluation, shadowing, macro visibility, and
binder-depth shifts; the subsequent paired measurements below evaluate it.

An [optimized gprof follow-up](../../benchmarks/frontend-gprof-20261130.json)
profiles the same input with `-O3 -pg -g -gdwarf-4`, with parser metrics disabled.
The typed run exits normally after the same 11,323 commands, one skipped query,
and checksum as the uninstrumented baseline. Of 44.26 seconds of CPU samples
recorded by gprof, {parsersource}`TermBuilder::dispatch <src/smt/frontend.cpp#L608>`
accounts for 43.04 seconds (97.24%), with 377,368 recorded calls. Its source
calls the reverse binding-map search; the function report has no separate
attribution for that lookup and does not isolate its cost from the other
operations in `dispatch`. Together with the controlled global-name versus
nearest-local probe, this motivated the indexed lookup implementation above. The process and its Python exec supervisor consume
55.81 user-CPU seconds; shared-library work is not fully represented by the
executable's sample histogram. Instrumented durations are diagnostic and do
not establish a production speedup. GNU gprof 2.35.2 produced the flat profile
and call graph, but its optional source-line report exceeded both the 60-second
and 300-second reporting limits; no source-line attribution is available.

The [indexed binding qualification](../../benchmarks/indexed-bindings-20261130.json)
compares the scope-chain baseline with the indexed environment using parser
metrics disabled. The protocol schedules one warm-up and five timed trials per
input and profile. A non-OK result stops subsequent trials, which are recorded
as skipped. Runtime ratios require the warm-up and all five trials to succeed
with stable work or answers.
On the same 3.8 MB input, typed-probe median time falls from 55.088 to 0.578
seconds, with identical 11,323 commands, checksum and skipped-query count.
A separate full-solver comparison with a 120-second limit falls from 64.049 to
10.214 seconds: about 6.3 times faster, saving about 54 seconds. Both native
profiles and pinned Z3 return UNSAT; Z3's median is 0.406 seconds. Typed-probe
time excludes solving, so its roughly 95-fold gain is not the full-solver gain.

The full frontend comparison covers all 133 frozen non-incremental inputs.
These comprise 33 sample-tagged entries and 100 additional manifest targets.
All 131 mutually successful typed pairs complete the same work; two existing
120-second typed timeouts remain in both profiles. These limits and the frozen
sample do not qualify the 159 oversized inputs excluded by the original sampler.
For mean PAR2, each successful input contributes its timed median; an incomplete
or failed input, including an unknown result, contributes twice the time limit.
At the separate 30-second solve limit, solved counts rise from 120 to 121 of
133 and mean PAR2 falls from 7.038 to 6.648 seconds (about 5.5%). Timeouts fall
from 12 to 11; one unknown remains in each native profile. All 76 successful
candidate SAT inputs pass a subsequent independent Dolmen model replay. No
answer disagreements, declared-status mismatches, crashes or solver errors
occur. The replay enables model production and internal model checking; its
cost is excluded from the original solve times and PAR2.

A separate instrumented diagnostic records 186,452 binding lookups and the same
number of index queries on the target, at maximum runtime lexical scope depth
25,909. Its timing is excluded from the performance ratios. The new global-name
control grows approximately linearly through 8,000 nested lets; one-trial control
timings remain diagnostic evidence rather than a production comparison.

The [bounded profiling workflow](https://github.com/primo-solver/primo/blob/b4c23a26/scripts/slurm_large_typed_profile.sbatch)
accepts `PRIMO_PROFILE_FILE` as an exact frozen path. Those earlier diagnostic
runs use native source `9799b1ec`; the indexed implementation is
`a53f1aa8`. The incremental observation below remains a separate lead.

## Cost of the typed probe on incremental input

The [bounded large-input diagnosis](../../benchmarks/large-typed-profile-20261130.json)
examines the 456 MB `fisher_ring_20_3.inter.ind_k100.smt2` script on native
`9799b1ec`. One unprofiled command pass takes 17.43 seconds inside the probe;
typed translation reaches the 120-second process deadline. The
[typed probe](https://github.com/primo-solver/primo/blob/9799b1ec/tests/parser_probe.cpp#L191)
passes commands through the default session while skipping `check-sat` and
`get-model`. Its workload includes session translation and context reconstruction.

In a separate, deliberately interrupted GDB run, 201 of 239 stack observations
include [`ensure_frontend`](https://github.com/primo-solver/primo/blob/9799b1ec/src/smt/smt_session.cpp#L89),
and 235 include `TermBuilder`. These observations locate the main sampled cost
in journal replay and term translation. They cover the first 120 profiled
seconds; GDB perturbs execution and these shares are not exact CPU percentages
or completed-script throughput. The
[profiling workflow](https://github.com/primo-solver/primo/blob/b4b9993c/scripts/slurm_large_typed_profile.sbatch)
retains the deadline-limited sampler status and raw stacks.

A positive `pop` in the [rebuild session](sessions.md#default-engine-replay-the-active-journal)
discards its translated frontend. The next frontend command reconstructs the
surviving journal, including assertions already translated earlier. A
[controlled scope probe](https://github.com/primo-solver/primo/blob/b4b9993c/scripts/slurm_frontend_replay_probe.sbatch)
uses $N$ base assertions and $M$ `push`/assert/`pop` rounds. It performs
$M(N+2)$ calls to `Frontend::process_command`: the initial logic and base
assertions, $M$ scoped assertions, and $M-1$ replays of the logic and base.
Nesting all scopes and popping once performs $N+M+1$ calls. Both shapes end
at the same base context; their command counts differ, so their timings are a
scaling diagnostic. With $N=8$, $M=4$, debugger counts are 40 versus 13.

Earlier 30-second solve records contain 23 Z3 query answers and seven selected
native answers before both full scripts time out. This is partial progress,
not successful full-script coverage. Historical typed probes on two solvable
large incremental UF examples take about 0.27–0.36 seconds; those examples have
not been sampled for replay here. Optimization remains deferred until profiling
solvable large workloads shows material replay overhead. A reuse change must
preserve declaration scopes, lexical definitions, and original assertions;
removing frontend invalidation alone would leave stale scope state.

## Sources and implementation status

Barrett, Fontaine and Tinelli, *The SMT-LIB Standard*, version 2.7,
base release March 27, 2026, supplies the lexical and binding specification {cite:p}`smtlib2026`. Primo implements the subset and compatibility
choices above. Version-dependent behavior uses the [contract's pinned dated
revisions](../papers/blazing-smtlib.md#specification-contract-and-implementation-acceptance-matrix),
including the 2.7 revision of September 9, 2026; the bibliography identifies the
base edition. It does not implement the standard's complete command language,
theories, or annotation semantics.

The {parsersource}`parser tests <tests/unit/smtlib_parser_tests.cpp>` cover lexical
categories, owned syntax, malformed input, and command parsing. The
{parsersource}`session tests <tests/unit/smt_session_tests.cpp>` cover canonical names,
definition validation and scope restoration. Historical repairs and external
comparisons are retained in the [preservation map](../coverage/frontend-sessions.md).
The indexed representation is an original design documented above; its fresh
qualification and limits are recorded with the non-incremental measurements.
