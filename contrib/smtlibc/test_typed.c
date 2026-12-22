#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "typed.h"

static smt_problem* parse(const char* data, size_t size) {
  smt_diagnostic d;
  smt_problem* p = smt_parse_uf(data, size, &d);
  if (!p) {
    fprintf(stderr, "at byte %zu: %s\n", d.offset, d.message);
    exit(1);
  }
  assert(!d.message);
  for (size_t i = 0; i < smt_node_count(p); ++i) {
    const smt_node* n = smt_get_node(p, i);
    assert(n->sort < smt_sort_count(p));
    for (size_t j = 0; j < n->arity; ++j) assert(n->children[j] < i);
    if (n->op == SMT_USER || n->op == SMT_CALL) {
      const smt_signature* f = smt_get_signature(p, n->function);
      assert(f && f->result == n->sort && f->arity == n->arity);
      if (n->op == SMT_CALL)
        assert(f->kind != SMT_DECLARATION && f->body < i);
      else
        assert(f->kind == SMT_DECLARATION);
      for (size_t j = 0; j < n->arity; ++j)
        assert(smt_get_node(p, n->children[j])->sort == f->domain[j]);
    }
  }
  for (size_t i = 0; i < smt_signature_count(p); ++i) {
    const smt_signature* f = smt_get_signature(p, i);
    if (f->kind == SMT_DECLARATION) continue;
    assert(smt_get_node(p, f->body)->sort == f->result);
    for (size_t j = 0; j < f->arity; ++j) {
      const smt_node* param = smt_get_node(p, f->first_parameter + j);
      assert(param->op == SMT_PARAMETER && param->sort == f->domain[j]);
    }
  }
  for (size_t i = 0; i < smt_assertion_count(p); ++i)
    assert(!smt_get_node(p, smt_get_assertion(p, i)->root)->sort);
  return p;
}

static void reject(const char* text, const char* message) {
  smt_diagnostic d;
  assert(!smt_parse_uf(text, strlen(text), &d));
  assert(d.offset <= strlen(text) && d.message && strstr(d.message, message));
}

static void scope(void) {
  const char* script =
      "(set-logic QF_UF)(declare-sort U 0)(declare-const |U| U)"
      "(declare-const x U)(declare-fun f (Bool U) U)"
      "(assert (let ((x true) (y x)) (= (f x y) (f true |y|))))"
      "(assert (= (f true x) (f true x)))"
      "(assert (distinct (let ((x U)) (let ((x x)) x)) x U))"
      "(assert (ite (xor true false) (=> true true false) (or false true)))"
      "(check-sat)(exit)";
  smt_problem* p = parse(script, strlen(script));
  assert(smt_has_complete_query(p));
  assert(smt_sort_count(p) == 2 && smt_signature_count(p) == 3);
  assert(smt_sort_name(p, 1)->offset == (size_t)(strstr(script, "U 0") - script));
  assert(smt_get_signature(p, 0)->name.offset == (size_t)(strstr(script, "|U|") - script) + 1);
  assert(!smt_sort_name(p, 0) && !smt_sort_name(p, 2) && !smt_get_signature(p, 3));
  assert(!smt_get_node(p, smt_node_count(p)) && !smt_get_assertion(p, 4));
  const smt_assertion* first = smt_get_assertion(p, 0);
  assert(first->root == smt_get_assertion(p, 1)->root);
  assert(!memcmp(script + first->source.offset, "(let ", 5));
  const smt_node* eq = smt_get_node(p, first->root);
  assert(eq->op == SMT_EQ && eq->children[0] == eq->children[1]);
  const smt_node* distinct = smt_get_node(p, smt_get_assertion(p, 2)->root);
  assert(distinct->op == SMT_DISTINCT && distinct->arity == 3);
  assert(distinct->children[0] == distinct->children[2]);
  assert(distinct->children[0] != distinct->children[1]);
  smt_problem_free(p);
}

static void query_status(void) {
  const char* fragments[] = {"", "(check-sat)", "(set-logic QF_UF)(assert true)",
                             "(set-info :source \"(set-logic QF_UF)\")(check-sat)",
                             "(set-logic QF_UF); (check-sat)\n(exit)"};
  for (size_t i = 0; i < sizeof(fragments) / sizeof(*fragments); ++i) {
    smt_problem* p = parse(fragments[i], strlen(fragments[i]));
    assert(!smt_has_complete_query(p));
    smt_problem_free(p);
  }
}

#ifdef SMTLIBC_TEST_PROBES
static void sequential_ids(void) {
  const size_t count = 8192, capacity = count * 96;
  char* text = malloc(capacity);
  assert(text);
  size_t size = 0;
  for (size_t i = 0; i < count; ++i) {
    int n = snprintf(text + size, capacity - size,
                     "(declare-const p%zu Bool)(assert (not p%zu))(assert (not p%zu))", i, i, i);
    assert(n > 0 && (size_t)n < capacity - size);
    size += (size_t)n;
  }
  smt_problem* p = parse(text, size);
  assert(smt_node_count(p) == 2 * count);
  for (size_t i = 0; i < count; ++i)
    assert(smt_get_assertion(p, 2 * i)->root == smt_get_assertion(p, 2 * i + 1)->root);
  fprintf(stderr, "%zu occupied slots for %zu term lookups\n", smt_term_probes(p), 4 * count);
  assert(smt_term_probes(p) < 8 * 4 * count);
  smt_problem_free(p);
  free(text);
}
#endif

static void errors(void) {
  reject(
      "(declare-sort U 0)(declare-const x U)(declare-fun f (Bool U) U)"
      "(assert (let ((x true) (y x)) (= (f x y) (f true |x|))))",
      "argument sort");
  reject("(assert (let ((x true)(y x)) y))", "undeclared");
  reject("(assert (let ((x true)(|x| false)) x))", "duplicate");
  reject("(assert (let ((|true| false)) true))", "Core");
  reject("(assert (let ((x true)) x))(assert x)", "undeclared");
  reject("(declare-fun f (Bool) Bool)(assert (let ((f false)) (f true)))", "bound");
  reject("(declare-sort U 0)(declare-const a U)(assert a)", "Boolean");
  reject("(declare-sort U 0)(declare-const a U)(assert (ite true a false))", "ite");
  reject("(declare-sort U 0)(declare-const a U)(assert (and true a))", "Boolean");
  reject("(declare-const a U)", "undeclared sort");
  reject("(declare-sort U 0)(declare-sort |U| 0)", "duplicate sort");
  reject("(declare-const a Bool)(declare-fun |a| () Bool)", "duplicate function");
  reject("(declare-fun f (Bool) Bool)(assert f)", "arity");
  reject("(assert (= true))", "two");
  reject("(assert (not true false))", "arity");
  reject("(assert (let ((x missing)) true))", "undeclared");
  reject("(assert true)(assert)", "missing");
  reject("(check-sat)(assert true)", "nonincremental");
  reject("(exit)(exit)", "after exit");
  reject("(set-logic QF_LRA)", "QF_UF");
  reject("(push 1)", "unsupported");
  smt_problem_free(NULL);
}

// Each new RHS uses the preceding value twice. Expanding the term as a tree
// would require 2^depth leaves. The graph has one new node per scope.
static void deep(void) {
  const size_t depth = 100000;
  const char* first = "(assert (let ((x true)) ";
  const char* next = "(let ((x (and x x))) ";
  size_t size = strlen(first) + depth * strlen(next) + depth + 3;
  char* input = malloc(size);
  assert(input);
  size_t n = 0;
  for (size_t i = 0; i <= depth; ++i) {
    const char* s = i ? next : first;
    while (*s) input[n++] = *s++;
  }
  input[n++] = 'x';
  while (n < size) input[n++] = ')';
  smt_problem* p = parse(input, n);
  assert(smt_node_count(p) == depth + 1);
  assert(smt_get_assertion(p, 0)->root == depth);
  for (size_t i = 1; i <= depth; ++i) {
    const smt_node* node = smt_get_node(p, i);
    assert(node->op == SMT_AND && node->children[0] == i - 1 && node->children[1] == i - 1);
  }
  smt_problem_free(p);
  free(input);
}

#define PRELUDE                                                               \
  "(set-logic QF_UF)(declare-sort U 0)(declare-const a U)(declare-const b U)" \
  "(declare-fun f (Bool U) U)(declare-fun p (U) Bool)"

static void generate(void) {
  uint32_t seed = 20261222;
  puts(PRELUDE);
  for (int i = 0; i < 1000; ++i) {
    seed = 1664525u * seed + 1013904223u;
    char input[4096];
    const char* start = (seed & 1) ? "a" : "b";
    int n = snprintf(input, sizeof(input), PRELUDE "(assert (let ((x %s)) ", start);
    assert(n > 0);
    unsigned depth = 1 + (seed >> 8) % 48;
    for (unsigned j = 0; j < depth; ++j) {
      int len = snprintf(input + n, sizeof(input) - (size_t)n, "(let ((x (f (p x) x))(y%d x)) ", i);
      assert(len > 0 && (size_t)len < sizeof(input) - (size_t)n);
      n += len;
    }
    int len = snprintf(input + n, sizeof(input) - (size_t)n, "(= x (f (p y%d) y%d))", i, i);
    assert(len > 0 && (size_t)len + depth + 3 < sizeof(input) - (size_t)n);
    n += len;
    for (unsigned j = 0; j < depth + 2; ++j) input[n++] = ')';
    input[n] = 0;
    smt_problem* p = parse(input, (size_t)n);
    const smt_node* eq = smt_get_node(p, smt_get_assertion(p, 0)->root);
    assert(eq->op == SMT_EQ && eq->children[0] == eq->children[1]);
    smt_problem_free(p);
    puts(input + strlen(PRELUDE));
    char* wrong = strstr(input, "(p x)");
    assert(wrong);
    wrong[1] = 'f';
    reject(input, "arity");
  }
  puts("(check-sat)");
}

static void definitions(void) {
  const char* script =
      "(declare-sort U 0)(declare-const x U)"
      "(define-fun pick ((x Bool) (y U)) U (let ((x (ite x y y))) x))"
      "(define-fun other ((x Bool)) Bool x)"
      "(define-const c U (pick true x))"
      "(assert (= (! c :meta (:named ignored) :named |foo|) foo))"
      "(assert (! (! (other true) :flag) :named second))";
  smt_problem* p = parse(script, strlen(script));
  assert(smt_signature_count(p) == 6 && smt_annotation_count(p) == 3);
  const smt_signature* pick = smt_get_signature(p, 1);
  const smt_signature* other = smt_get_signature(p, 2);
  assert(pick->kind == SMT_DEFINITION && pick->arity == 2);
  assert(other->first_parameter != pick->first_parameter && other->body == other->first_parameter);
  const smt_node* ite = smt_get_node(p, pick->body);
  assert(ite->op == SMT_ITE && ite->children[0] == pick->first_parameter);
  assert(ite->children[1] == pick->first_parameter + 1 && ite->children[2] == ite->children[1]);
  const smt_node* call = smt_get_node(p, smt_get_signature(p, 3)->body);
  assert(call->op == SMT_CALL && call->function == 1 && call->arity == 2);
  const smt_annotation* tag = smt_get_annotation(p, 0);
  const smt_node* eq = smt_get_node(p, smt_get_assertion(p, 0)->root);
  assert(tag->label == 4 && tag->term == eq->children[0]);
  assert(smt_get_signature(p, 4)->kind == SMT_LABEL && smt_get_signature(p, 4)->body == tag->term);
  assert(smt_get_node(p, eq->children[1])->function == 4);
  assert(smt_get_annotation(p, 1)->label == SIZE_MAX && smt_get_annotation(p, 2)->label == 5);
  assert(smt_get_annotation(p, 1)->term == smt_get_annotation(p, 2)->term);
  assert(!smt_get_annotation(p, 3));
  smt_problem_free(p);
  const char* closed =
      "(define-fun h ((x Bool)) Bool (and x (! (let ((x true)) x) :named a)))"
      "(assert (h a))";
  p = parse(closed, strlen(closed));
  assert(smt_get_signature(p, 0)->kind == SMT_LABEL && smt_get_signature(p, 1)->arity == 1);
  smt_problem_free(p);
  reject("(define-fun f ((x Bool)) Bool (f x))", "undeclared");
  reject("(define-fun f ((x Bool)(|x| Bool)) Bool x)", "duplicate parameter");
  reject("(define-fun f ((x Bool)) Bool x)(assert x)", "undeclared");
  reject("(declare-sort U 0)(define-const f U true)", "result sort");
  reject("(define-fun f ((x Bool)) Bool (! x :named bad))", "closed");
  reject("(assert (let ((x false)) (! (! x :meta) :named bad)))", "closed");
  reject("(assert (! (and x (! true :named x)) :named y))", "undeclared");
  reject("(assert (! true :named t))(assert (! false :named |t|))", "duplicate");
  reject("(define-fun f () Bool (! true :named f))", "duplicate");
  reject("(assert (! true :named))", "simple name");
  reject("(assert (! true :named a :named b))", "multiple");
  reject("(assert (! true :pattern (x)))", "pattern");
  reject("(assert (! missing :meta))", "undeclared");
}

// The call graph doubles the number of uses at each step. Keep templates
// separate even if expansion would produce a shared constant term.
static void chain(void) {
  char data[65536];
  size_t used = 0;
  for (int i = 0; i < 512; ++i) {
    int n = snprintf(data + used, sizeof(data) - used, "(define-fun d%d ((x Bool)) Bool ", i);
    assert(n > 0 && (size_t)n < sizeof(data) - used);
    used += (size_t)n;
    n = snprintf(data + used, sizeof(data) - used, i ? "(and (d%d x) (d%d x)))" : "x)", i - 1,
                 i - 1);
    assert(n > 0 && (size_t)n < sizeof(data) - used);
    used += (size_t)n;
  }
  smt_problem* p = parse(data, used);
  assert(smt_signature_count(p) == 512 && smt_node_count(p) == 1 + 511 * 3);
  smt_problem_free(p);
}

static void generate_definitions(void) {
  puts(PRELUDE);
  uint32_t seed = 20261223;
  for (int i = 0; i < 1000; ++i) {
    seed = seed * 1664525u + 1013904223u;
    char input[512];
    int n = snprintf(input, sizeof(input),
                     PRELUDE
                     "(define-fun h%d ((x U) (q Bool)) U (let ((v (f q x))) (ite q v %s)))"
                     "(assert (! (= (h%d a %s) (h%d a %s)) :named tag%d))",
                     i, seed & 1 ? "a" : "b", i, seed & 2 ? "true" : "false", i,
                     seed & 2 ? "true" : "false", i);
    assert(n > 0 && (size_t)n < sizeof(input));
    smt_problem* p = parse(input, (size_t)n);
    const smt_node* eq = smt_get_node(p, smt_get_assertion(p, 0)->root);
    assert(eq->children[0] == eq->children[1] && smt_annotation_count(p) == 1);
    assert(smt_get_signature(p, smt_get_annotation(p, 0)->label)->body ==
           smt_get_assertion(p, 0)->root);
    smt_problem_free(p);
    puts(input + strlen(PRELUDE));
    char* wrong = strstr(input, "(f q x)");
    assert(wrong);
    wrong[3] = 'x';
    reject(input, "argument sort");
  }
  puts("(check-sat)");
}

int main(int argc, char** argv) {
  if (argc == 2 && !strcmp(argv[1], "--definitions")) {
    definitions();
    chain();
    generate_definitions();
    return 0;
  }
  if (argc == 1) {
    scope();
    query_status();
#ifdef SMTLIBC_TEST_PROBES
    sequential_ids();
#endif
    errors();
    deep();
    generate();
    return 0;
  }
  for (int i = 1; i < argc; ++i) {
    FILE* f = fopen(argv[i], "rb");
    if (!f) return 2;
    if (fseek(f, 0, SEEK_END)) {
      fclose(f);
      return 2;
    }
    long n = ftell(f);
    if (n < 0 || (uintmax_t)n >= SIZE_MAX || fseek(f, 0, SEEK_SET)) {
      fclose(f);
      return 2;
    }
    char* input = malloc((size_t)n + 1);
    if (!input || fread(input, 1, (size_t)n, f) != (size_t)n) {
      free(input);
      fclose(f);
      return 2;
    }
    fclose(f);
    smt_problem* p = parse(input, (size_t)n);
    size_t distinct = 0;
    for (size_t j = 0; j < smt_node_count(p); ++j)
      if (smt_get_node(p, j)->op == SMT_DISTINCT) ++distinct;
    size_t defs = 0;
    for (size_t j = 0; j < smt_signature_count(p); ++j)
      if (smt_get_signature(p, j)->kind == SMT_DEFINITION) ++defs;
    printf("%zu %zu %zu %zu %zu\n", smt_assertion_count(p), smt_node_count(p), distinct, defs,
           smt_annotation_count(p));
    smt_problem_free(p);
    free(input);
  }
}
