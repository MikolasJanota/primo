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
    if (n->op == SMT_USER) {
      const smt_signature* f = smt_get_signature(p, n->function);
      assert(f && f->result == n->sort && f->arity == n->arity);
      for (size_t j = 0; j < n->arity; ++j)
        assert(smt_get_node(p, n->children[j])->sort == f->domain[j]);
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
  reject("(assert (! true :named t))", "annotations");
  reject("(check-sat)(assert true)", "nonincremental");
  reject("(exit)(exit)", "after exit");
  reject("(set-logic QF_LRA)", "QF_UF");
  reject("(push 1)", "unsupported");
  reject("(define-fun f () Bool true)", "unsupported");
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

int main(int argc, char** argv) {
  if (argc == 1) {
    scope();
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
    printf("%zu %zu %zu\n", smt_assertion_count(p), smt_node_count(p), distinct);
    smt_problem_free(p);
    free(input);
  }
}
