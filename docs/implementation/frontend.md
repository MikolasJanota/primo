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
| {parsersource}`Parser <src/smtlib/parser.hpp>` | Owns a copy of string input, or borrows an input stream, plus `InputLanguage` state. The parser cannot be copied. The stream must remain alive while parsing. |
| {parsersource}`Lexer <src/smtlib/lexer.hpp>` | Borrows input storage or a stream buffer; each returned token owns its text and byte offset. |
| {parsersource}`SExpr <src/smtlib/ast.hpp>` and {parsersource}`Command <src/smtlib/commands.hpp>` | Own syntax, including lexical category and canonical symbol text. Session journal entries own commands. |
| {parsersource}`Frontend <src/smt/frontend.hpp>` | Owns the symbol table, term manager, definition bodies, binding environments, and scope trails through its implementation object. |
| {parsersource}`TermBuilder <src/smt/frontend.cpp#L38>` | Translates syntax during a command using an explicit work stack. Its syntax references do not escape that translation. Results are manager-owned `TermId`s. |

Term creation goes through `TermManager`; the [core chapter](core.md) explains
identity, hash-consing, and storage invalidation. The frontend returns IDs, not
borrowed references into a growing term vector. A term ID remains meaningful
only with its owning manager. Replaying a session can create a different manager
and different IDs for the same input text.

## Reading a command from a live stream

{parsersource}`TokenSExprParser::parse_one <src/smtlib/parser.cpp#L24-L67>` keeps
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
and the qualification obligations; optimizations remain proposed.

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

{parsersource}`Local lookup <src/smt/frontend.cpp#L311>` searches visible
binding scopes before global declarations. Each binding records its term or
binder level. Quantified variables become the indexed representation described
in [quantifiers](quantifiers.md#what-a-de-bruijn-index-means).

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
sides use the outer environment. See {parsersource}`dispatch_let <src/smt/frontend.cpp#L780>`.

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

## Sources and implementation status

Barrett, Fontaine and Tinelli, *The SMT-LIB Standard*, version 2.7,
release March 27, 2026, §§3.1–3.6 and 4.2.3, supplies the lexical and binding
specification {cite:p}`smtlib2026`. Primo implements the subset and compatibility
choices above. It does not implement the standard's complete command language,
theories, or annotation semantics.

The {parsersource}`parser tests <tests/unit/smtlib_parser_tests.cpp>` cover lexical
categories, owned syntax, malformed input, and command parsing. The
{parsersource}`session tests <tests/unit/smt_session_tests.cpp>` cover canonical names,
definition validation and scope restoration. Historical repairs and external
comparisons are retained in the [preservation map](../coverage/frontend-sessions.md);
this rewrite does not rerun or extend their qualification.

## Isolated contiguous token-batch candidate

This candidate is **unqualified and unevaluated**, based on the accepted tree
parser. It introduces [`smtlib::TokenView`](https://github.com/primo-solver/primo/blob/108c3536/src/smtlib/lexer.hpp#L43), whose payload variant owns a string
or borrows a slice of immutable contiguous input. `text()` obtains a view from
the current variant object; it does not cache a pointer into a movable short
string. Moving an owned payload therefore preserves its value even when small
string optimization stores characters inside the string object.

[`Lexer::next_batch(depth, command_boundary)`](https://github.com/primo-solver/primo/blob/108c3536/src/smtlib/lexer.cpp#L265) owns a reusable vector of at most
64 token descriptors. Its returned span expires on the next batch call. With
command framing enabled, lexing stops at the outer closing parenthesis (or an
invalid bare token at depth zero), before another command's version or `exit`
policy can matter. Quoted symbols borrow their interior; strings always use
the established owned escape path. [`TokenView::into_text()`](https://github.com/primo-solver/primo/blob/108c3536/src/smtlib/lexer.cpp#L216) materializes each
borrowed atom before `TokenSExprParser` puts it in an owned `SExpr`. Commands,
journals and definition bodies retain their original owned representation.

Stream parsing continues to call the owned one-token `Lexer::next()` path.
The batch API also permits a one-token owned stream fallback; it neither fills
a byte block nor adds a stream lookahead. This preloaded-only optimization
therefore claims no zero-copy stream scanner. Raw lexer probes use batches
without command framing and still scan to EOF under a fixed initial policy.
The command and typed probes retain declaration-aware framing and normal owned
journals. Counters distinguish borrowed and fallback tokens, copied payload
bytes and nonempty batches; materializing syntax remains counted as a copy.

The original design checklist in the parser paper note states the lifetime and
boundary proof obligations. New [regressions](https://github.com/primo-solver/primo/blob/108c3536/tests/unit/smtlib_parser_tests.cpp#L64) compare borrowed batches to owned
tokens (including offsets, versions, policies and malformed input), force moves
and growth of owned small/large fallback values, destroy parser/input owners
before inspecting durable commands, and demonstrate multi-token batches with
zero borrowed-payload copies in the diagnostic lexer phase. Existing guarded
streams, deep nesting, declaration switches and terminal `exit` remain required
gates. Runtime, ASan, fuzzing and performance acceptance are still pending.
