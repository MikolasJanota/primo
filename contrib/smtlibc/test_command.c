#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "smtlib.h"

static void span(const char* input, smt_span actual, const char* expected) {
  assert(actual.length == strlen(expected));
  assert(actual.offset + actual.length <= strlen(input));
  assert(!memcmp(input + actual.offset, expected, actual.length));
}

static void commands_test(void) {
  const char* script =
      "; prelude\n(define-fun f ((x U)) Bool (distinct x y))(check-sat)(assert true)";
  smt_reader r = smt_read(script, strlen(script));
  smt_command c = smt_next_command(&r);
  assert(c.kind == SMT_CMD_DEFINE_FUN && c.count == 4);
  span(script, c.source, "(define-fun f ((x U)) Bool (distinct x y))");
  span(script, c.head, "define-fun");
  span(script, c.args[0], "f");
  span(script, c.args[1], "((x U))");
  span(script, c.args[2], "Bool");
  span(script, c.args[3], "(distinct x y)");
  assert(smt_next(&r).kind == SMT_OPEN);
  assert(smt_next(&r).kind == SMT_HEAD);
  assert(smt_next(&r).kind == SMT_END_COMMAND);
  assert(smt_next_command(&r).kind == SMT_CMD_ASSERT);
  assert(smt_next_command(&r).kind == SMT_CMD_EOF);
  assert(smt_next_command(&r).kind == SMT_CMD_EOF);
  r = smt_read(script, strlen(script));
  assert(smt_next(&r).kind == SMT_OPEN);
  assert(smt_next_command(&r).kind == SMT_CMD_ERROR);

  const char* syntax =
      "(set-logic QF_UF)(set-info :source (a () (b)))"
      "(set-option :produce-proofs true)(declare-sort U 0)"
      "(define-sort F (A) (Array A (Array A A)))"
      "(declare-const |let| U)(declare-fun f (U Bool) U)"
      "(define-const c U |let|)(define-fun g () U c)"
      "(assert (! (let ((x c) (y |let|)) (= x y)) :named h :flag :other (a (b))))"
      "(check-sat)(check-sat-assuming ((not b) a))"
      "(push 1)(pop 0)(reset)(reset-assertions)"
      "(get-assertions)(get-assignment)(get-info :name)(get-model)(get-option :verbosity)"
      "(get-proof)(get-unsat-assumptions)(get-unsat-core)(get-value (x (f x b)))"
      "(echo \"a\"\"b\")(exit)";
  r = smt_read(syntax, strlen(syntax));
  for (int kind = SMT_CMD_SET_LOGIC; kind <= SMT_CMD_EXIT; ++kind)
    assert(smt_next_command(&r).kind == (smt_command_kind)kind);
  assert(smt_next_command(&r).kind == SMT_CMD_EOF);
}

static void keywords(void) {
  const char* words[] = {"BINARY",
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
  for (size_t i = 0; i < sizeof(words) / sizeof(*words); ++i) {
    char text[256];
    int n = snprintf(text, sizeof(text),
                     "(declare-const |%s| Bool)(declare-const %sX Bool)(declare-const %s Bool)",
                     words[i], words[i], words[i]);
    assert(n > 0 && (size_t)n < sizeof(text));
    smt_reader r = smt_read(text, (size_t)n);
    assert(smt_next_command(&r).kind == SMT_CMD_DECLARE_CONST);
    assert(smt_next_command(&r).kind == SMT_CMD_DECLARE_CONST);
    assert(smt_next_command(&r).kind == SMT_CMD_ERROR);
  }
}

static void errors(void) {
  const char* bad[] = {"(x)",
                       "(assert)",
                       "(assert t u)",
                       "(assert ())",
                       "(assert (p))",
                       "(assert (let () x))",
                       "(assert (let ((x)) x))",
                       "(assert (let ((x t u)) x))",
                       "(assert (let ((x t)) x y))",
                       "(assert (! true))",
                       "(assert (! true :a t b))",
                       "(assert (forall ((x U)) x))",
                       "(assert (_ bv0 1))",
                       "(assert (as x U))",
                       "(define-fun f ((x U V)) U x)",
                       "(define-fun f () U x y)",
                       "(declare-fun f U U)",
                       "(declare-const assert U)",
                       "(declare-const x (U))",
                       "(declare-sort U -1)",
                       "(check-sat t)",
                       "(push 1.0)",
                       "(set-logic :key)",
                       "(set-info k 1)",
                       "(set-option :k :v)",
                       "(get-value ())",
                       "(echo |x|)",
                       "(assert true",
                       "(assert #b2)"};
  for (size_t i = 0; i < sizeof(bad) / sizeof(*bad); ++i) {
    smt_reader r = smt_read(bad[i], strlen(bad[i]));
    smt_command c = smt_next_command(&r);
    assert(c.kind == SMT_CMD_ERROR && r.error && !c.count);
    assert(smt_next_command(&r).source.offset == c.source.offset);
    assert(smt_next(&r).kind == SMT_ERROR);
  }
  const char* trailing = "(exit)(assert)";
  smt_reader r = smt_read(trailing, strlen(trailing));
  assert(smt_next_command(&r).kind == SMT_CMD_EXIT);
  smt_command c = smt_next_command(&r);
  assert(c.kind == SMT_CMD_ERROR && c.source.offset == 13);
}

static void deep(void) {
  enum { depth = 100000 };
  static char buf[9 + 6 * depth + 4];
  size_t n = 0;
  const char* prefix = "(assert ";
  while (*prefix) buf[n++] = *prefix++;
  for (int i = 0; i < depth; ++i) {
    const char* op = "(not ";
    while (*op) buf[n++] = *op++;
  }
  buf[n++] = 'p';
  for (int i = 0; i <= depth; ++i) buf[n++] = ')';
  smt_reader r = smt_read(buf, n);
  assert(smt_next_command(&r).kind == SMT_CMD_ASSERT);
  r = smt_read(buf, n - 1);
  assert(smt_next_command(&r).kind == SMT_CMD_ERROR);
}

static void generate(void) {
  uint32_t seed = 20261222;
  puts(
      "(set-logic QF_UF)\n(declare-sort U 0)\n(declare-const a U)\n(declare-const b "
      "U)\n(declare-fun f (U) U)");
  for (int i = 0; i < 1000; ++i) {
    seed = seed * 1664525u + 1013904223u;
    char term[512], cmd[600];
    unsigned depth = (seed >> 16) % 32;
    char arg[160];
    size_t n = 0;
    for (unsigned j = 0; j < depth; ++j) {
      arg[n++] = '(';
      arg[n++] = 'f';
      arg[n++] = ' ';
    }
    arg[n++] = (seed & 1) ? 'a' : 'b';
    for (unsigned j = 0; j < depth; ++j) arg[n++] = ')';
    arg[n] = 0;
    int len = snprintf(term, sizeof(term), "(let ((x%d %s) (y%d %s)) (%s x%d y%d))", i, arg, i,
                       seed & 2 ? "a" : "b", seed & 4 ? "distinct" : "=", i, i);
    assert(len > 0 && (size_t)len < sizeof(term));
    len = snprintf(cmd, sizeof(cmd), "(assert %s)", term);
    assert(len > 0 && (size_t)len < sizeof(cmd));
    smt_reader r = smt_read(cmd, (size_t)len);
    smt_command c = smt_next_command(&r);
    assert(c.kind == SMT_CMD_ASSERT && c.count == 1);
    span(cmd, c.args[0], term);
    puts(cmd);
    // Keep the parentheses balanced but add a second assertion argument.
    len = snprintf(cmd, sizeof(cmd), "(assert %s true)", term);
    assert(len > 0 && (size_t)len < sizeof(cmd));
    r = smt_read(cmd, (size_t)len);
    assert(smt_next_command(&r).kind == SMT_CMD_ERROR);
  }
  puts("(exit)");
}

int main(void) {
  commands_test();
  keywords();
  errors();
  deep();
  generate();
}
