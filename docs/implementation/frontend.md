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
| {source}`Parser <src/smtlib/parser.hpp>` | Owns a copy of string input, or borrows an input stream. The parser cannot be copied. The stream must remain alive while parsing. |
| {source}`Lexer <src/smtlib/lexer.hpp>` | Borrows input storage or a stream buffer; each returned token owns its text and byte offset. |
| {source}`SExpr <src/smtlib/ast.hpp>` and {source}`Command <src/smtlib/commands.hpp>` | Own syntax, including lexical category and canonical symbol text. Session journal entries own commands. |
| {source}`Frontend <src/smt/frontend.hpp>` | Owns the symbol table, term manager, definition bodies, binding environments, and scope trails through its implementation object. |
| {source}`TermBuilder <src/smt/frontend.cpp#L38-L116>` | Translates syntax during a command using an explicit work stack. Its syntax references do not escape that translation. Results are manager-owned `TermId`s. |

Term creation goes through `TermManager`; the [core chapter](core.md) explains
identity, hash-consing, and storage invalidation. The frontend returns IDs, not
borrowed references into a growing term vector. A term ID remains meaningful
only with its owning manager. Replaying a session can create a different manager
and different IDs for the same input text.

## Reading a command from a live stream

{source}`TokenSExprParser::parse_one <src/smtlib/parser.cpp#L24-L67>` keeps
one frame per open parenthesis. Closing a list moves its elements into an
`SExpr`; closing the outer list returns the command immediately. It does not
request the next token first. This matters for an interactive client that sends
`(check-sat)` and waits for the answer before sending more bytes.

The {source}`CLI loop <src/main.cpp#L87-L125>` parses one command, passes it
to the session, prints its response, and flushes output. There is no separate
framing parser. A truncated list or quoted token is a syntax error; clean EOF
between commands ends input. Parsing uses space proportional to the syntax
being retained and explicit nesting frames, rather than C++ recursion per list.
This does not establish stack safety for every later solver operation.

## Names and lexical categories

The {source}`lexer <src/smtlib/lexer.cpp>` distinguishes symbols, reserved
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

{source}`Attribute validation <src/smtlib/attributes.hpp>` checks the generic
keyword/value grammar for metadata and annotations. Accepting an annotation's
syntax does not implement its semantics: named assertions do not provide an
unsat-core service. Quantifier patterns have the limited role described in
[quantifiers](quantifiers.md).

## Binding and definition expansion

{source}`Local lookup <src/smt/frontend.cpp#L295-L315>` searches visible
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
global `a`, not `true`. Duplicate names in one `let` use the selected
last-binding-wins extension; all their right-hand sides still use the outer
environment. See {source}`dispatch_let <src/smt/frontend.cpp#L764-L800>`.

### Definition expansion

A parameterized `define-fun` stores its body syntax and parameter sorts.
Arguments are translated in the caller's environment, then the definition body
is translated with only its own parameters and body-local bindings visible.
{source}`Definition expansion <src/smt/frontend.cpp#L1135-L1190>` records a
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
The existing {source}`lexical-binding regression
<tests/unit/smt_session_tests.cpp#L574-L587>` exercises this distinction.

{source}`Nullary definitions <src/smt/frontend.cpp#L420-L489>` are compiled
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
The experimental [CNF exporter](../reference/qf-uf-conflicts.md) uses this
ordinary translation, including its Boolean equality lowering and argument
proxies. It captures their clauses from the existing Boolean clausifier;
it does not introduce a separate frontend translation mode.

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

The {source}`parser tests <tests/unit/smtlib_parser_tests.cpp>` cover lexical
categories, owned syntax, malformed input, and command parsing. The
{source}`session tests <tests/unit/smt_session_tests.cpp>` cover canonical names,
definition validation and scope restoration. Historical repairs and external
comparisons are retained in the [preservation map](../coverage/frontend-sessions.md);
this rewrite does not rerun or extend their qualification.

## Independent C reader for proof inputs

The standalone C11 library in {smtlibcsource}`contrib/smtlibc/smtlib.h` exposes
lexical events and command boundaries. Neither Primo nor uM uses it yet.
It is intended to let a checker read the original statement independently
of solver rewriting. For example, a consumer can count complete commands
in a caller-owned UTF-8 buffer without constructing terms.

```c
#include "smtlib.h"

bool count_commands(const char* bytes, size_t size, size_t* count) {
  smt_reader reader = smt_read(bytes, size);
  size_t n = 0;
  for (;;) {
    smt_event e = smt_next(&reader);
    if (e.kind == SMT_ERROR) return false;
    if (e.kind == SMT_EOF) {
      *count = n;
      return true;
    }
    if (e.kind == SMT_END_COMMAND) ++n;
  }
}
```

For `(assert (p |λ|))` the events are `SMT_OPEN`, `SMT_HEAD` for
`assert`, `SMT_OPEN`, `SMT_WORD` for `p`, `SMT_QUOTED`, `SMT_CLOSE`
and `SMT_END_COMMAND`. The last event consumes the outer closing
parenthesis. The next call checks for more input. Keep the buffer
immutable while reading or using spans. Each span gives a zero-based
byte offset and byte count, including any quotes and doubled string
quotes. On error, read the event offset and `reader.error` (static
text). EOF and errors repeat. Discard unfinished commands on error.

In {smtlibcsource}`contrib/smtlibc/smtlib.c`, depth counts unmatched opens.
Only the outer list requires an unquoted word as its first element.
The cursor moves forward without recursion or allocation, taking linear
time and constant space beyond the input. Callers supply the whole buffer.
Reserved words share the word category. A keyword must begin with a
letter or permitted punctuation character after the colon. Bare atoms require a separator before
another bare atom. The raw reader accepts unknown command names and does
not check arity, binding, sorts or theory rules. Even `(assert)` passes
this layer. Never use framing success as proof of a valid statement.

### Reading structured commands

At a command boundary, call `smt_next_command(&reader)` instead of
collecting raw events. For example, this loop visits assertion bodies
in source order. The caller must keep the buffer alive and inspect the
return value before trusting the whole script.

```c
#include "smtlib.h"

bool assertions(const char* bytes, size_t size,
                void (*visit)(const char*, size_t)) {
  smt_reader reader = smt_read(bytes, size);
  for (;;) {
    smt_command c = smt_next_command(&reader);
    if (c.kind == SMT_CMD_ERROR) return false;
    if (c.kind == SMT_CMD_EOF) return true;
    if (c.kind == SMT_CMD_ASSERT)
      visit(bytes + c.args[0].offset, c.args[0].length);
  }
}
```

For `(define-fun f ((x U)) Bool (distinct x y))`, the returned
`smt_command` has kind `SMT_CMD_DEFINE_FUN`, a `source` span covering
the entire command, a `head` span for `define-fun`, and `count` equal
to four. Its `args` spans select `f`, `((x U))`, `Bool` and
`(distinct x y)`. Offsets always refer to the original buffer.
The command is returned only after its final parenthesis. An error
returns `SMT_CMD_ERROR` with `source.offset` and `reader.error`.
It persists on subsequent reads, including after allocation failure.

In {smtlibcsource}`contrib/smtlibc/command.c`, the `commands` table specifies the
fields of 27 commands, including declarations, nonrecursive definitions,
assertions, stack operations and queries. The parser checks compound sorts,
nonempty applications, simultaneous binding **syntax** for `let`, and
annotations. An explicit stack of pending syntax checks grows with nesting
depth and is freed before each return. The parser copies tasks by value and keeps no pointers into the stack
across reallocations.
Scanning takes linear time. Compile `smtlib.c` and `command.c` together.

This layer rejects unknown commands, indexed or qualified identifiers,
quantifiers, lambdas, pattern matching, datatype declarations and recursive
definitions. It treats options as generic attributes. It does not check
option-specific values, scopes, signatures, theory rules or session state.
For instance, the example above parses even if `y` is undeclared.

### Sources and implementation status

The lexical subset follows SMT-LIB 2.7 §§3.1–3.2 with UTF-8 validation
per RFC 3629 §4. Onderka, Biere and Böving, *Blazing-Fast SMT-LIB Parsing
for Rust and Lean* (arXiv 2611.00185v1, §§3–4), motivate the event
interface. The raw layer pulls tokens and list boundaries. The command layer uses
a predictive stack for a subset of SMT-LIB 2.7 Appendix B, pp. 104–109. Typed
handlers, token batching and chunked input are outside this slice.
