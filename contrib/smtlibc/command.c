#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "smtlib.h"

// Predictive command parser. See docs/implementation/frontend.md and
// SMT-LIB 2.7 Appendix B. The same term syntax serves all theories.
typedef enum {
  DONE,
  NAME,
  NUMBER,
  STRING,
  KEY,
  VALUE,
  SORT,
  TERM,
  SORTS,
  NAMES,
  PARAMS,
  ASSUMPTIONS,
  VALUES,
  CLOSE,
  SORT_TAIL,
  NAME_TAIL,
  PARAM_TAIL,
  TERM_HEAD,
  TERM_TAIL,
  BINDINGS,
  FIRST_BINDING,
  BINDING_TAIL,
  ATTRIBUTES,
  FIRST_ATTRIBUTE,
  OPTIONAL_VALUE,
  SEXPRS
} task;

typedef struct {
  const char* name;
  smt_command_kind kind;
  task fields[4];
} schema;

static const schema commands[] = {{"set-logic", SMT_CMD_SET_LOGIC, {NAME}},
                                  {"set-info", SMT_CMD_SET_INFO, {KEY, OPTIONAL_VALUE}},
                                  {"set-option", SMT_CMD_SET_OPTION, {KEY, OPTIONAL_VALUE}},
                                  {"declare-sort", SMT_CMD_DECLARE_SORT, {NAME, NUMBER}},
                                  {"define-sort", SMT_CMD_DEFINE_SORT, {NAME, NAMES, SORT}},
                                  {"declare-const", SMT_CMD_DECLARE_CONST, {NAME, SORT}},
                                  {"declare-fun", SMT_CMD_DECLARE_FUN, {NAME, SORTS, SORT}},
                                  {"define-const", SMT_CMD_DEFINE_CONST, {NAME, SORT, TERM}},
                                  {"define-fun", SMT_CMD_DEFINE_FUN, {NAME, PARAMS, SORT, TERM}},
                                  {"assert", SMT_CMD_ASSERT, {TERM}},
                                  {"check-sat", SMT_CMD_CHECK_SAT, {DONE}},
                                  {"check-sat-assuming", SMT_CMD_CHECK_SAT_ASSUMING, {ASSUMPTIONS}},
                                  {"push", SMT_CMD_PUSH, {NUMBER}},
                                  {"pop", SMT_CMD_POP, {NUMBER}},
                                  {"reset", SMT_CMD_RESET, {DONE}},
                                  {"reset-assertions", SMT_CMD_RESET_ASSERTIONS, {DONE}},
                                  {"get-assertions", SMT_CMD_GET_ASSERTIONS, {DONE}},
                                  {"get-assignment", SMT_CMD_GET_ASSIGNMENT, {DONE}},
                                  {"get-info", SMT_CMD_GET_INFO, {KEY}},
                                  {"get-model", SMT_CMD_GET_MODEL, {DONE}},
                                  {"get-option", SMT_CMD_GET_OPTION, {KEY}},
                                  {"get-proof", SMT_CMD_GET_PROOF, {DONE}},
                                  {"get-unsat-assumptions", SMT_CMD_GET_UNSAT_ASSUMPTIONS, {DONE}},
                                  {"get-unsat-core", SMT_CMD_GET_UNSAT_CORE, {DONE}},
                                  {"get-value", SMT_CMD_GET_VALUE, {VALUES}},
                                  {"echo", SMT_CMD_ECHO, {STRING}},
                                  {"exit", SMT_CMD_EXIT, {DONE}}};

static bool matches(const smt_reader* r, smt_event e, const char* text) {
  return e.length == strlen(text) && !memcmp(r->data + e.offset, text, e.length);
}

static const schema* lookup(const smt_reader* r, smt_event e) {
  for (size_t i = 0; i < sizeof(commands) / sizeof(*commands); ++i)
    if (matches(r, e, commands[i].name)) return &commands[i];
  return NULL;
}

static bool symbol(const smt_reader* r, smt_event e) {
  if (e.kind == SMT_QUOTED) return true;
  if (e.kind != SMT_WORD) return false;
  static const char* const reserved[] = {"BINARY",
                                         "DECIMAL",
                                         "HEXADECIMAL",
                                         "NUMERAL",
                                         "STRING",
                                         "_",
                                         "!",
                                         "as",
                                         "lambda",
                                         "let",
                                         "exists",
                                         "forall",
                                         "match",
                                         "par",
                                         "declare-datatype",
                                         "declare-datatypes",
                                         "declare-sort-parameter",
                                         "define-fun-rec",
                                         "define-funs-rec"};
  for (size_t i = 0; i < sizeof(reserved) / sizeof(*reserved); ++i)
    if (matches(r, e, reserved[i])) return false;
  return !lookup(r, e);
}

typedef struct {
  task* items;
  size_t count, capacity;
} stack;

// Each step consumes one token and schedules at most four more tasks.
// No address into the stack survives a growth operation.
static bool reserve_step(stack* s) {
  if (s->capacity - s->count >= 4) return true;
  if (s->capacity > SIZE_MAX / sizeof(task) / 2) return false;
  size_t n = s->capacity ? 2 * s->capacity : 16;
  task* items = realloc(s->items, n * sizeof(task));
  if (!items) return false;
  s->items = items;
  s->capacity = n;
  return true;
}

static void push(stack* s, task t) { s->items[s->count++] = t; }

static const char* step(stack* s, task t, const smt_reader* r, smt_event e) {
  bool open = e.kind == SMT_OPEN, close = e.kind == SMT_CLOSE;
  switch (t) {
    case NAME:
      return symbol(r, e) ? NULL : "expected symbol";
    case NUMBER:
      return e.kind == SMT_NUMERAL ? NULL : "expected numeral";
    case STRING:
      return e.kind == SMT_STRING ? NULL : "expected string";
    case KEY:
      return e.kind == SMT_KEYWORD ? NULL : "expected keyword";
    case CLOSE:
      return close ? NULL : "expected closing parenthesis";
    case SORT:
      if (!open) return symbol(r, e) ? NULL : "expected sort";
      push(s, SORT_TAIL);
      push(s, SORT);
      push(s, NAME);
      break;
    case SORTS:
    case NAMES:
    case PARAMS:
    case ASSUMPTIONS:
    case VALUES:
      if (!open) return "expected list";
      if (t == SORTS)
        push(s, SORT_TAIL);
      else if (t == NAMES)
        push(s, NAME_TAIL);
      else if (t == PARAMS)
        push(s, PARAM_TAIL);
      else {
        push(s, TERM_TAIL);
        if (t == VALUES) push(s, TERM);
      }
      break;
    case PARAM_TAIL:
    case FIRST_BINDING:
    case BINDING_TAIL:
      if (close && t != FIRST_BINDING) break;
      if (!open) return "expected binding pair";
      push(s, t == PARAM_TAIL ? PARAM_TAIL : BINDING_TAIL);
      push(s, CLOSE);
      push(s, t == PARAM_TAIL ? SORT : TERM);
      push(s, NAME);
      break;
    case BINDINGS:
      if (!open) return "expected let binding list";
      push(s, FIRST_BINDING);
      break;
    case SORT_TAIL:
    case NAME_TAIL:
    case TERM_TAIL:
      if (close) break;
      push(s, t);
      return step(s, t == SORT_TAIL ? SORT : t == NAME_TAIL ? NAME : TERM, r, e);
    case TERM_HEAD:
      if (e.kind == SMT_WORD && matches(r, e, "let")) {
        push(s, CLOSE);
        push(s, TERM);
        push(s, BINDINGS);
      } else if (e.kind == SMT_WORD && matches(r, e, "!")) {
        push(s, FIRST_ATTRIBUTE);
        push(s, TERM);
      } else {
        if (!symbol(r, e)) return "expected function symbol or supported term operator";
        push(s, TERM_TAIL);
        push(s, TERM);
      }
      break;
    case ATTRIBUTES:
    case FIRST_ATTRIBUTE:
      if (close && t == ATTRIBUTES) break;
      if (e.kind != SMT_KEYWORD) return "expected annotation keyword";
      push(s, OPTIONAL_VALUE);
      break;
    case OPTIONAL_VALUE:
      if (close) break;
      if (e.kind == SMT_KEYWORD) {
        push(s, OPTIONAL_VALUE);
        break;
      }
      push(s, ATTRIBUTES);
      return step(s, VALUE, r, e);
    case TERM:
    case VALUE:
      if (open)
        push(s, t == TERM ? TERM_HEAD : SEXPRS);
      else if (!symbol(r, e) && e.kind != SMT_NUMERAL && e.kind != SMT_DECIMAL &&
               e.kind != SMT_STRING && e.kind != SMT_HEX && e.kind != SMT_BINARY)
        return t == TERM ? "expected term" : "expected attribute value";
      break;
    case SEXPRS:
      if (!close) push(s, SEXPRS);
      if (open) push(s, SEXPRS);
      break;
    case DONE:
      return "unexpected field";
  }
  return NULL;
}

static smt_command error(smt_reader* r, size_t offset, const char* message) {
  r->pos = offset;
  r->error = message;
  return (smt_command){.kind = SMT_CMD_ERROR, .source = {offset, 0}};
}

static smt_command parse(smt_reader* r, stack* s) {
  if (r->error) return error(r, r->pos, r->error);
  if (r->depth) return error(r, r->pos, "expected command boundary");
  smt_event e = smt_next(r);
  if (e.kind == SMT_EOF) return (smt_command){.kind = SMT_CMD_EOF, .source = {e.offset, 0}};
  if (e.kind == SMT_ERROR) return error(r, e.offset, r->error);
  smt_command cmd = {.source = {e.offset, 0}};
  e = smt_next(r);
  if (e.kind == SMT_ERROR) return error(r, e.offset, r->error);
  const schema* spec = lookup(r, e);
  if (!spec) return error(r, e.offset, "unsupported command");
  cmd.kind = spec->kind;
  cmd.head = (smt_span){e.offset, e.length};
  for (;;) {
    e = smt_next(r);
    if (e.kind == SMT_ERROR) return error(r, e.offset, r->error);
    if (!reserve_step(s)) return error(r, e.offset, "command stack allocation failed");
    if (!s->count) {
      task field = cmd.count == 4 ? DONE : spec->fields[cmd.count];
      if (e.kind == SMT_END_COMMAND) {
        if (field != DONE && field != OPTIONAL_VALUE)
          return error(r, e.offset, "missing command argument");
        cmd.source.length = r->pos - cmd.source.offset;
        return cmd;
      }
      if (field == DONE) return error(r, e.offset, "extra command argument");
      cmd.args[cmd.count].offset = e.offset;
      push(s, field == OPTIONAL_VALUE ? VALUE : field);
    }
    if (e.kind == SMT_END_COMMAND) return error(r, e.offset, "incomplete command argument");
    task next = s->items[--s->count];
    const char* message = step(s, next, r, e);
    if (message) return error(r, e.offset, message);
    if (!s->count) {
      cmd.args[cmd.count].length = r->pos - cmd.args[cmd.count].offset;
      ++cmd.count;
    }
  }
}

smt_command smt_next_command(smt_reader* r) {
  stack s = {0};
  smt_command cmd = parse(r, &s);
  free(s.items);
  return cmd;
}
