#include <assert.h>
#include <stdio.h>
#include <string.h>

#include "typed.h"

static const char source[] =
    "(set-logic QF_UF)(declare-sort U 0)(declare-const x U)(declare-fun f (U) U)(define-fun g ((z "
    "U)) U (f z))(assert (= (g x) (f x)))(check-sat)";
static smt_uf_session* start(const char* proof, smt_reader* r) {
  *r = smt_read_alethe(proof, strlen(proof));
  smt_uf_session* s = smt_uf_open(source, strlen(source), proof, strlen(proof), NULL);
  assert(s && smt_has_complete_query(smt_uf_graph(s)));
  return s;
}
static size_t read_arg(smt_uf_session* s, smt_reader* r) {
  size_t a, b;
  assert(smt_uf_read_term(s, r, &a) && smt_uf_expand(s, a, &b));
  return b;
}
static void scoped(void) {
  const char* proof =
      "(define-fun @u () U (g x))(assume a (= @u (let ((x (f x))) x)))(define-const @u Bool "
      "true)(assume b @u)(assume c @u)";
  smt_reader r;
  smt_uf_session* s = start(proof, &r);
  assert(smt_uf_push(s) && smt_uf_define(s, &r));
  assert(smt_proof_head(&r) == SMT_PROOF_ASSUME && smt_next(&r).kind == SMT_WORD);
  size_t root = read_arg(s, &r), expected;
  assert(smt_uf_expand(s, smt_get_assertion(smt_uf_graph(s), 0)->root, &expected) &&
         root == expected);
  assert(smt_next(&r).kind == SMT_END_COMMAND);
  assert(smt_uf_pop(s) && smt_uf_push(s) && smt_uf_define(s, &r));
  assert(smt_proof_head(&r) == SMT_PROOF_ASSUME && smt_next(&r).kind == SMT_WORD);
  assert(smt_get_node(smt_uf_graph(s), read_arg(s, &r))->op == SMT_TRUE);
  assert(smt_next(&r).kind == SMT_END_COMMAND && smt_uf_pop(s));
  assert(smt_proof_head(&r) == SMT_PROOF_ASSUME && smt_next(&r).kind == SMT_WORD);
  assert(!smt_uf_read_term(s, &r, &root) && smt_uf_error(s).message);
  smt_uf_close(s);
}
int main(void) {
  scoped();
  smt_reader cursor;
  smt_uf_session* session = start("", &cursor);
  const smt_problem* g = smt_uf_graph(session);
  size_t root = smt_get_assertion(g, 0)->root;
  size_t f = smt_get_node(g, root)->children[1], x = f;
  for (size_t i = 0; i < 4096; ++i) {
    size_t old = x;
    assert(smt_uf_rebuild(session, f, &old, 1, &x));
    assert(smt_get_node(g, x)->children[0] == old);
  }
  assert(!smt_uf_rebuild(session, f, &root, 1, &x));
  smt_uf_close(session);
  const char* bad[] = {"(assume a (f true))",
                       "(assume a (= x false))",
                       "(assume a (let ((y x)(z y)) z))",
                       "(assume a (let () x))",
                       "(assume a (! true :named n))",
                       "(assume a (not))",
                       "(assume a (f x",
                       "(assume a (f x x))"};
  for (size_t i = 0; i < sizeof(bad) / sizeof(*bad); ++i) {
    smt_reader r;
    smt_uf_session* s = start(bad[i], &r);
    size_t id;
    assert(smt_proof_head(&r) == SMT_PROOF_ASSUME);
    smt_next(&r);
    assert(!smt_uf_read_term(s, &r, &id) && smt_uf_error(s).message);
    smt_uf_close(s);
  }
  smt_reader r;
  const char* script = "(step t (cl) :rule a :args (1/3))";
  r = smt_read_alethe(script, strlen(script));
  assert(smt_proof_head(&r) == SMT_PROOF_STEP);
  size_t rationals = 0;
  while (r.depth) {
    smt_event e = smt_next(&r);
    assert(e.kind != SMT_ERROR);
    if (e.kind == SMT_RATIONAL) ++rationals;
  }
  assert(rationals == 1 && smt_proof_head(&r) == SMT_PROOF_END);
  r = smt_read(script, strlen(script));
  while (r.depth || !r.pos) {
    if (smt_next(&r).kind == SMT_ERROR) break;
  }
  assert(r.error);
  for (size_t i = 0; i < 1000; ++i) {
    char buf[256];
    snprintf(buf, sizeof(buf),
             "(define-fun d%zu ((v U)) U (g v))(step t (cl (= (d%zu x) (f x)) (= x x)))", i, i);
    smt_uf_session* s = start(buf, &r);
    assert(smt_uf_define(s, &r) && smt_proof_head(&r) == SMT_PROOF_STEP);
    assert(smt_next(&r).kind == SMT_WORD && smt_next(&r).kind == SMT_OPEN &&
           smt_next(&r).kind == SMT_WORD);
    size_t first = read_arg(s, &r);
    size_t second = read_arg(s, &r);
    assert(first != second);
    const smt_node* eq = smt_get_node(smt_uf_graph(s), first);
    assert(eq->op == SMT_EQ && eq->children[0] == eq->children[1]);
    assert(smt_next(&r).kind == SMT_CLOSE && smt_next(&r).kind == SMT_END_COMMAND);
    smt_uf_close(s);
  }
  puts("session tests passed");
}
