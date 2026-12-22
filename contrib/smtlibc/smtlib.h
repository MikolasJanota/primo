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
  SMT_ERROR,
  SMT_RATIONAL
} smt_kind;

typedef struct {
  smt_kind kind;
  size_t offset, length;
} smt_event;

// Private cursor state, exposed for stack allocation. Initialize with smt_read.
typedef struct {
  const char* data;
  size_t size, pos, depth;
  bool need_head, proof_numbers;
  const char* error;
} smt_reader;

// Borrow an immutable UTF-8 buffer for the reader's lifetime.
smt_reader smt_read(const char* data, size_t size);

// Alethe also permits p/q numeric tokens. Ordinary SMT-LIB stays strict.
smt_reader smt_read_alethe(const char* data, size_t size);
typedef enum {
  SMT_PROOF_ERROR,
  SMT_PROOF_END,
  SMT_PROOF_ASSUME,
  SMT_PROOF_STEP,
  SMT_PROOF_ANCHOR,
  SMT_PROOF_DEFINE
} smt_proof_kind;
// Consume the opening parenthesis and head of one supported proof command.
// The proof consumer owns fields, scopes and rule semantics.
smt_proof_kind smt_proof_head(smt_reader* reader);

// Pull one lexical or framing event. Spans are byte ranges in the original
// buffer, including delimiters. EOF and errors repeat. On SMT_ERROR, error
// points to a static diagnostic. This layer does not validate command bodies.
smt_event smt_next(smt_reader* reader);

typedef enum {
  SMT_CMD_ERROR,
  SMT_CMD_EOF,
  SMT_CMD_SET_LOGIC,
  SMT_CMD_SET_INFO,
  SMT_CMD_SET_OPTION,
  SMT_CMD_DECLARE_SORT,
  SMT_CMD_DEFINE_SORT,
  SMT_CMD_DECLARE_CONST,
  SMT_CMD_DECLARE_FUN,
  SMT_CMD_DEFINE_CONST,
  SMT_CMD_DEFINE_FUN,
  SMT_CMD_ASSERT,
  SMT_CMD_CHECK_SAT,
  SMT_CMD_CHECK_SAT_ASSUMING,
  SMT_CMD_PUSH,
  SMT_CMD_POP,
  SMT_CMD_RESET,
  SMT_CMD_RESET_ASSERTIONS,
  SMT_CMD_GET_ASSERTIONS,
  SMT_CMD_GET_ASSIGNMENT,
  SMT_CMD_GET_INFO,
  SMT_CMD_GET_MODEL,
  SMT_CMD_GET_OPTION,
  SMT_CMD_GET_PROOF,
  SMT_CMD_GET_UNSAT_ASSUMPTIONS,
  SMT_CMD_GET_UNSAT_CORE,
  SMT_CMD_GET_VALUE,
  SMT_CMD_ECHO,
  SMT_CMD_EXIT
} smt_command_kind;

typedef struct {
  size_t offset, length;
} smt_span;

typedef struct {
  smt_command_kind kind;
  smt_span source, head;
  size_t count;
  smt_span args[4];
} smt_command;

// Call at a command boundary. Spans refer to the original buffer. On EOF or
// error only kind and source.offset are meaningful. Errors are sticky and
// reader.error is a static diagnostic. Syntax only, no name or sort checking.
smt_command smt_next_command(smt_reader* reader);

// Consume exactly one term within a command. Leaves the next field unread.
// Syntax only. As with commands, errors persist in reader->error.
bool smt_next_term(smt_reader* reader, smt_span* term);

#ifdef __cplusplus
}
#endif
#endif
