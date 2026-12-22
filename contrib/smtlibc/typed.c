#include "typed.h"

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "smtlib.h"

// Storage and typing invariants are described in docs/implementation/frontend.md.
// All growing arrays are addressed by index during construction.
#define VECTOR(T)  \
  struct {         \
    T* data;       \
    size_t n, cap; \
  }
#define NONE SIZE_MAX

static void* grow(void* data, size_t* capacity, size_t width) {
  if (*capacity > SIZE_MAX / width / 2) return NULL;
  size_t n = *capacity ? 2 * *capacity : 16;
  void* p = realloc(data, n * width);
  if (p) *capacity = n;
  return p;
}

typedef struct {
  size_t hash, index;
} slot;

typedef struct {
  slot* slots;
  size_t capacity;
} table;

static size_t mix(size_t h, size_t x) { return h ^ (x + 0x9e3779b9u + (h << 6) + (h >> 2)); }

static size_t probe(const table* t, size_t hash) { return hash & (t->capacity - 1); }

// Zero denotes an empty slot. Stored indices are biased by one.
static bool reserve(table* t, size_t used) {
  if (used < t->capacity / 2) return true;
  if (t->capacity > SIZE_MAX / sizeof(slot) / 2) return false;
  table next = {.capacity = t->capacity ? 2 * t->capacity : 32};
  next.slots = calloc(next.capacity, sizeof(slot));
  if (!next.slots) return false;
  for (size_t i = 0; i < t->capacity; ++i) {
    slot s = t->slots[i];
    if (!s.index) continue;
    size_t j = probe(&next, s.hash);
    while (next.slots[j].index) j = probe(&next, j + 1);
    next.slots[j] = s;
  }
  free(t->slots);
  *t = next;
  return true;
}

struct smt_problem {
  bool complete_query;
#ifdef SMTLIBC_TEST_PROBES
  size_t occupied;
#endif
  VECTOR(smt_span) sorts;
  VECTOR(smt_signature) functions;
  VECTOR(smt_node) nodes;
  VECTOR(smt_assertion) assertions;
  VECTOR(smt_annotation) annotations;
};

typedef struct {
  const char* bytes;
  size_t length;
  smt_operator op;
  size_t sort, function, active;
} name;

typedef struct {
  size_t symbol, value, previous, offset;
} binding;

typedef enum { APP, RHS, BODY, ANNOTATED } phase;
typedef struct {
  phase state;
  size_t mark, offset, symbol, outer_ref;
} frame;

typedef struct {
  smt_problem* p;
  smt_reader input;
  smt_diagnostic diag;
  table symbols, terms;
  VECTOR(name) names;
  VECTOR(size_t) values;
  VECTOR(binding) trail;
  VECTOR(frame) frames;
  VECTOR(size_t) domain;
  size_t min_ref;
  bool extra, has_templates;
  VECTOR(size_t) published, scopes;
} builder;

static bool fail(builder* b, size_t offset, const char* message) {
  b->diag = (smt_diagnostic){message, offset};
  return false;
}

#define PUSH(v, item)                                              \
  do {                                                             \
    if ((v).n == (v).cap) {                                        \
      void* storage = grow((v).data, &(v).cap, sizeof(*(v).data)); \
      if (!storage) return fail(b, b->input.pos, "out of memory"); \
      (v).data = storage;                                          \
    }                                                              \
    (v).data[(v).n++] = (item);                                    \
  } while (0)

static bool equal(const builder* b, smt_span text, const char* literal) {
  return text.length == strlen(literal) &&
         !memcmp(b->input.data + text.offset, literal, text.length);
}

static smt_operator builtin(const builder* b, smt_span text) {
  static const char* const core[] = {"",    "true", "false", "not",      "and", "or",
                                     "xor", "=>",   "=",     "distinct", "ite"};
  for (int i = SMT_TRUE; i <= SMT_ITE; ++i)
    if (equal(b, text, core[i])) return (smt_operator)i;
  return SMT_USER;
}

static smt_span spelling(smt_event e) {
  smt_span text = {e.offset, e.length};
  if (e.kind == SMT_QUOTED) {
    ++text.offset;
    text.length -= 2;
  }
  return text;
}

static bool intern(builder* b, smt_event e, size_t* id) {
  if (e.kind != SMT_WORD && e.kind != SMT_QUOTED)
    return fail(b, e.offset, "expected a simple name in QF_UF");
  smt_span text = spelling(e);
  const char* bytes = b->input.data + text.offset;
  if (!b->extra && text.length && (*bytes == '@' || *bytes == '.'))
    return fail(b, e.offset, "reserved name");
  size_t h = 0;
  for (size_t i = 0; i < text.length; ++i) h = mix(h, (unsigned char)bytes[i]);
  table* t = &b->symbols;
  if (!reserve(t, b->names.n)) return fail(b, e.offset, "out of memory");
  size_t i = probe(t, h);
  while (t->slots[i].index) {
    size_t n = t->slots[i].index - 1;
    name prev = b->names.data[n];
    if (t->slots[i].hash == h && text.length == prev.length &&
        !memcmp(bytes, prev.bytes, text.length)) {
      *id = n;
      return true;
    }
    i = probe(t, i + 1);
  }
  name fresh = {bytes, text.length, builtin(b, text), equal(b, text, "Bool") ? 0 : NONE,
                NONE,  NONE};
  *id = b->names.n;
  PUSH(b->names, fresh);
  t->slots[i] = (slot){h, *id + 1};
  return true;
}

static bool sort_id(builder* b, smt_event e, size_t* sort) {
  size_t id;
  if (!intern(b, e, &id)) return false;
  *sort = b->names.data[id].sort;
  return *sort != NONE || fail(b, e.offset, "undeclared sort");
}

static size_t* copy_ids(const size_t* ids, size_t n) {
  if (!n) return NULL;
  size_t* copy = malloc(n * sizeof(*copy));
  if (copy) memcpy(copy, ids, n * sizeof(*copy));
  return copy;
}

static bool term(builder* b, smt_span source, size_t* root);

static void restore(builder* b, size_t mark) {
  while (b->trail.n > mark) {
    binding item = b->trail.data[--b->trail.n];
    b->names.data[item.symbol].active = item.previous;
  }
}

static bool publish(builder* b, size_t id, smt_signature sig) {
  if (b->names.data[id].function != NONE || b->names.data[id].op != SMT_USER)
    return fail(b, sig.name.offset, "duplicate function");
  size_t f = b->p->functions.n;
  PUSH(b->p->functions, sig);
  if (sig.arity) {
    size_t* domain = copy_ids(b->domain.data, sig.arity);
    if (!domain) return fail(b, sig.name.offset, "out of memory");
    b->p->functions.data[f].domain = domain;
  }
  if (sig.kind != SMT_DECLARATION) b->has_templates = true;
  if (b->extra) PUSH(b->published, id);
  b->names.data[id].function = f;
  return true;
}

// A fresh leaf per formal keeps different templates disjoint even when the
// name and sort coincide. Applications refer to a template without copying it.
static bool formal(builder* b) {
  smt_event e = smt_next(&b->input);
  size_t id, sort;
  if (!intern(b, e, &id) || !sort_id(b, smt_next(&b->input), &sort)) return false;
  if (b->names.data[id].op != SMT_USER) return fail(b, e.offset, "cannot bind Core symbol");
  if (b->names.data[id].active != NONE) return fail(b, e.offset, "duplicate parameter");
  smt_next(&b->input);  // End of sorted parameter.
  binding arg = {id, b->p->nodes.n, NONE, e.offset};
  smt_node node = {.op = SMT_PARAMETER, .sort = sort, .function = NONE};
  PUSH(b->p->nodes, node);
  PUSH(b->domain, sort);
  b->names.data[id].active = b->trail.n;
  PUSH(b->trail, arg);
  return true;
}

static bool declare(builder* b, smt_command c) {
  smt_command_kind kind = c.kind;
  smt_event e = smt_next(&b->input);
  size_t id;
  if (!intern(b, e, &id)) return false;
  name n = b->names.data[id];
  smt_span declared = spelling(e);
  smt_problem* p = b->p;
  if (kind == SMT_CMD_DECLARE_SORT) {
    if (n.sort != NONE) return fail(b, e.offset, "duplicate sort");
    e = smt_next(&b->input);
    if (e.length != 1 || b->input.data[e.offset] != '0')
      return fail(b, e.offset, "only nullary sorts supported");
    b->names.data[id].sort = p->sorts.n;
    PUSH(p->sorts, declared);
    return true;
  }
  if (n.op != SMT_USER || n.function != NONE) return fail(b, e.offset, "duplicate function");
  b->domain.n = 0;
  bool definition = kind == SMT_CMD_DEFINE_FUN || kind == SMT_CMD_DEFINE_CONST;
  smt_signature sig = {.name = declared,
                       .source = c.source,
                       .first_parameter = p->nodes.n,
                       .kind = definition ? SMT_DEFINITION : SMT_DECLARATION};
  if (kind == SMT_CMD_DECLARE_FUN || kind == SMT_CMD_DEFINE_FUN) {
    smt_next(&b->input);
    while ((e = smt_next(&b->input)).kind != SMT_CLOSE) {
      if (definition) {
        if (!formal(b)) return false;
      } else {
        size_t sort;
        if (!sort_id(b, e, &sort)) return false;
        PUSH(b->domain, sort);
      }
    }
  }
  sig.arity = b->domain.n;
  if (!sort_id(b, smt_next(&b->input), &sig.result)) return false;
  if (definition) {
    smt_span body = c.args[c.count - 1];
    if (!term(b, body, &sig.body)) return false;
    restore(b, 0);
    if (p->nodes.data[sig.body].sort != sig.result)
      return fail(b, body.offset, "definition result sort mismatch");
  }
  // SMT-LIB 2.7 section 4.2. The body cannot refer to its own definition.
  return publish(b, id, sig);
}

static size_t child_sort(const builder* b, const smt_node* node, size_t i) {
  return b->p->nodes.data[node->children[i]].sort;
}

// SMT-LIB Core, 2024-07-21. Retain n-ary operators exactly as applied.
static bool rank(builder* b, smt_node* node, size_t offset) {
  size_t n = node->arity;
  node->sort = 0;
  switch (node->op) {
    case SMT_PARAMETER:
      return fail(b, offset, "unexpected formal application");
    case SMT_CALL:
    case SMT_USER: {
      smt_signature sig = b->p->functions.data[node->function];
      if (n != sig.arity) return fail(b, offset, "wrong function arity");
      for (size_t i = 0; i < n; ++i)
        if (child_sort(b, node, i) != sig.domain[i])
          return fail(b, offset, "argument sort mismatch");
      node->sort = sig.result;
      return true;
    }
    case SMT_TRUE:
    case SMT_FALSE:
      return !n || fail(b, offset, "constant applied to arguments");
    case SMT_ITE:
      if (n != 3 || child_sort(b, node, 0) != 0 || child_sort(b, node, 1) != child_sort(b, node, 2))
        return fail(b, offset, "expected Boolean condition and matching ite branches");
      node->sort = child_sort(b, node, 1);
      return true;
    case SMT_EQ:
    case SMT_DISTINCT:
      if (n < 2) return fail(b, offset, "expected at least two arguments");
      for (size_t i = 1; i < n; ++i)
        if (child_sort(b, node, i) != child_sort(b, node, 0))
          return fail(b, offset, "incompatible sorts");
      return true;
    case SMT_NOT:
    case SMT_AND:
    case SMT_OR:
    case SMT_XOR:
    case SMT_IMPLIES:
      if (node->op == SMT_NOT ? n != 1 : n < 2) return fail(b, offset, "wrong Boolean arity");
      for (size_t i = 0; i < n; ++i)
        if (child_sort(b, node, i) != 0) return fail(b, offset, "expected Boolean operand");
      return true;
  }
  return fail(b, offset, "unsupported operator");
}

static bool intern_node(builder* b, smt_node node, size_t offset, size_t* id) {
  size_t arity = node.arity;
  if (!rank(b, &node, offset)) return false;
  size_t hash = mix((size_t)node.op, node.function);
  for (size_t j = 0; j < arity; ++j) hash = mix(hash, node.children[j]);
  // Sequential signature IDs can form long clusters under a power-of-two mask.
  // Spread the final key before both insertion and rehashing (frontend.md).
  hash ^= hash >> 16;
  hash *= 0x9e3779b9u;
  hash ^= hash >> 16;
  table* t = &b->terms;
  smt_problem* p = b->p;
  if (!reserve(t, p->nodes.n)) return fail(b, offset, "out of memory");
  size_t i = probe(t, hash);
  while (t->slots[i].index) {
#ifdef SMTLIBC_TEST_PROBES
    ++p->occupied;
#endif
    smt_node old = p->nodes.data[t->slots[i].index - 1];
    if (t->slots[i].hash == hash && old.op == node.op && old.function == node.function &&
        old.arity == arity &&
        (!arity || !memcmp(old.children, node.children, arity * sizeof(size_t))))
      break;
    i = probe(t, i + 1);
  }
  if (!t->slots[i].index) {
    const size_t* children = node.children;
    node.children = NULL;
    PUSH(p->nodes, node);
    smt_node* stored = &p->nodes.data[p->nodes.n - 1];
    stored->children = copy_ids(children, arity);
    if (arity && !stored->children) return fail(b, offset, "out of memory");
    t->slots[i] = (slot){hash, p->nodes.n};
  }
  *id = t->slots[i].index - 1;
  return true;
}

static bool apply(builder* b, frame f) {
  name n = b->names.data[f.symbol];
  size_t arity = b->values.n - f.mark;
  if (n.active != NONE) {
    if (arity) return fail(b, f.offset, "bound variable used as function");
    if (n.active < b->min_ref) b->min_ref = n.active;
    size_t value = b->trail.data[n.active].value;
    PUSH(b->values, value);
    return true;
  }
  if (n.op == SMT_USER && n.function == NONE) return fail(b, f.offset, "undeclared function");
  smt_node node = {n.op, n.function, 0, arity, arity ? b->values.data + f.mark : NULL};
  if (n.op == SMT_USER && b->p->functions.data[n.function].kind != SMT_DECLARATION)
    node.op = SMT_CALL;
  size_t result;
  if (!intern_node(b, node, f.offset, &result)) return false;
  b->values.n = f.mark;
  PUSH(b->values, result);
  return true;
}

// The command parser has already checked parentheses, binding pairs and
// nonempty let lists. Replay only that validated syntax, without an AST.
static bool binder(builder* b, frame* f) {
  smt_event e = smt_next(&b->input);
  f->offset = e.offset;
  if (!intern(b, e, &f->symbol)) return false;
  return b->names.data[f->symbol].op == SMT_USER || fail(b, e.offset, "cannot bind Core symbol");
}

static bool finish_rhs(builder* b, frame f) {
  if (!b->values.n) return fail(b, f.offset, "missing binding value");
  size_t value = b->values.data[--b->values.n];
  binding item = {f.symbol, value, b->names.data[f.symbol].active, f.offset};
  PUSH(b->trail, item);
  smt_event next = smt_next(&b->input);
  if (next.kind == SMT_OPEN) {
    if (!binder(b, &f)) return false;
  } else {
    // SMT-LIB 2.7 section 3.6 (3.5). No sibling is visible until now.
    for (size_t i = f.mark; i < b->trail.n; ++i) {
      name* n = &b->names.data[b->trail.data[i].symbol];
      if (n->active != NONE && n->active >= f.mark)
        return fail(b, b->trail.data[i].offset, "duplicate let binding");
      n->active = i;
    }
    f.state = BODY;
  }
  PUSH(b->frames, f);
  return true;
}

// Section 4.1.6. Attach metadata to occurrences, never to shared nodes.
// The minimum referenced binding index detects free variables even after
// let aliases have been replaced by the ID of a closed value.
static bool annotate(builder* b, frame f, smt_event e) {
  size_t depth = b->input.depth;
  size_t id = NONE;
  smt_span label = {0};
  for (;;) {
    if (e.kind == SMT_CLOSE && b->input.depth < depth) break;
    if (e.kind == SMT_ERROR || e.kind == SMT_EOF || e.kind == SMT_END_COMMAND)
      return fail(b, e.offset, "incomplete annotation");
    if (b->input.depth == depth && e.kind == SMT_KEYWORD) {
      if (equal(b, spelling(e), ":pattern"))
        return fail(b, e.offset, "pattern unsupported in QF_UF");
      if (equal(b, spelling(e), ":named")) {
        if (b->extra) return fail(b, e.offset, "use a scoped definition for proof names");
        if (id != NONE) return fail(b, e.offset, "multiple :named attributes");
        if (b->min_ref < f.mark) return fail(b, e.offset, "named term must be closed");
        smt_event symbol = smt_next(&b->input);
        if (!intern(b, symbol, &id)) return false;
        label = spelling(symbol);
      }
    }
    e = smt_next(&b->input);
  }
  if (f.outer_ref < b->min_ref) b->min_ref = f.outer_ref;
  if (!b->values.n) return fail(b, f.offset, "missing annotated term");
  smt_annotation a = {{f.offset, b->input.pos - f.offset}, b->values.data[b->values.n - 1], NONE};
  if (id != NONE) {
    smt_signature sig = {.name = label,
                         .result = b->p->nodes.data[a.term].sort,
                         .kind = SMT_LABEL,
                         .body = a.term,
                         .source = a.source};
    a.label = b->p->functions.n;
    if (!publish(b, id, sig)) return false;
  }
  PUSH(b->p->annotations, a);
  return true;
}

static bool term(builder* b, smt_span source, size_t* root) {
  size_t base = b->trail.n;
  b->min_ref = NONE;
  b->values.n = 0;
  while (b->input.pos < source.offset + source.length) {
    smt_event e = smt_next(&b->input);
    if (e.kind == SMT_ERROR) return fail(b, e.offset, b->input.error);
    if (e.kind == SMT_END_COMMAND) break;
    if (e.kind == SMT_KEYWORD && b->frames.n &&
        b->frames.data[b->frames.n - 1].state == ANNOTATED) {
      frame f = b->frames.data[--b->frames.n];
      if (!annotate(b, f, e)) return false;
      continue;
    }
    if (e.kind == SMT_CLOSE) {
      if (!b->frames.n) return fail(b, e.offset, "unexpected closing parenthesis");
      frame f = b->frames.data[--b->frames.n];
      if (f.state == APP) {
        if (!apply(b, f)) return false;
      } else if (f.state == RHS) {
        if (!finish_rhs(b, f)) return false;
      } else if (f.state == BODY) {
        restore(b, f.mark);
      } else
        return fail(b, e.offset, "missing annotation keyword");
      continue;
    }
    bool open = e.kind == SMT_OPEN;
    size_t start = e.offset;
    if (open) e = smt_next(&b->input);
    frame f = {.state = APP, .mark = b->values.n, .offset = e.offset};
    if (open && e.kind == SMT_WORD && equal(b, (smt_span){e.offset, e.length}, "let")) {
      f.state = RHS;
      f.mark = b->trail.n;
      smt_next(&b->input);  // Binding list.
      smt_next(&b->input);  // First pair.
      if (!binder(b, &f)) return false;
    } else if (open && e.kind == SMT_WORD && equal(b, spelling(e), "!")) {
      f.state = ANNOTATED;
      f.offset = start;
      f.mark = b->trail.n;
      f.outer_ref = b->min_ref;
      b->min_ref = NONE;
    } else if (!intern(b, e, &f.symbol))
      return false;
    if (open) {
      PUSH(b->frames, f);
    } else if (!apply(b, f))
      return false;
  }
  if (b->values.n != 1 || b->frames.n || b->trail.n != base)
    return fail(b, source.offset, "incomplete term");
  *root = b->values.data[0];
  return true;
}

static bool assertion(builder* b, smt_span source) {
  size_t root;
  if (!term(b, source, &root)) return false;
  if (b->p->nodes.data[root].sort != 0) return fail(b, source.offset, "assertion must be Boolean");
  smt_assertion a = {source, root};
  PUSH(b->p->assertions, a);
  return true;
}

static bool script(builder* b) {
  smt_span boolean = {0};
  PUSH(b->p->sorts, boolean);
  smt_reader commands = b->input;
  bool logic = false, started = false, checked = false, exited = false;
  for (;;) {
    b->input = commands;
    smt_command c = smt_next_command(&commands);
    if (c.kind == SMT_CMD_ERROR) return fail(b, c.source.offset, commands.error);
    if (c.kind == SMT_CMD_EOF) return true;
    if (exited) return fail(b, c.head.offset, "command after exit");
    if (c.kind == SMT_CMD_EXIT) {
      exited = true;
      continue;
    }
    if (c.kind == SMT_CMD_SET_INFO) continue;
    if (checked) return fail(b, c.head.offset, "only one nonincremental query supported");
    if (c.kind == SMT_CMD_SET_LOGIC) {
      if (logic || started || !equal(b, c.args[0], "QF_UF"))
        return fail(b, c.args[0].offset, "expected a single initial QF_UF logic");
      logic = true;
      continue;
    }
    started = true;
    smt_next(&b->input);
    smt_next(&b->input);
    switch (c.kind) {
      case SMT_CMD_CHECK_SAT:
        b->p->complete_query = logic;
        checked = true;
        break;
      case SMT_CMD_DECLARE_SORT:
      case SMT_CMD_DECLARE_CONST:
      case SMT_CMD_DECLARE_FUN:
      case SMT_CMD_DEFINE_FUN:
      case SMT_CMD_DEFINE_CONST:
        if (!declare(b, c)) return false;
        break;
      case SMT_CMD_ASSERT:
        if (!assertion(b, c.args[0])) return false;
        break;
      default:
        return fail(b, c.head.offset, "unsupported command in typed QF_UF input");
    }
  }
}

void smt_problem_free(smt_problem* p) {
  if (!p) return;
  for (size_t i = 0; i < p->nodes.n; ++i) free((void*)p->nodes.data[i].children);
  for (size_t i = 0; i < p->functions.n; ++i) free((void*)p->functions.data[i].domain);
  free(p->sorts.data);
  free(p->functions.data);
  free(p->nodes.data);
  free(p->assertions.data);
  free(p->annotations.data);
  free(p);
}

static void release_builder(builder* b) {
  free(b->names.data);
  free(b->symbols.slots);
  free(b->terms.slots);
  free(b->values.data);
  free(b->frames.data);
  free(b->trail.data);
  free(b->domain.data);
  free(b->published.data);
  free(b->scopes.data);
}

smt_problem* smt_parse_uf(const char* data, size_t size, smt_diagnostic* diag) {
  builder b = {.p = calloc(1, sizeof(smt_problem)), .input = smt_read(data, size)};
  if (!b.p)
    fail(&b, 0, "out of memory");
  else if (!script(&b)) {
    smt_problem_free(b.p);
    b.p = NULL;
  }
  release_builder(&b);
  if (diag) *diag = b.diag;
  return b.p;
}

bool smt_has_complete_query(const smt_problem* p) { return p->complete_query; }
#ifdef SMTLIBC_TEST_PROBES
size_t smt_term_probes(const smt_problem* p) { return p->occupied; }
#endif
size_t smt_sort_count(const smt_problem* p) { return p->sorts.n; }
size_t smt_signature_count(const smt_problem* p) { return p->functions.n; }
size_t smt_node_count(const smt_problem* p) { return p->nodes.n; }
size_t smt_assertion_count(const smt_problem* p) { return p->assertions.n; }
const smt_span* smt_sort_name(const smt_problem* p, size_t i) {
  return i && i < p->sorts.n ? &p->sorts.data[i] : NULL;
}
const smt_signature* smt_get_signature(const smt_problem* p, size_t i) {
  return i < p->functions.n ? &p->functions.data[i] : NULL;
}
const smt_node* smt_get_node(const smt_problem* p, size_t i) {
  return i < p->nodes.n ? &p->nodes.data[i] : NULL;
}
const smt_assertion* smt_get_assertion(const smt_problem* p, size_t i) {
  return i < p->assertions.n ? &p->assertions.data[i] : NULL;
}

size_t smt_annotation_count(const smt_problem* p) { return p->annotations.n; }
const smt_annotation* smt_get_annotation(const smt_problem* p, size_t i) {
  return i < p->annotations.n ? &p->annotations.data[i] : NULL;
}

// See docs/implementation/frontend.md. The caller owns proof command
// structure and decides when a lexical scope ends. Locals never become
// source assertions and pop never recycles a term or signature ID.
struct smt_uf_session {
  builder state;
  const char* data;
  size_t length;
};

void smt_uf_close(smt_uf_session* s) {
  if (!s) return;
  release_builder(&s->state);
  smt_problem_free(s->state.p);
  free(s);
}
smt_uf_session* smt_uf_open(const char* source, size_t size, const char* extra, size_t length,
                            smt_diagnostic* diag) {
  smt_uf_session* s = calloc(1, sizeof(*s));
  if (!s || !(s->state.p = calloc(1, sizeof(smt_problem)))) {
    free(s);
    if (diag) *diag = (smt_diagnostic){"out of memory", 0};
    return NULL;
  }
  builder* b = &s->state;
  b->input = smt_read(source, size);
  bool ok = script(b);
  if (diag) *diag = b->diag;
  if (!ok) {
    smt_uf_close(s);
    return NULL;
  }
  b->extra = true;
  s->data = extra;
  s->length = length;
  b->input = smt_read(extra, length);
  return s;
}
const smt_problem* smt_uf_graph(const smt_uf_session* s) { return s->state.p; }
smt_diagnostic smt_uf_error(const smt_uf_session* s) { return s->state.diag; }
static bool cursor_ok(smt_uf_session* s, smt_reader* r) {
  builder* b = &s->state;
  if (b->diag.message) return false;
  if (r->data != s->data || r->size != s->length || r->pos > r->size)
    return fail(b, 0, "wrong term buffer");
  b->input = *r;
  return true;
}
bool smt_uf_read_term(smt_uf_session* s, smt_reader* r, size_t* root) {
  if (!cursor_ok(s, r)) return false;
  smt_span span;
  if (!smt_next_term(r, &span)) return fail(&s->state, r->pos, r->error);
  return term(&s->state, span, root);
}
bool smt_uf_define(smt_uf_session* s, smt_reader* r) {
  if (!cursor_ok(s, r)) return false;
  builder* b = &s->state;
  smt_command cmd = smt_next_command(r);
  if (cmd.kind != SMT_CMD_DEFINE_FUN && cmd.kind != SMT_CMD_DEFINE_CONST)
    return fail(b, cmd.source.offset, r->error ? r->error : "expected typed definition");
  smt_next(&b->input);
  smt_next(&b->input);
  return declare(b, cmd);
}
bool smt_uf_push(smt_uf_session* s) {
  builder* b = &s->state;
  if (b->diag.message) return false;
  PUSH(b->scopes, b->published.n);
  return true;
}
bool smt_uf_pop(smt_uf_session* s) {
  builder* b = &s->state;
  if (b->diag.message) return false;
  if (!b->scopes.n) return fail(b, b->input.pos, "scope underflow");
  size_t mark = b->scopes.data[--b->scopes.n];
  while (b->published.n > mark) b->names.data[b->published.data[--b->published.n]].function = NONE;
  return true;
}
bool smt_uf_rebuild(smt_uf_session* s, size_t original, const size_t* args, size_t arity,
                    size_t* root) {
  builder* b = &s->state;
  if (b->diag.message) return false;
  if (original >= b->p->nodes.n) return fail(b, b->input.pos, "unknown head");
  smt_node n = b->p->nodes.data[original];
  if (n.op > SMT_ITE || n.arity != arity || (arity && !args))
    return fail(b, b->input.pos, "expected matching expanded application");
  for (size_t i = 0; i < arity; ++i)
    if (args[i] >= b->p->nodes.n ||
        b->p->nodes.data[args[i]].sort != b->p->nodes.data[n.children[i]].sort)
      return fail(b, b->input.pos, "incompatible replacement");
  n.children = args;
  return intern_node(b, n, b->input.pos, root);
}

bool smt_uf_core(smt_uf_session* s, smt_operator op, const size_t* args, size_t arity,
                 size_t* root) {
  builder* b = &s->state;
  if (b->diag.message) return false;
  if (op < SMT_TRUE || op > SMT_ITE || (arity && !args))
    return fail(b, b->input.pos, "expected Core operator");
  for (size_t i = 0; i < arity; ++i)
    if (args[i] >= b->p->nodes.n) return fail(b, b->input.pos, "unknown child");
  return intern_node(b, (smt_node){op, NONE, 0, arity, args}, b->input.pos, root);
}

typedef struct {
  size_t first, n;
  const size_t* args;
} actuals;

// Copy the descriptor before visiting a child. Each intern can grow the
// node vector, while separately allocated child arrays remain stable.
static bool instantiate(builder* b, size_t id, actuals env, size_t depth, size_t* left,
                        size_t* root) {
  if (depth > 1024 || !*left) return fail(b, b->input.pos, "template expansion limit");
  --*left;
  smt_node node = b->p->nodes.data[id];
  if (node.op == SMT_PARAMETER) {
    if (id < env.first || id - env.first >= env.n) return fail(b, b->input.pos, "open parameter");
    *root = env.args[id - env.first];
    return true;
  }
  if (node.arity > *left) return fail(b, b->input.pos, "oversized application");
  if (!node.arity && node.op != SMT_CALL) {
    *root = id;
    return true;
  }
  size_t* args = copy_ids(node.children, node.arity);
  if (node.arity && !args) return fail(b, b->input.pos, "out of memory");
  bool changed = false;
  for (size_t i = 0; i < node.arity; ++i) {
    if (!instantiate(b, node.children[i], env, depth + 1, left, &args[i])) {
      free(args);
      return false;
    }
    changed |= args[i] != node.children[i];
  }
  bool ok = true;
  if (node.op == SMT_CALL) {
    smt_signature f = b->p->functions.data[node.function];
    ok = instantiate(b, f.body, (actuals){f.first_parameter, node.arity, args}, depth + 1, left,
                     root);
  } else if (changed) {
    node.children = args;
    ok = intern_node(b, node, b->input.pos, root);
  } else
    *root = id;
  free(args);
  return ok;
}

bool smt_uf_expand(smt_uf_session* s, size_t id, size_t* root) {
  builder* b = &s->state;
  if (b->diag.message) return false;
  if (id >= b->p->nodes.n) return fail(b, b->input.pos, "unknown term");
  if (!b->has_templates) {
    *root = id;
    return true;
  }
  size_t left = 1000000;
  return instantiate(b, id, (actuals){0}, 1, &left, root);
}
