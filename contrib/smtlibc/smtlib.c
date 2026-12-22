#include "smtlib.h"

#include <string.h>

// Lexical rules from SMT-LIB 2.7 section 3.1. See the frontend design note.
smt_reader smt_read(const char* data, size_t size) {
  return (smt_reader){.data = data, .size = size};
}

smt_reader smt_read_alethe(const char* data, size_t size) {
  smt_reader r = smt_read(data, size);
  r.proof_numbers = true;
  return r;
}

static unsigned char peek(const smt_reader* r) {
  return r->pos == r->size ? 0 : (unsigned char)r->data[r->pos];
}

static bool space(unsigned char c) { return c == ' ' || c == '\t' || c == '\r' || c == '\n'; }

static bool digit(unsigned char c) { return c >= '0' && c <= '9'; }

static bool initial(unsigned char c) {
  return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') ||
         (c && c < 128 && strchr("~!@$%^&*_-+=<>.?/", c));
}

// Consume one UTF-8 scalar. Special second-byte bounds exclude overlong
// encodings, surrogates and values above U+10FFFF (RFC 3629 section 4).
static bool scalar(smt_reader* r) {
  unsigned char c = peek(r);
  if (c < 128) {
    ++r->pos;
    return true;
  }
  if (c < 0xc2 || c > 0xf4) return false;
  size_t width = c < 0xe0 ? 2 : c < 0xf0 ? 3 : 4;
  if (r->size - r->pos < width) return false;
  for (size_t i = 1; i < width; ++i) {
    unsigned char b = (unsigned char)r->data[r->pos + i];
    if (b < 0x80 || b > 0xbf) return false;
    if (i == 1 && ((c == 0xe0 && b < 0xa0) || (c == 0xed && b >= 0xa0) || (c == 0xf0 && b < 0x90) ||
                   (c == 0xf4 && b >= 0x90)))
      return false;
  }
  r->pos += width;
  return true;
}

static smt_event fail(smt_reader* r, const char* message) {
  r->error = message;
  return (smt_event){SMT_ERROR, r->pos, 0};
}

static smt_event quoted(smt_reader* r, unsigned char delimiter) {
  size_t start = r->pos++;
  while (r->pos < r->size) {
    unsigned char c = peek(r);
    if (c == delimiter) {
      ++r->pos;
      if (c == '"' && peek(r) == '"') {
        ++r->pos;
        continue;
      }
      return (smt_event){c == '"' ? SMT_STRING : SMT_QUOTED, start, r->pos - start};
    }
    if ((c < 32 && !space(c)) || c == 127 || (delimiter == '|' && c == '\\'))
      return fail(r, "invalid character in quoted text");
    if (!scalar(r)) return fail(r, "invalid UTF-8");
  }
  return fail(r, delimiter == '"' ? "unterminated string" : "unterminated symbol");
}

static smt_event atom(smt_reader* r) {
  size_t start = r->pos;
  unsigned char c = peek(r);
  smt_kind kind;
  if (c == '"' || c == '|') return quoted(r, c);
  if (digit(c)) {
    kind = SMT_NUMERAL;
    ++r->pos;
    if (c == '0' && digit(peek(r))) return fail(r, "leading zero");
    while (digit(peek(r))) ++r->pos;
    if (r->proof_numbers && peek(r) == '/') {
      ++r->pos;
      if (!digit(peek(r))) return fail(r, "expected denominator digits");
      while (digit(peek(r))) ++r->pos;
      kind = SMT_RATIONAL;
    } else if (peek(r) == '.') {
      kind = SMT_DECIMAL;
      ++r->pos;
      if (!digit(peek(r))) return fail(r, "expected fractional digits");
      while (digit(peek(r))) ++r->pos;
    }
  } else if (c == '#') {
    ++r->pos;
    c = peek(r);
    if (c != 'b' && c != 'x') return fail(r, "expected b or x");
    kind = c == 'b' ? SMT_BINARY : SMT_HEX;
    ++r->pos;
    size_t digits = r->pos;
    const char* valid = kind == SMT_BINARY ? "01" : "0123456789abcdefABCDEF";
    while (peek(r) && peek(r) < 128 && strchr(valid, peek(r))) ++r->pos;
    if (digits == r->pos) return fail(r, "expected bit-vector digits");
  } else {
    kind = c == ':' ? SMT_KEYWORD : SMT_WORD;
    if (kind == SMT_KEYWORD) ++r->pos;
    if (!initial(peek(r))) return fail(r, "invalid symbol start");
    do {
      ++r->pos;
    } while (initial(peek(r)) || digit(peek(r)));
  }
  c = peek(r);
  if (r->pos < r->size && !space(c) && c != '(' && c != ')' && c != ';' && c != '"' && c != '|')
    return fail(r, "missing token separator");
  return (smt_event){kind, start, r->pos - start};
}

smt_event smt_next(smt_reader* r) {
  if (r->error) return fail(r, r->error);
  for (;;) {
    while (space(peek(r))) ++r->pos;
    if (peek(r) != ';') break;
    while (r->pos < r->size && peek(r) != '\r' && peek(r) != '\n')
      if (!scalar(r)) return fail(r, "invalid UTF-8 in comment");
  }
  if (r->pos == r->size) {
    if (r->depth) return fail(r, "unclosed command");
    return (smt_event){SMT_EOF, r->pos, 0};
  }
  unsigned char c = peek(r);
  if (r->need_head) {
    if (!initial(c)) return fail(r, "expected command name");
    smt_event head = atom(r);
    if (head.kind == SMT_WORD) head.kind = SMT_HEAD;
    r->need_head = false;
    return head;
  }
  if (c == '(') {
    r->need_head = r->depth == 0;
    ++r->depth;
    return (smt_event){SMT_OPEN, r->pos++, 1};
  }
  if (!r->depth) return fail(r, "expected command opening parenthesis");
  if (c == ')') {
    --r->depth;
    return (smt_event){r->depth ? SMT_CLOSE : SMT_END_COMMAND, r->pos++, 1};
  }
  return atom(r);
}

smt_proof_kind smt_proof_head(smt_reader* r) {
  if (r->error) return SMT_PROOF_ERROR;
  if (!r->depth) {
    smt_event e = smt_next(r);
    if (e.kind == SMT_EOF) return SMT_PROOF_END;
    if (e.kind == SMT_OPEN) {
      e = smt_next(r);
      if (e.kind == SMT_HEAD) {
        static const char* const heads[] = {"assume", "step", "anchor", "define-fun",
                                            "define-const"};
        static const smt_proof_kind kinds[] = {SMT_PROOF_ASSUME, SMT_PROOF_STEP, SMT_PROOF_ANCHOR,
                                               SMT_PROOF_DEFINE, SMT_PROOF_DEFINE};
        for (size_t i = 0; i < sizeof(heads) / sizeof(*heads); ++i)
          if (e.length == strlen(heads[i]) && !memcmp(r->data + e.offset, heads[i], e.length))
            return kinds[i];
      }
    }
  }
  if (!r->error) fail(r, "expected supported Alethe command");
  return SMT_PROOF_ERROR;
}
