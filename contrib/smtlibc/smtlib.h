#ifndef SMTLIBC_SMTLIB_H
#define SMTLIBC_SMTLIB_H

#include <stdbool.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
  SMT_OPEN,
  SMT_HEAD,
  SMT_CLOSE,
  SMT_END_COMMAND,
  SMT_WORD,
  SMT_QUOTED,
  SMT_KEYWORD,
  SMT_STRING,
  SMT_NUMERAL,
  SMT_DECIMAL,
  SMT_HEX,
  SMT_BINARY,
  SMT_EOF,
  SMT_ERROR
} smt_kind;

typedef struct {
  smt_kind kind;
  size_t offset, length;
} smt_event;

// Private cursor state, exposed for stack allocation. Initialize with smt_read.
typedef struct {
  const char* data;
  size_t size, pos, depth;
  bool need_head;
  const char* error;
} smt_reader;

// Borrow an immutable UTF-8 buffer for the reader's lifetime.
smt_reader smt_read(const char* data, size_t size);

// Pull one lexical or framing event. Spans are byte ranges in the original
// buffer, including delimiters. EOF and errors repeat. On SMT_ERROR, error
// points to a static diagnostic. This layer does not validate command bodies.
smt_event smt_next(smt_reader* reader);

#ifdef __cplusplus
}
#endif
#endif
