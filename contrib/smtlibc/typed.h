#ifndef SMTLIBC_TYPED_H
#define SMTLIBC_TYPED_H

#include "smtlib.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct smt_problem smt_problem;

typedef struct {
  const char* message;
  size_t offset;
} smt_diagnostic;

typedef enum {
  SMT_USER,
  SMT_TRUE,
  SMT_FALSE,
  SMT_NOT,
  SMT_AND,
  SMT_OR,
  SMT_XOR,
  SMT_IMPLIES,
  SMT_EQ,
  SMT_DISTINCT,
  SMT_ITE,
  SMT_PARAMETER,
  SMT_CALL
} smt_operator;

typedef enum { SMT_DECLARATION, SMT_DEFINITION, SMT_LABEL } smt_signature_kind;

// All IDs are zero-based and local to one problem. Sort 0 is Bool.
// Names are source spans without surrounding bars.
typedef struct {
  smt_span name;
  size_t result, arity;
  const size_t* domain;
  smt_signature_kind kind;
  size_t body;             // Root node for definitions and labels.
  size_t first_parameter;  // First of arity consecutive formal node IDs for definitions.
  smt_span source;         // Declaration or definition command, or the enclosing (!) occurrence.
} smt_signature;

typedef struct {
  smt_operator op;
  size_t function;  // Signature ID for SMT_USER and SMT_CALL.
  size_t sort, arity;
  const size_t* children;  // Earlier term IDs in source order.
} smt_node;

typedef struct {
  smt_span source;  // Original assertion body, including any let binders.
  size_t root;
} smt_assertion;

// Each (!) occurrence is recorded separately, in closing order.
typedef struct {
  smt_span source;
  size_t term;
  size_t label;  // Signature ID, or (size_t)-1 if there is no :named attribute.
} smt_annotation;

// Borrow immutable input until smt_problem_free. The result owns all views.
// Returns NULL on failure, with a static message and byte offset if diag is supplied.
// Nonincremental QF_UF only. See docs/implementation/frontend.md for the subset.
smt_problem* smt_parse_uf(const char* data, size_t size, smt_diagnostic* diag);
void smt_problem_free(smt_problem* problem);

// True when the validated input contains both set-logic QF_UF and check-sat.
bool smt_has_complete_query(const smt_problem* problem);
#ifdef SMTLIBC_TEST_PROBES
// Occupied slots visited by term lookups, excluding table growth.
size_t smt_term_probes(const smt_problem* problem);
#endif
size_t smt_sort_count(const smt_problem* problem);
size_t smt_signature_count(const smt_problem* problem);
size_t smt_node_count(const smt_problem* problem);
size_t smt_annotation_count(const smt_problem* problem);
size_t smt_assertion_count(const smt_problem* problem);
// Invalid indices return NULL. Bool has no declaration span and also returns NULL.
const smt_span* smt_sort_name(const smt_problem* problem, size_t id);
const smt_signature* smt_get_signature(const smt_problem* problem, size_t id);
const smt_node* smt_get_node(const smt_problem* problem, size_t id);
const smt_annotation* smt_get_annotation(const smt_problem* problem, size_t id);
const smt_assertion* smt_get_assertion(const smt_problem* problem, size_t id);

// A session borrows both buffers until close. Its graph grows monotonically.
// Only IDs and child arrays survive mutations. Reacquire node/signature views.
// Source spans use the first buffer. Added definitions use the second.
// After any error only diagnosis and close are supported.
typedef struct smt_uf_session smt_uf_session;
smt_uf_session* smt_uf_open(const char* source, size_t size, const char* extra, size_t length,
                            smt_diagnostic* error);
const smt_problem* smt_uf_graph(const smt_uf_session* session);
smt_diagnostic smt_uf_error(const smt_uf_session* session);
void smt_uf_close(smt_uf_session* session);
// Cursor must refer to the extra buffer. Read a term inside a command,
// or a complete nonrecursive definition at a command boundary.
bool smt_uf_read_term(smt_uf_session* session, smt_reader* cursor, size_t* root);
bool smt_uf_define(smt_uf_session* session, smt_reader* cursor);
bool smt_uf_push(smt_uf_session* session);
bool smt_uf_pop(smt_uf_session* session);
// Instantiate calls and labels under lexical formal IDs. Reject open terms.
// The limits bound recursive depth and expanded visits per operation.
bool smt_uf_expand(smt_uf_session* session, size_t term, size_t* root);

// Reapply a declared function or Core head to the same number of checked
// arguments. The caller owns args. Returns a session ID, as for smt_uf_core.
bool smt_uf_rebuild(smt_uf_session* session, size_t original, const size_t* args, size_t arity,
                    size_t* root);

// Construct a checked Core operator over existing term IDs.
bool smt_uf_core(smt_uf_session* session, smt_operator op, const size_t* args, size_t arity,
                 size_t* root);

#ifdef __cplusplus
}
#endif
#endif
