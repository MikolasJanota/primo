#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "smtlib.h"

static void expect(smt_reader* r, smt_kind kind, size_t offset, size_t length) {
  smt_event e = smt_next(r);
  assert(e.kind == kind && e.offset == offset && e.length == length);
}

static void reject(const char* data, size_t size, size_t offset) {
  smt_reader r = smt_read(data, size);
  for (;;) {
    smt_event e = smt_next(&r);
    assert(e.kind != SMT_EOF);
    if (e.kind == SMT_ERROR) {
      assert(e.offset == offset && r.error);
      expect(&r, SMT_ERROR, offset, 0);
      return;
    }
  }
}

#define BAD(s, n) reject(s, sizeof(s) - 1, n)

static void errors(void) {
  BAD("()", 1);
  BAD("((p))", 1);
  BAD("p", 0);
  BAD("(p", 2);
  BAD("(p))", 3);
  BAD("(p :)", 4);
  BAD("(p 01)", 4);
  BAD("(p 2.)", 5);
  BAD("(p #x)", 5);
  BAD("(p #b02)", 6);
  BAD("(p |x\\|)", 5);
  BAD("(p \"x)", 6);
  BAD("(p |x)", 6);
  BAD("(p \0)", 3);
  BAD("(p a\0)", 4);
  BAD("(p |\x7f|)", 4);
  BAD("(p λ)", 3);
  BAD("(p |\xc0\x80|)", 4);
  BAD("(p |\xed\xa0\x80|)", 4);
  BAD("(p \"\xf4\x90\x80\x80\")", 4);
  BAD(";\xf0\x90", 1);
  BAD(";\xe0\x80\x80", 1);
  BAD(";\xc2 ", 1);
}

static void boundaries(void) {
  const char data[] = "(p)(q)bad";
  smt_reader r = smt_read(data, sizeof(data) - 1);
  for (size_t i = 0; i < 6; i += 3) {
    expect(&r, SMT_OPEN, i, 1);
    expect(&r, SMT_HEAD, i + 1, 1);
    expect(&r, SMT_END_COMMAND, i + 2, 1);
  }
  expect(&r, SMT_ERROR, 6, 0);
  enum { depth = 100000 };
  static char deep[2 * depth + 3];
  memcpy(deep, "(p", 2);
  memset(deep + 2, '(', depth);
  memset(deep + 2 + depth, ')', depth + 1);
  r = smt_read(deep, sizeof(deep));
  expect(&r, SMT_OPEN, 0, 1);
  expect(&r, SMT_HEAD, 1, 1);
  for (size_t i = 0; i < depth; ++i) expect(&r, SMT_OPEN, i + 2, 1);
  for (size_t i = 0; i < depth; ++i) expect(&r, SMT_CLOSE, i + depth + 2, 1);
  expect(&r, SMT_END_COMMAND, sizeof(deep) - 1, 1);
  expect(&r, SMT_EOF, sizeof(deep), 0);
}

typedef struct {
  smt_kind kind;
  const char* text;
} token;
static uint32_t seed = 20261221;
static uint32_t choose(uint32_t n) {
  seed = seed * 1664525u + 1013904223u;
  return (seed >> 8) % n;
}

// Build the expected spans directly from tokens, without rescanning the bytes.
static void generate(void) {
  const char* gaps[] = {" ", "\n", "\t", "; λ()\r", " ; comment\n "};
  const token values[] = {{SMT_STRING, "\"a;\"\"(λ)\""},
                          {SMT_QUOTED, "|let|"},
                          {SMT_QUOTED, "|😀;()|"},
                          {SMT_WORD, "let"},
                          {SMT_KEYWORD, ":named"},
                          {SMT_NUMERAL, "0"},
                          {SMT_DECIMAL, "19.001"},
                          {SMT_HEX, "#xF0"},
                          {SMT_BINARY, "#b010"},
                          {SMT_WORD, "distinct"},
                          {SMT_QUOTED, "||"}};
  for (int trial = 0; trial < 1000; ++trial) {
    token tokens[] = {{SMT_OPEN, "("},
                      {SMT_HEAD, "set-info"},
                      {SMT_KEYWORD, ":source"},
                      {SMT_OPEN, "("},
                      {0, NULL},
                      {0, NULL},
                      {SMT_CLOSE, ")"},
                      {SMT_END_COMMAND, ")"}};
    tokens[4] = values[choose(sizeof(values) / sizeof(*values))];
    tokens[5] = values[choose(sizeof(values) / sizeof(*values))];
    char buf[512];
    size_t size = 0;
    enum { count = sizeof(tokens) / sizeof(*tokens) };
    smt_event events[count];
    for (size_t i = 0; i < count; ++i) {
      const char* gap = gaps[choose(sizeof(gaps) / sizeof(*gaps))];
      size_t spaces = strlen(gap), length = strlen(tokens[i].text);
      assert(size + spaces + length <= sizeof(buf));
      memcpy(buf + size, gap, spaces);
      size += spaces;
      events[i] = (smt_event){tokens[i].kind, size, length};
      memcpy(buf + size, tokens[i].text, length);
      size += length;
    }
    smt_reader r = smt_read(buf, size);
    for (size_t i = 0; i < count; ++i)
      expect(&r, events[i].kind, events[i].offset, events[i].length);
    expect(&r, SMT_EOF, size, 0);
    expect(&r, SMT_EOF, size, 0);
    reject(buf, size - 1, size - 1);
  }
}

int main(void) {
  errors();
  boundaries();
  generate();
  puts("unit tests and 1000 generated event traces with 1000 truncated controls passed");
}
