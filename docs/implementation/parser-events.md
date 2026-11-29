# Experimental syntax handlers and prepared commands

**Source prototype, awaiting runtime qualification and measurement.**
`--smtlib-parser=tree|events` defaults to `tree`. The `events` choice selects
handler-defined syntax values and SMT-layer term construction. It preserves
the supported language fragment, owned journals and definition bodies. No
performance acceptance or default promotion follows from this chapter.

## Representation and ownership

The generic [framer](https://github.com/primo-solver/primo/blob/c3b16b66/src/smtlib/syntax_handler.hpp#L21) calls a handler to
begin a frame, build an atom, append a child and finish a frame. The handler
chooses both `Value` and `Frame`; neither is constrained to contain a core term.
The explicit framing stack stops at the outer closing parenthesis. It reads
no subsequent token before the caller handles that command, preserving
interactive streams, version selection and terminal `exit`.

| Owner / type | Retained value and lifetime | Invariant |
| --- | --- | --- |
| `smtlib::Parser` | Lexer, owned input when preloaded, selected language and terminal state | The common decoder and syntax validators serve both paths |
| [DirectSyntaxHandler](https://github.com/primo-solver/primo/blob/c3b16b66/src/smt/direct_syntax.hpp#L22) | Per-command values with owned `SExpr`, optional `TermId` and binding data; frames own syntax children, child IDs and operation names | Semantic values refer to the active frontend's manager; no view into a movable small string is retained |
| [Frontend::DirectBuilder](https://github.com/primo-solver/primo/blob/c3b16b66/src/smt/frontend.hpp#L41) | A synchronous borrow of the frontend, lexical-scope base and temporary side-assertion capture | It cannot outlive the frontend; successful completion balances its lexical scopes |
| [PreparedCommand](https://github.com/primo-solver/primo/blob/c3b16b66/src/smt/smt_session.hpp#L32) | Owned decoded command, private optional root/side IDs, deferred error and opaque lifetime/epoch/generation metadata | Destruction accesses only owned syntax and ordinary metadata, including after session destruction |
| `SmtSession::Implementation` | Frontend, original owned-command journal and current preparation identity | Only a generation-checked commit may append a prepared assertion and its side assertions |

A parent-frame address is valid only during `begin_frame`. Pushing a frame may
move the framing stack. The SMT handler stores an owned operation name and
copies needed IDs before any operation that can grow another container.
Term-manager calls use ID/scalar snapshots or owned rational values; they do
not retain `TermManager::get` references across construction calls.

Framing visits each token once with an explicit open-frame stack. It still
constructs the owned syntax needed by command decoding and journal replay.
The common decoder consumes mutable owned syntax, moving assertion/definition
payloads into the durable command. Handlers must not retain syntax borrows
across decoding; direct construction has completed before this transfer.
The shared grammar validators subsequently inspect the owned command syntax. The direct
subset avoids the translation builder's continuation traversal; opaque terms
retain that traversal. Rational arithmetic, hashing and macro expansion keep
their existing costs. Both tree and event choices share consumed-payload decoding and the
experimental symbol-byte membership table. This prototype has no shared typed
arenas or optimized batched lexer, and does not claim the paper's complete optimized algorithm.

## Direct terms, binders and opaque subtrees

Direct construction covers atoms, ordinary UF applications, parallel `let`,
Boolean `not`/`and`/`or`/`ite`, equality/distinctness, and the existing supported
linear arithmetic operations `+`, `-`, literal-coefficient `*`, literal-divisor
`/` and comparisons. Sort/arity restrictions remain those of the existing
frontend. Nullary definitions reuse their compiled values and captured side
assertions. Parameterized definition calls, quantifiers, annotations,
implication, `xor`, `div`, `mod` and `abs` use the existing iterative builder.

Opaque frames and opaque term roots omit dummy child-ID vector entries;
binding lists aggregate their owned name/ID pairs separately. Indexed command,
direct/let and binding-pair roles keep child IDs aligned with their syntax.
For an opaque subtree, every descendant is syntax-only before one builder call
under the current lexical environment. This prevents premature lookup of
quantified names and duplicate Boolean proxy/capture work. Existing macro
free-name visibility and effect-sensitive visitation order are preserved;
implication retains its reverse operand visitation through this fallback.

Parallel `let` introduces its scope after **all** RHS values are available.
For the expression below, the outer scope supplies `x = 10` while the two inner
RHS values are computed. The inner body then sees `x = 1` and `y = 10`:

```lisp
(let ((x 10))
  (let ((x 1) (y x))
    (+ x y)))
```

The result is `11`. Closing the inner body restores the outer scope. Strict
checking rejects duplicate names in one binding list; compatibility mode
retains last-binding-wins while still evaluating every RHS outside that list's
new scope. Quoted and ordinary spellings share canonical name identity.

In assumptions mode, the event interface builds owned syntax and uses the
ordinary persistent-frontend translation path. Direct manager preparation is
disabled there, so abandoning a preparation cannot discard the retained
engine's assertion-scope stack. This is a fast-path limitation, not an extension
of the accepted theory or command fragment.

## Preparation, commit and invalidation

[Session preparation and commit](https://github.com/primo-solver/primo/blob/c3b16b66/src/smt/smt_session.cpp#L487) separates a
complete parsed command from the session mutation that accepts it:

1. `prepare_next` invalidates an earlier pending preparation and checks that
   parser/session version and strictness policies agree. A new version
   declaration is handled at the normal completed-command boundary.
2. The handler creates direct values when an assertion has an active replay
   frontend. The ordinary decoder and grammar checks still finish before a
   `PreparedCommand` is returned. Semantic errors are deferred while framing
   completes; resource failure may abort immediately. No roots or journal
   entries are committed by preparation.
3. `execute(PreparedCommand)` checks the weak session-lifetime identity, pending
   command epoch, frontend generation and live manager before interpreting any
   prepared ID. A stale or foreign preparation yields an error while the
   current context remains usable.
4. Existing command-legality checks run before the deferred semantic error or
   prepared root is consumed. An accepted root and captured Boolean-argument
   side assertions use the same deduplication/emission trail as tree translation.
   The original owned command is then retained in the journal.
5. Abandoning translated replay work discards that transient frontend and later
   rebuilds from the unchanged journal. Reset, pop, query consumption/replay and
   intervening commands invalidate old preparations. The command epoch has an
   exhaustion guard rather than silently wrapping.

An unsupported grammar result can precede a deferred builder error. Such a
speculative fallback may have partially entered binder state, so its transient
frontend is discarded before later use. Script-semantic errors keep the normal
session termination rule. Pending syntax-only query commands can be skipped by
the no-solving probe without discarding an otherwise valid translated context.

No prepared object keeps a manager alive. A preparation from another session,
a reset/replayed generation or a destroyed owner cannot become valid merely
because a numerical `TermId` is reused. The source tests also retain preparations
after parser/input destruction and force term/symbol growth before committing.

## Measurement and implemented tests

The probe accepts an optional final `tree|events` selector. Lexer mode remains
a separate fixed-policy scan. Tree command mode retains `Parser::next_command()`; event command mode uses
the generic owned [tree handler](https://github.com/primo-solver/primo/blob/c3b16b66/src/smtlib/tree_handler.hpp#L14). Both
command modes decode and destroy owned commands without a session. Typed
modes retain normal journals/definition bodies and include their destruction
inside the measured work. Typed event mode uses the direct preparation/commit
boundary and skips queries/models without solving.

A benchmark profile's optional `parser` field supplies this final probe
argument. Omit it for historical six-argument probes. Production profiles use
explicit solver arguments such as `--smtlib-parser=events`. Binary identity,
arguments and reported backend are retained with the measurements. Independent
fixture checks must select `check_parser_references.py --parser events` to
exercise the event path; its omitted selector keeps the original probe call.
The version/policy generator accepts repeated `--solver-arg` values, so event
fuzz gates explicitly use `--solver-arg=--smtlib-parser=events`. Recorded
commands identify that selection; a passing tree-only run does not qualify
the event implementation.

Optional counters record handler atom attempts, omitted child-ID slots, direct application attempts,
parallel-let scopes, opaque terms, successful prepared-root commits and stale
rejections. A successful run is required before counts establish mechanism use.
Metrics stay disabled for timing comparisons. In event mode, `:time.parse-us`
contains complete input preparation, including semantic construction and replay
performed during that call. Replay time is charged once. The remaining
`:time.frontend-us` covers commit-side work; compare the dedicated probes for
separate lexical, syntax and typed costs across backends.

The [decoder lifetime test](https://github.com/primo-solver/primo/blob/c3b16b66/tests/unit/smtlib_parser_tests.cpp#L133) covers both ordinary and generic handlers through
strings and streams, including heap names retained after parser/input
destruction and zero decode-copy counters. This ownership integration awaits
fresh runtime qualification; prior prototype gates cover the earlier source.

The [parser tests](https://github.com/primo-solver/primo/blob/c3b16b66/tests/unit/smtlib_parser_tests.cpp#L181) instantiate a
count-only handler, exercise 20,000 nesting levels, malformed input, legacy
version switching and terminal boundaries. The
[session tests](https://github.com/primo-solver/primo/blob/c3b16b66/tests/unit/smt_session_tests.cpp#L877) add the eight-cell
parallel-let example, lexical macro capture, opaque nested binders, query
replay, stale/foreign/dead-owner preparations, an abandoned false assertion,
policy mismatch, strict/compatibility operator arities across all versions and
both backends, unsupported-fallback cleanup, assumptions push/pop, Boolean
UF side assertions and 4,096 long-name declarations forcing allocation growth.
The [probe smoke test](https://github.com/primo-solver/primo/blob/c3b16b66/tests/parser_probe_smoke.py#L1) compares both
backends/transports and asserts that direct counters are exercised. These are
written tests; runtime, ASan, fuzz, model and performance qualification remain
pending for this source prototype.

## Sources and implementation status

Onderka, Biere and Böving, *Blazing-Fast SMT-LIB Parsing for Rust and Lean*,
arXiv:2611.00185v1 (30 October 2026), §3 and §§4.2–4.3,
{cite:p}`onderka2026blazing`, motivates handler-defined values, explicit frames
and completed-command boundaries. The
[pinned specification contract and original checklist](../papers/blazing-smtlib.md)
provides the supported grammar and SMT-LIB §3.6.1 binding semantics.

The C++ role mapping, generation/epoch protocol, durable syntax retention,
side-assertion transaction and fallback policy are original Primo design
choices. The direct subset is implemented as source for qualification; parser
arenas, a full optimized dispatch loop and a formal correctness proof are not
implemented. The frozen timing/correctness criteria decide promotion; a
rejected event implementation and option will be removed with its evidence
retained.
