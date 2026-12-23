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

SMT-LIB 2.7 §3.1 reserves command names even when the command itself is
unsupported. For example, `(declare-const define-const Bool)` fails while
`(declare-const |define-const| Bool)` declares an ordinary Boolean.
This lexical rule leaves the command support table unchanged.

The active logic determines which function names a user can bind.
{source}`Frontend::Implementation::require_user_name <src/smt/frontend.cpp>`
checks the canonical spelling before installing a function declaration,
definition, formal parameter, `let` binding or quantified variable. The
check borrows the name for the call and reads the frontend's current logic.
Core names such as `and` and `|true|` are protected even before logic
selection. Real and integer logics additionally protect their respective
arithmetic operators. For example, `(let ((+ true)) +)` is legal in QF_UF
and rejected in QF_LRA. This implements the binder restriction in §3.6,
Remark 7 for the supported signatures. Sort names have their own namespace.
The check leaves existing user-name shadowing and parallel binding rules intact.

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
allows one nonliteral factor and Real division requires each divisor to be
a nonzero rational literal. Integer `div`, `mod`, and `abs` reach the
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
lexical events and command boundaries. The optional uM challenge builder uses this
library. Primo itself keeps its independent C++ frontend.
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

In {smtlibcsource}`contrib/smtlibc/command.c`, `lookup` selects a static schema by
first byte and exact spelling. The 27 command schemas describe declarations,
nonrecursive definitions, assertions, stack operations and queries.
The same dispatch marks 19 other spellings as reserved. A bare `assert` cannot name a constant,
while `|assert|` and `assertX` can. Quoted symbols bypass keyword lookup.
The parser checks compound sorts,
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

### Building a typed QF_UF graph

For a complete nonincremental input, compile `typed.c` alongside the
two reader files. {smtlibcsource}`contrib/smtlibc/typed.h` exposes an
immutable graph. A consumer can inspect the root of each Boolean
assertion without expanding shared subterms.

```c
#include "typed.h"

bool visit_assertions(const char* bytes, size_t size, smt_diagnostic* error,
                      void (*visit)(const smt_problem*, const smt_assertion*)) {
  smt_problem* p = smt_parse_uf(bytes, size, error);
  if (!p) return false;
  for (size_t i = 0; i < smt_assertion_count(p); ++i)
    visit(p, smt_get_assertion(p, i));
  smt_problem_free(p);
  return true;
}
```

Keep the input immutable until the problem is freed. Node, signature,
sort and assertion IDs are zero-based and local to that problem.
Pointers returned by the accessors expire with it. Sort zero denotes
`Bool` and has no declaration span. Use `smt_get_node(p, a->root)` to
inspect an assertion `a`. The `a->source` span addresses the original body,
including binding syntax. Each node records its result sort, operator
and ordered child IDs. For `SMT_USER`, the function ID selects a
signature with the name, domain and result sort. Sort and signature
name spans exclude surrounding bars. On failure no graph
escapes. The optional diagnostic holds a byte offset and static text.

For example, the two assertions below have different source spans
and the same root ID.

```text
(declare-sort U 0)
(declare-const x U)
(declare-fun f (Bool U) U)
(assert (let ((x true) (y x)) (= (f x y) (f true |y|))))
(assert (= (f true x) (f true x)))
```

In {smtlibcsource}`contrib/smtlibc/typed.c`, the builder replays declarations,
definitions and assertions from a saved reader position after the command parser
validates their syntax. Sorts and functions
occupy separate slots for each name. Quoted and bare spellings share
a name after removing the bars. A `let` frame records a mark in the
binding trail. Each right-hand side sees the outer environment, so
`y` above gets the original constant of sort `U`. The builder installs
the whole group before reading the body, rejects duplicate names, and
restores the previous bindings on exit. Bound occurrences reuse the
node ID of their right-hand side.
Even unused right-hand sides undergo sort checking and may leave
unreachable nodes in the graph.

Application frames collect children on a value stack. After checking
the signature, the builder interns each application by operator, function
ID and ordered child IDs, comparing the full key on hash collisions.
Children precede parents. No equality simplification or expansion of
`distinct` takes place. Array growth preserves indices. The builder
uses linear space and expected linear time under ordinary hashing.
A long collision chain can cause quadratic work.

The term table uses linear probing and a power-of-two capacity.
Sequential function IDs can give adjacent starting slots. Before masking,
the builder folds higher bits into the low bits, multiplies by an odd
constant and folds again. Resizing uses the stored mixed hash. The full
key still determines identity. This improves dispersion on the measured
inputs without bounding worst-case probe lengths. To exercise the regression,
compile both `typed.c` and `test_typed.c` with `-DSMTLIBC_TEST_PROBES`.
The test counts occupied slots visited during term lookups on consecutive
declarations and repeated negations. It excludes table growth.
The experiment is recorded in `docs/run-log.json` under
`2026-12-22-uf-reader-profile-v48`.

The typed subset accepts an optional initial `(set-logic QF_UF)`,
nullary sort declarations, constant and function declarations,
nonrecursive definitions, assertions,
at most one final `check-sat` and an optional `exit`. It ignores
`set-info` metadata before exit. It supports Core Boolean operations,
equality, `distinct`, `ite` and uninterpreted functions including Boolean
arguments. It rejects recursive definitions, options, incremental
queries and arithmetic syntax such as numerals. It checks sorts and
bindings only. Neither satisfiability nor proof validity follows.

#### Definitions and annotations

The graph keeps one typed body for each nonrecursive definition.
For example, a consumer of the following script can visit the body of
`pick` once, regardless of how often it is called.

```text
(declare-sort U 0)
(declare-const a U)
(define-fun pick ((b Bool) (x U)) U (ite b x a))
(assert (= (! (pick true a) :named chosen) chosen))
```

The signature for `pick` has kind `SMT_DEFINITION`. Its `body` points to
an `SMT_ITE` node. Starting at `first_parameter`, the next `arity`
consecutive node IDs denote fresh `SMT_PARAMETER` leaves in argument
order. The builder installs formals on the binding trail, types the body,
restores the outer scope, checks the declared result sort and only then
publishes the signature. This prevents recursive calls. `define-const`
uses the same representation with zero parameters.

For `SMT_CALL`, use the node's `function` ID to look up the signature.
Interpret its body with each formal bound to the corresponding child.
The reader leaves this substitution to the consumer. A call and its
expanded body can therefore have different node IDs. `SMT_USER` is
reserved for uninterpreted declarations. A proof consumer must account
for the definitions of calls.

Each `(! ...)` occurrence gets a separate `smt_annotation` in closing
order. Its `source` spans the entire occurrence and `term` identifies
the underlying node. The optional `label` is a signature ID or
`(size_t)-1`. Here `chosen` becomes a nullary `SMT_LABEL` signature
whose body is the call to `pick`. The second argument of the equality
is a call to that label. Labels become available at the close of the
annotation, including to later subterms of the same command.

A named term must be closed. The annotation frame saves the current
binding trail length. During traversal the builder tracks the smallest
trail index referenced within the annotation, merging minima on return
from nested annotations. An index below the saved length identifies a
free variable, even if a surrounding `let` bound it to a constant.
The reader rejects duplicate labels, multiple `:named` attributes on
one occurrence and `:pattern` in QF_UF. Other attributes are retained
in the span without interpretation. The definition and annotation
tests in {smtlibcsource}`contrib/smtlibc/test_typed.c` exercise these
rules and check sharing across a chain of 512 definitions.

### Building an original UF challenge in uM

The {download}`v49 recovery instructions <../../contrib/patches/micromath/uf-typed-v49/README.md>`
explain how to restore the optional challenge builder. With the checkout in
`contrib/src/micromath-primo-memory`, run these commands from its root.

```sh
make SMTLIBC_DIR=../../smtlibc build-axioms smt/build-typed-challenge
./build-axioms --fragment equality equality.umd
smt/build-typed-challenge equality.umd input.smt2 challenge.umd --typed-source
```

This entry point requires explicit `set-logic QF_UF` and `check-sat`.
When processing `check-sat`, the typed parser records whether it already
accepted the logic command. The flag belongs to the immutable problem and
defaults to false for fragments. The
{download}`uM adapter in patch 12 <../../contrib/patches/micromath/uf-typed-v49/0012-Use-validated-query-status-instead-of-rescanning-typ.patch>`
calls `smt_has_complete_query` after the whole script passes validation.
This removes the adapter’s extra lexical scan. The command syntax and
typed passes described above still run.
The builder reads the original statement, including metadata and optional exit.
It has no proof input. The regular `smt/build-challenge --source` path
remains available. The proof translator and native prover still use
their existing readers. A successful build therefore establishes only
that uM constructed a challenge.

In the recovered checkout,
{download}`smt/typed-uf.inc in patch 10 <../../contrib/patches/micromath/uf-typed-v49/0010-Build-optional-typed-QF_UF-challenges-with-the-share.patch>`
borrows the typed problem
and input until the last assertion has been translated. `TypedInput`
maintains a name view per signature. Only uninterpreted declarations
occupy input slots. `typed_term` binds each formal ID to an evaluated
argument in a fresh call environment. Applications borrow their children
from the assertion arena or longer-lived name storage. The source
encoder consumes the resulting expression before the arena is freed.
It preserves declaration order, repeated assertion roots and the
final negated conjunction. Its limitations include a depth bound of
1,024 and per-assertion limits of one million visits, applications and
expanded expression size. A shared graph can exceed these limits during
conversion. Pairwise `distinct` expansion has quadratic size.

After checking every signature and application, the adapter drops
object-sort IDs. For example, `h : A × B → B` uses the same tuple
layout as a binary function over a single carrier. Distinct declarations
retain distinct slots. To see why this works, inject each nonempty
object domain into a disjoint part of a common carrier. Transport
functions on well-sorted tuples and choose arbitrary results elsewhere.
Every well-sorted object term then evaluates to the image of its
original value. Equality within one sort is preserved. Conversely,
every object sort can use the same nonempty carrier. This reasoning
applies to uninterpreted sorts without cardinality constraints.

Boolean positions remain distinct. Nullary propositions keep the existing
comparison with `True`. Positive-arity predicates round the result of
`context.Let` with `ite.RoundBool`, following the interpretation layout in
uM's `tptp/Encoding.md`. Boolean arguments are rounded before tuple
construction. Thus an uninterpreted function sees Boolean values in
those positions, even for compound formulas. The adapter adds no axioms
or kernel rules. See `smt/TypedUF.md` in the queue for the translation
checklist and
{download}`the Boolean encoding and snapshot test in patch 11 <../../contrib/patches/micromath/uf-typed-v49/0011-Encode-predicates-and-Boolean-domains-using-existing.patch>`
for the saved definitions
checked by the mixed-domain test.

### Reading an Alethe proof against the original statement

The {download}`v50 queue <../../contrib/patches/micromath/uf-typed-v50/README.md>`
adds a native path from a Primo equality fragment to a complete proof and a
checked uM certificate. The old EUF translator had its own expression parser,
source expansion and proof name handling. Arithmetic already had a native
reader with a separate lexer. Both new paths share command boundaries and
token spelling. Only the equality path uses the QF_UF type checker.

Use `smt_read_alethe` from {smtlibcsource}`contrib/smtlibc/smtlib.h` for the proof buffer. It recognizes rational tokens
such as `1/3` without enabling that spelling in ordinary SMT-LIB.
`smt_proof_head` consumes the opening parenthesis and the command name
for `assume`, `anchor`, `step`, `define-fun` and `define-const`.
The caller checks the fields and the final command boundary.
`smt_next_term` consumes one syntactically valid term inside a command.
It leaves adjacent literals for the caller.

For equality, `smt_uf_open` from {smtlibcsource}`contrib/smtlibc/typed.h`
parses the original statement once per session. If opening fails, it returns
`NULL` and sets the supplied diagnostic.
The session borrows both immutable buffers until `smt_uf_close`. Pass a
cursor over the proof buffer to `smt_uf_read_term` or `smt_uf_define`.
Source and proof terms share graph IDs. Use `smt_uf_expand` to instantiate
calls and labels with their lexical formals, and `smt_uf_core` to construct
a checked Core application. Keep IDs and child arrays across insertions.
Reacquire node and signature pointers after a mutation. If a later operation fails, read
`smt_uf_error` and close the session.

A proof definition introduces an abbreviation. It cannot add a premise to
the challenge. At an anchor, `smt_uf_push` records the name trail length.
Before the discharge conclusion, `smt_uf_pop` removes local definitions
from lookup. The graph retains their nodes. The proof reader separately
limits premise labels to the current anchor or earlier global clauses.
See {smtlibcsource}`contrib/smtlibc/test_session.c` for scope reuse,
expired references and adjacent terms.

#### Native completion and checking

Set `SMTLIBC_DIR` to the absolute path of `contrib/smtlibc` in Primo.
Run from the restored uM directory using absolute paths for the three tools.
Start with a fresh output directory, an original `input.smt2` and the
equality challenge built above. Continue past export only for UNSAT.
Require Carcara to return `valid` before using the proof.

```sh
make SMTLIBC_DIR="$SMTLIBC_DIR" smt/translate-typed-uf smt/prove-lrat check-solution
"$PRIMO" --quiet --preprocessing-mode=auto --no-uf-symmetry-breaking \
  --export-preprocessing-lemmas --export-cnf-reduction=core \
  --export-alethe-fragment pre input.smt2
smt/translate-typed-uf --complete input.smt2 pre.alethe "$CADICAL" full.alethe \
  --refine-with "$PRIMO"
"$CARCARA" check --expand-let-bindings full.alethe input.smt2
smt/translate-typed-uf input.smt2 full.alethe challenge.umd solution.ump
./check-solution challenge.umd solution.ump
```

For an existing complete proof start at the Carcara command.

To exercise several object sorts, use the
{download}`two-sort example <../examples/qf-uf-export-multisort.smt2>`
as `input.smt2` throughout, including challenge construction.
From `a = b` in sort `A`, congruence gives `embed(a) = embed(b)` in
sort `B` and then equality of the two applications of `step`.
Primo preserves both sorts in the prepared statement. The
{download}`v51 tools <../../contrib/patches/micromath/uf-typed-v51/README.md>`
check typed terms before projecting object sorts onto the common
uM carrier. Carcara checks the proof against the original sorted source.

{download}`Patch 15 <../../contrib/patches/micromath/uf-typed-v50/0015-Complete-source-fragments-in-C-with-positive-LRAT-an.patch>`
implements the positive LRAT and residual-query designs in
[the Alethe design note](../leads/alethe-certificate-coverage.md).
The producer reparses its source projections, gate clauses, conditional
choices and supplied lemmas. A projected `false` closes directly by resolution
with the falsity rule. Otherwise the producer adds units for reflexive object comparisons
and asks CaDiCaL for a refutation. If the abstraction is satisfiable,
`--refine-with` requests one Primo solve on the clause set with preprocessing
off. The producer lifts the extra equality lemmas back to source terms and
restarts completion once. This reconstructs a proof from original assertions
without certifying individual preprocessing transformations.

For each positive RUP addition the producer walks the needed unit reasons
backwards from the conflict. Each binary resolution must have a unique
complementary pivot and the exact ordered residual with duplicates removed.
The {download}`complete reader in patch 13 <../../contrib/patches/micromath/uf-typed-v50/0013-Translate-complete-typed-EUF-proofs-and-read-arithme.patch>`
checks the named steps and sends a private trace to `prove-lrat --source`.
Replay requires no SAT solver. It publishes a fresh plain certificate only
when `check-solution` proves the supplied challenge. The translator retains
the intermediate clauses. A sequence of long residuals can take quadratic
space. A final `--raw` streams the certificate, trading slicing memory for
disk space. For wide gates `MICROMATH_UF_LARGE_GATES=1` raises the Boolean
prover budget from 16,384 to 1,048,576.

This subset uses Primo's step names and order. Object functions, predicates over
objects and Boolean constants are supported. Boolean arguments use the v57 source
command below. The v53 reader checks the
expansions of `distinct`, chained equality, implication and exclusive or.
For exclusive or, it matches the left fold directly in the assumption. A failure to close the
abstraction leaves the original problem undecided by this route.

The {download}`v51 queue <../../contrib/patches/micromath/uf-typed-v51/README.md>`
keeps the same commands and changes how `prove-lrat` rereads the private
source. In {download}`patch 16 <../../contrib/patches/micromath/uf-typed-v51/0016-Intern-source-Boolean-gates-by-full-written-key-duri.patch>`,
an open-addressed table maps a written gate to its original postorder ID.
Lookup compares the operator, arity, ordered literal fields and full
negation depths. Parity alone would merge gates with different written
forms. The table stores IDs across reallocations and is freed after
loading. At half occupancy it doubles and reindexes the stored gates.
For bounded arity and well-distributed hashes, expected amortized lookup cost is
constant. Collisions can still force a linear scan.

The {download}`v55 queue <../../contrib/patches/micromath/uf-typed-v55/README.md>`
shares the proof of indexed Boolean clauses with LRA. For example, to
prove that `(and a b c)` implies `b`, UF projects first to `(and a b)`
and then to `b`. LRA groups the same operands as `(and a (and b c))`.
The shared routine in `smt/indexed-gate.inc` takes the split convention
from its caller. For disjunction it composes introductions in the reverse
direction, from the selected operand to the whole gate.

In UF, `prove-lrat` scans the gate's owned operand array for the signed
literal in a two-literal clause. It copies each definition before building
the next theorem. One scan costs linear time in the gate width. Only the
selected path needs projection or introduction, with logarithmically many
steps on a balanced tree. The prover checks the resulting clause against
the SAT body, including any double negation cancellation. Other gate rows
still use bounded Boolean search. The challenge and kernel are unchanged.

(predicate-congruence-in-source-uf-replay)=
#### Predicate congruence in source UF replay

The {download}`v56 queue <../../contrib/patches/micromath/uf-typed-v56/README.md>`
works with Primo’s existing equality explanation graph for applications
over object arguments. {download}`AletheEqualityWriter::Proof <../../src/smt/alethe_equality.cpp>`
collects the predicate application itself and its subterms. Only positive
object equations merge classes by assumption. Predicate truth values do
not merge objects. Congruence edges still require the same symbol and
pairwise equal arguments. The graph and the signed premise indices live
for one lemma. After saturation, seek a negative predicate application
whose class contains a positive one. Given `(= a b)`, `(P a)` and
`(not (P b))`, derive `(= (P a) (P b))` by congruence, use `equiv_pos2` to
obtain the forward implication as a clause, and resolve the derived
equality and both predicate premises. The scan for an opposite pair
makes at most quadratically many class comparisons in the number of
premises, in addition to the existing saturation and explanation work.

The native uM reader checks the signed endpoints, equality chain and
resolution references before importing a clause. The independent uM
congruence workspace collects single predicate terms alongside pairs
of object terms. Its explanation runs from the positive to the negative
application. The prover lifts the tuple equality through the function
and its Boolean rounding wrapper, then rewrites the positive assumption
under the conflict guard and refutes the negative one. No predicate
interpretation is assumed. The ordinary SAT mapping retains a single
atom per predicate application. The residual query also retains predicate
applications so refinement can recover missing congruence lemmas after
preprocessing. The {download}`signature check <../../src/smt/cnf_export.cpp>`
rejects Boolean arguments even on unused declarations. The typed
challenge builder can encode them independently.

#### Building an equality explanation for one Alethe anchor

{download}`AletheEqualityWriter <../../src/smt/alethe_lemma.hpp>` borrows the frozen term manager for one UF export.
It caches up to 65,536 ground term spellings and 16 MiB of text by term ID
across anchors. A full cache simply stops admitting strings. Local proof
names and classes belong to the nested `Proof` for one anchor. The 60-second
reconstruction deadline still applies to UF and arithmetic. Resource exits
now identify the theory.

The design here uses Primo's existing union-find and an explanation
forest. It is a local proof reconstruction algorithm. It does not rely
on the theory solver's merge order or retain solver pointers.

* Collect the subterms of the signed facts and number them locally.
  Only successful unions enter the forest. Premise edges store their
  assumption labels. Derived edges store the two applications.
* Index applications by symbol and the ordered list of current argument
  representatives. Equal keys justify a merge. Unions can make old keys
  stale, but never invalidate equality witnessed by a key. Rebuild the
  index on every pass until no union succeeds. One pass over A applications
  of bounded arity costs O(A log A) ordered map work plus representative
  lookups. There can be as many changing passes as successful unions.
* After choosing the contradiction, root each tree and trace the unique
  path between the required endpoints. Scan merges backwards to mark
  needed argument paths. When an application pair merged, its argument
  paths already existed. Later unions connect different trees and cannot
  change those paths. Thus every dependency points to an earlier merge.
  Emit marked congruences in forward order with explicit orientations
  and reflexivity for identical arguments. All assumptions remain in the
  discharge, including ones that need no intermediate steps.
* Storage for numbering, classes and forest is linear in collected terms.
  Walking paths costs their total length, which can be quadratic. The
  writer keeps the graph for one anchor and never creates source terms.
  Check nested congruences, reversed paths, irrelevant applications,
  cancellation and predicate conflicts with independent replay.

#### Boolean arguments in source UF replay

Use the {download}`v57 queue <../../contrib/patches/micromath/uf-typed-v57/README.md>`
when a function declaration has a Boolean domain position. Start with the
unaltered SMT-LIB file, even if the function is unused. From the uM root
with absolute paths to the tools, axioms and input, use fresh output names.

```sh
smt/build-typed-challenge "$AX" "$INPUT" challenge --typed-source
smt/translate-typed-uf --complete-source "$INPUT" "$CADICAL" full.alethe --refine-with "$PRIMO"
"$CARCARA" check --expand-let-bindings --apply-function-defs full.alethe "$INPUT"
smt/translate-typed-uf "$INPUT" full.alethe challenge out.ump --raw
./check-solution challenge out.ump
```

For `(f (or a b))`, the argument is a formula whose value can equal that
of a different formula such as `(or b a)`. The translator registers each
Boolean argument by typed graph ID for this invocation. It visits comparisons
of each nonconstant argument with both truth values. The usual equivalence
clauses connect these comparisons to the original gates. CaDiCaL first
tries the source clauses without a theory fragment. If necessary, the
translator asks Primo for equality lemmas once. Only this private query
uses a separate object sort and a fresh constant per Boolean value slot.
The translator replaces each slot by its original formula and checks
the lifted proof steps against the typed graph.

In uM, congruence closure uses equality of rounded objects. SAT uses
equivalence of formulas. Each affected `PrimoClause` owns the gate indices
for its comparisons until `primo_free`. The prover expands both
`RoundBool` definitions, applies `eq_round_iff` and proves the equation
with the SAT gate under the clause's signs and disjunctions. This uses
the existing challenge and kernel. The private choice lookup can be
quadratic. Completion can still fail if one refinement is insufficient.
See the {download}`v57 design patch <../../contrib/patches/micromath/uf-typed-v57/0022-UF-Bool-arguments-1-4-specify-the-checked-value-brid.patch>` for the slot mapping and proof obligations.

#### Sharing terms in a source proof

The {download}`v58 queue <../../contrib/patches/micromath/uf-typed-v58/README.md>`
keeps the v57 interface. Normalization memoizes a result and its earlier
justification by typed term ID for one assertion and mode. Private replay
writes projected conjunction leaves in source order. The kernel still
projects the original challenge.

For a term with expanded weight at least 1,024,
{download}`uf-sharing.inc in patch 27 <../../contrib/patches/micromath/uf-typed-v58/0027-UF-proof-sharing-2-3-preserve-shared-terms-and-abbre.patch>` counts
incoming edges in the visible graph. It binds repeated nonleaves by
increasing height. Each simultaneous `let` sees only earlier levels.
Bindings expire at the end of that term. The prefix avoids source names,
including quoted names. For example, a source declaration of `|$0.d0|`
forces the writer to skip the prefix `$0.`.

In global resolution the writer tracks occurrences by SAT variable.
On a repeated compound atom it can emit a nullary Boolean `define-fun`.
Existing proof definitions in a seed disable this optimization. Replay
expands the definition through the typed reader and checks the pivot
and ordered residual as before. Carcara needs both
`--expand-let-bindings` and `--apply-function-defs`.

Sharing leaves the one-million-node output guard in place. A single
private leaf or gate can still be too large. Deep input can also exhaust
the checker's stack. On NEQ015_size6 the default stack failed in Carcara.
The qualification job used `ulimit -s 262144` (256 MiB) before checking
both NEQ originals.

(restricted-boolean-lemma-replay)=
#### Restricted Boolean lemma replay

The {download}`v59 queue <../../contrib/patches/micromath/uf-typed-v59/README.md>`
adds an opt-in path for the two symmetry proofs in
`scripts/qualification/uf_swap`. Build the driver and its sibling
`smt/prove-uf-lemmas` together. From the recovered uM root, with
`AX` pointing to the equality fragment and `F` to that fixture directory, run

```sh
smt/build-typed-challenge "$AX" "$F/original.smt2" original.umd --typed-source
smt/translate-typed-uf --bool-lemmas "$F/original.smt2" "$F/swap.alethe" original.umd swap.ump
./check-solution original.umd swap.ump
```

The {download}`C helper in patch 30 <../../contrib/patches/micromath/uf-typed-v59/0030-UF-Boolean-lemmas-2-3-reconstruct-closed-schemas-and.patch>`
uses the typed UF session for ground terms. Its proof syntax nodes borrow
spans from the proof buffer. The one-shot process retains both inputs and
the session through replay. Each `Row` can refer only to earlier rows in
the same scope. Ground theorems remain conditional on the original
assertions. A local `anchor` admits only fresh Boolean parameters and
closed propositional derivations. At `bind`, the helper separately proves
the body over projections and retains a `BooleanLemma` until replay ends.
A typed substitution must match the claimed instance. Resolution against
the corresponding universal unit then permits application of the lemma.
The driver publishes the private result only after `check-solution` accepts
the original challenge.

This path accepts constants, object equality and a small Boolean fragment.
It requires ordered assumptions, an unambiguous pivot at each resolution
link and a final empty clause. It allows up to eight parameters per lemma,
64 schemas and 2048 rows. Nested anchors, general quantification, functions
of positive arity and automatic completion are outside this mode.
The ordinary native reader remains available separately.

#### Using a closed theorem inside a later anchor

The {download}`v60 queue <../../contrib/patches/micromath/uf-typed-v60/README.md>`
extends the same command for {ref}`independent pairs <lifting-restricted-sat>`.
The {download}`translator change <../../contrib/patches/micromath/uf-typed-v60/0033-smt-specialize-prior-Boolean-theorems-inside-bounded.patch>`
allows a local resolution to cite an earlier universal unit as its
second premise when discharging that precise instance. Anchors remain
sequential. Local substitutions match by syntax, ground ones by typed ID.

The helper checks local resolution structurally and separately constructs
a closed theorem for the restricted implication from three-atom laws.
It stores the theorem in its `Schema` until process exit. Later schemas
specialize that theorem twice with balanced argument tuples and prove
the two cases cover the current domain. A wide ground `and_neg` stays
deferred until final resolution can reconstruct its conjunction from
guarded units. The unchanged checker verifies the resulting certificate.
Bounds include 48 parameters, 64 premises, 4096 rows, 1.5 million syntax
nodes and 16 MiB per text input. Specialized reconstruction handles the
six-parameter triple pattern and is required above eight parameters.

#### Arithmetic reuse

Build `smt/prove-typed-lra` with the same `SMTLIBC_DIR` and use the existing
`--alethe` interface. The adapter in patch 13 buffers the proof and copies
token text, quote flags and line numbers into the existing `LraExpr` trees.
It frees the buffer after parsing. Expression nesting is limited to 512.
The existing arithmetic compiler checks rational values and arithmetic
rules. A combined theory reader would also need a shared typed signature
and rules for mixed expressions. The current shared syntax layer supplies
neither a mixed proof checker nor a combined theory solver.

### Sources and implementation status

The lexical subset follows SMT-LIB 2.7 §§3.1–3.2 with UTF-8 validation
per RFC 3629 §4. Onderka, Biere and Böving, *Blazing-Fast SMT-LIB Parsing
for Rust and Lean* (arXiv 2611.00185v1, §§3–4), motivate the event
interface. The raw layer pulls tokens and list boundaries. The command layer uses
a predictive stack for a subset of SMT-LIB 2.7 Appendix B, pp. 104–109. The C
builder implements parallel binding from §3.6, equation (3.5),
inline definitions from §4.1.6, nonrecursive definitions from §4.2
(pp. 68–69) and the SMT-LIB Core signatures of July 2024. The explicit stacks,
binding trail and hash tables are local design choices. The paper’s
typed handler interface, token batching and chunked input remain outside
this slice.

### N-ary applications in checked proofs

The [SMT-LIB Core declaration](https://smt-lib.org/theories-Core.shtml)
and [Reals declaration](https://smt-lib.org/theories-Reals.shtml)
specify the operand order. The proof contracts are rules 94 and 96 in
the [Alethe specification](https://alethe-proofs.github.io/specification.pdf#page=49).
Both checkers receive the original file. A proof can use a standard
spelling of a premise or an explicit elimination step.

* In the linear fragment, [`TermBuilder`](https://github.com/MikolasJanota/primo/blob/3b12249c26c2dee34af8a8cae99408dc5b21a44a/src/smt/frontend.cpp#L1097) accumulates a rational scale and
  at most one symbolic factor. Division uses a product of nonzero literal
  divisors. Copy the scale before allocating terms. Work is linear in the
  number of operands apart from rational arithmetic.
* For a Boolean-valued application, [`Replay::boolean`](https://github.com/MikolasJanota/primo/blob/d5381dce9e71922950860a6d68bd72cbbc202a5f/src/smt/alethe_replay.cpp#L280) copies its operand
  IDs before interning the expansion in `AletheTerms`. Chained equality
  uses adjacent pairs. Implication associates to the right. Conjunction and disjunction retain their arity.
  Object and Real `distinct` use all unordered pairs. Boolean `distinct`
  above arity two is false. Pair enumeration has quadratic cost and must
  respect the proof term budget.
* For these eliminations a unit equality connects the original application
  to the expansion. Binary Boolean gates then propagate its truth value.
  Check both polarities, including a contradiction that needs a later
  operand. Compare with Z3 and require Carcara on the original source and
  an independent uM challenge from the same bytes.

For a wide product directly inside a binary Real comparison,
`Replay::build` records the left fold in a local map of term IDs.
It derives the product equation by `nary_elim` and transports the
comparison by congruence. This does not cover arbitrary nesting.
The uM reader checks the written fold and proves equality by arithmetic
normalization. Wide division
uses a separate arithmetic identity described below.

The {download}`v52 queue <../../contrib/patches/micromath/uf-typed-v52/README.md>`
implements the UF bridge in C in {download}`patch 17 <../../contrib/patches/micromath/uf-typed-v52/0017-Check-Alethe-eliminations-against-original-UF-and-li.patch>`. The translator visits children before
parents, copying child IDs before interning. The session owns the graph.
[`smt_uf_rebuild`](https://github.com/MikolasJanota/primo/blob/3b12249c26c2dee34af8a8cae99408dc5b21a44a/contrib/smtlibc/typed.c#L707) preserves the expanded head and checks the arity and
each replacement sort. Retain the resulting ID across mutation and
reacquire node pointers from the graph. Congruence lifts child equations
to the parent. Transitivity joins that step to operator elimination.
The translator projects only after deriving the new assertion by
`equiv1` and resolution. For Boolean `distinct` with at least three operands it also proves that
the three disequalities among the first three operands imply false. The independent
challenge builder still receives the original file.

See the [original-file audit](../leads/alethe-certificate-coverage.md#checking-n-ary-applications-on-the-original-files)
for tested cases and checker limitations.

### Matching the standard spelling of an assumption

The Core and Reals attributes cited above also define equivalent spellings
at the Alethe assumption boundary. For source terms, use a left fold for
`xor` and Real division, and a conjunction of adjacent pairs for ordered
relations. Preserve operand order and process children first, including
those under local bindings. The session owns the resulting IDs. This costs
linear work and space per application apart from interning. Neither the input
stream nor the challenge builder receives a rewritten file. Require Carcara
to match the assumption to the original assertion and uM to check the same
challenge. Negative tests must change order, association or a later operand.

For a wide quotient with nonzero numeral divisors, record a second ID
for multiplication by the reciprocal of their product. The local
`AletheTerms` table maps the written fold to this arithmetic form.
At a binary comparison use Carcara's `poly_simp` to prove the equality,
then congruence to transport the comparison. Keep the quotient opaque
in linear row collection so `la_generic` uses the justified form. The
uM reader must derive the same equality through exact affine normalization.
This is a linear traversal apart from rational operations and map lookups.

[Source lowering](https://github.com/MikolasJanota/primo/blob/d5381dce9e71922950860a6d68bd72cbbc202a5f/src/smt/alethe_terms.cpp)
and [arithmetic replay](https://github.com/MikolasJanota/primo/blob/d5381dce9e71922950860a6d68bd72cbbc202a5f/src/smt/alethe_replay.cpp)
implement this path. The quotient bridge handles direct operands of binary
comparisons with nonzero numeral divisors. Compound divisors and arbitrary
nesting may still prevent checked export. Carcara checks the assumption
against the original assertion in ordinary checking mode.

In {download}`uM v53 <../../contrib/patches/micromath/uf-typed-v53/README.md>`,
{download}`patch 18 <../../contrib/patches/micromath/uf-typed-v53/0018-Match-xor-assumptions-and-prove-affine-poly_simp-ide.patch>`
uses the same left fold for UF exclusive or before matching the assumption.
The reader rebuilds parents with the original argument sorts. Other UF
eliminations still require explicit proof steps. For Real arithmetic the
reader accepts only a unit `poly_simp` equation without premises and
derives it using the existing affine normalizer. The independent challenge
builders and kernel remain unchanged.

#### Decimal pivots

A source decimal can have a single exact rational token in the proof.
When lowering the same rational from a solver term,
[`AletheTerms::rational`](https://github.com/MikolasJanota/primo/blob/7c1040e8d127f94fa4f652ea4fd28cd105c4c57b/src/smt/alethe_terms.cpp#L62)
reuses that interned token before constructing a division. Otherwise a registered unit can
have a different pivot from its source proof. For each selected preprocessing fact registered as a unit,
[`Replay::selected`](https://github.com/MikolasJanota/primo/blob/7c1040e8d127f94fa4f652ea4fd28cd105c4c57b/src/smt/alethe_replay.cpp#L1091)
compares the derived signed literal with the registered unit and rejects
any discrepancy. Test an equality substitution with the same decimal in
a chained comparison.

The {download}`proof qualification driver <../../scripts/qualification/source_prefix/check_nary.py>`
accepts `--parser-corners` to exercise patterns from Primo's parser,
session and byte-offset tests on complete single-query inputs. The
suite combines quoted identifiers, shadowing, parallel bindings,
embedded command delimiters, comments, definitions and exact decimals
with n-ary operators. Every shape has a SAT and an UNSAT case.
Carcara expands definitions in both logics. Neither reader needs a
modified file. The syntax-only rejection and incremental tests remain
separate. See record `2026-12-22-parser-corners` in the run log.
