// Measurement adapter for Micromath's public C interfaces, without proof rules.
// See docs/evidence/checker-attribution-20261112.md for the measurement contract.
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <ctime>

#ifdef MM_TRACE_PRODUCER
#include <gmp.h>
extern "C" {
#include "prover/core/record.h"
#include "smt/lia-conflicts.h"
#include "smt/lra-conflicts.h"
}
#endif

namespace {
using Number = std::uint64_t;
unsigned long long printable(Number value) { return static_cast<unsigned long long>(value); }
[[noreturn]] void fail(const char* message) {
  std::fprintf(stderr, "attribution probe: %s\n", message);
  std::exit(91);
}
Number clock_ns(clockid_t kind) {
  timespec value{};
  if (clock_gettime(kind, &value)) fail("clock_gettime failed");
  return static_cast<Number>(value.tv_sec) * 1000000000ULL + static_cast<Number>(value.tv_nsec);
}
std::FILE* trace_file() {
  static std::FILE* file = [] {
    const char* path = std::getenv("MM_TRACE_OUT");
    if (!path) return static_cast<std::FILE*>(nullptr);
    std::FILE* result = std::fopen(path, "wx");
    if (!result) fail("cannot create trace output");
    return result;
  }();
  return file;
}

#ifdef MM_TRACE_PRODUCER
struct Frame {
  const char* phase;
  Number id, parent, start_step, start_cpu, start_wall, child_steps, child_cpu, expression;
  long long conflict, item;
};
Frame frames[256]{};
std::size_t depth = 0;
Number next_id = 0;
#ifdef MM_TRACE_LRA
const LraConflict* lra_base = nullptr;
std::size_t lra_count = 0;
#endif
#ifdef MM_TRACE_LIA
const LiaConflict* lia_base = nullptr;
std::size_t lia_count = 0;
#endif

void enter(const char* phase, long long item, Number expression, bool root = false) {
  if (!trace_file() || (!depth && !root)) return;
  if (depth == 256) fail("scope depth exceeded");
  const long long conflict = root ? item : frames[depth - 1].conflict;
  const Number parent = depth ? frames[depth - 1].id : 0;
  frames[depth++] = {phase,
                     ++next_id,
                     parent,
                     record_proof_input_steps(),
                     clock_ns(CLOCK_PROCESS_CPUTIME_ID),
                     clock_ns(CLOCK_MONOTONIC),
                     0,
                     0,
                     expression,
                     conflict,
                     item};
}
void leave() {
  if (!trace_file() || !depth) return;
  const Number end_cpu = clock_ns(CLOCK_PROCESS_CPUTIME_ID);
  const Number end_wall = clock_ns(CLOCK_MONOTONIC);
  const Number end_step = record_proof_input_steps();
  const Frame frame = frames[--depth];
  if (end_step < frame.start_step || end_cpu < frame.start_cpu ||
      end_step - frame.start_step < frame.child_steps ||
      end_cpu - frame.start_cpu < frame.child_cpu)
    fail("invalid scope accounting");
  const Number steps = end_step - frame.start_step;
  const Number cpu = end_cpu - frame.start_cpu;
  if (depth) {
    frames[depth - 1].child_steps += steps;
    frames[depth - 1].child_cpu += cpu;
  }
  if (std::fprintf(trace_file(), "%llu,%llu,%lld,%lld,%s,%llu,%llu,%llu,%llu,%llu,%llu,%llu\n",
                   printable(frame.id), printable(frame.parent), frame.conflict, frame.item,
                   frame.phase, printable(frame.start_step), printable(end_step), printable(cpu),
                   printable(end_wall - frame.start_wall), printable(steps - frame.child_steps),
                   printable(cpu - frame.child_cpu), printable(frame.expression)) < 0) {
    fail("cannot write scope trace");
  }
}
struct Scope {
  bool active;
  Scope(const char* phase, Number expression) : active(trace_file() && depth) {
    if (active) enter(phase, -1, expression);
  }
  ~Scope() {
    if (active) leave();
  }
};
#endif
}  // namespace

#ifdef MM_TRACE_PRODUCER
extern "C" void mm_trace_enter(const char* phase, std::size_t item) {
  enter(phase, static_cast<long long>(item), 0);
}
extern "C" void mm_trace_leave() { leave(); }
extern "C" {
LraCertificate __real_lra_certificate_read(std::FILE*, const char*);
LiaCertificate __real_lia_certificate_read(DefinitionState*, std::FILE*, const char*);
Theorem __real_lra_prove_conflict(DefinitionState*, LraNormalizer*, const LraConflict*, Symbol*);
Theorem __real_lia_prove_conflict(DefinitionState*, LiaNormalizer*, const LiaConflict*, Symbol*);
Theorem __real_linear_polynomial_expression(LinearNormalizer*, Symbol);
Theorem __real_linear_constant_expression(LinearNormalizer*, Symbol);
Theorem __real_linear_constant(LinearNormalizer*, Symbol, LinearNumber*);
Theorem __real_lia_equal(LiaNormalizer*, Symbol, Symbol);
Theorem __real_rational_expression_positive(RationalCalculator*, Symbol);

#ifdef MM_TRACE_LRA
LraCertificate __wrap_lra_certificate_read(std::FILE* file, const char* path) {
  const auto result = __real_lra_certificate_read(file, path);
  lra_base = result.conflicts;
  lra_count = result.count;
  return result;
}
#endif
#ifdef MM_TRACE_LIA
LiaCertificate __wrap_lia_certificate_read(DefinitionState* state, std::FILE* file,
                                           const char* path) {
  const auto result = __real_lia_certificate_read(state, file, path);
  lia_base = result.conflicts;
  lia_count = result.count;
  return result;
}
#endif
#ifdef MM_TRACE_LRA
Theorem __wrap_lra_prove_conflict(DefinitionState* state, LraNormalizer* normal,
                                  const LraConflict* conflict, Symbol* clause) {
  if (!lra_base || conflict < lra_base || conflict >= lra_base + lra_count)
    fail("unknown real conflict");
  const bool active = trace_file();
  if (active) enter("conflict-lra", conflict - lra_base, 0, true);
  const auto result = __real_lra_prove_conflict(state, normal, conflict, clause);
  if (active) leave();
  return result;
}
#endif
#ifdef MM_TRACE_LIA
Theorem __wrap_lia_prove_conflict(DefinitionState* state, LiaNormalizer* normal,
                                  const LiaConflict* conflict, Symbol* clause) {
  if (!lia_base || conflict < lia_base || conflict >= lia_base + lia_count)
    fail("unknown integer conflict");
  const bool active = trace_file();
  if (active) enter("conflict-lia", conflict - lia_base, 0, true);
  const auto result = __real_lia_prove_conflict(state, normal, conflict, clause);
  if (active) leave();
  return result;
}
#endif
Theorem __wrap_linear_polynomial_expression(LinearNormalizer* normal, Symbol expression) {
  Scope scope("linear-polynomial", expression);
  return __real_linear_polynomial_expression(normal, expression);
}
Theorem __wrap_linear_constant_expression(LinearNormalizer* normal, Symbol expression) {
  Scope scope("linear-cancel", expression);
  return __real_linear_constant_expression(normal, expression);
}
Theorem __wrap_linear_constant(LinearNormalizer* normal, Symbol expression, LinearNumber* number) {
  Scope scope("linear-constant", expression);
  return __real_linear_constant(normal, expression, number);
}
#ifdef MM_TRACE_LIA
Theorem __wrap_lia_equal(LiaNormalizer* normal, Symbol left, Symbol right) {
  Scope scope("integer-equality", right);
  return __real_lia_equal(normal, left, right);
}
#endif
#ifdef MM_TRACE_LRA
Theorem __wrap_rational_expression_positive(RationalCalculator* calc, Symbol expression) {
  Scope scope("rational-sign", expression);
  return __real_rational_expression_positive(calc, expression);
}
#endif
std::uint64_t mm_trace_position = 0;
std::uint64_t mm_trace_next = UINT64_MAX;
void mm_trace_kernel_begin() {}
void mm_trace_kernel_finish() {}
void mm_trace_kernel_boundary() {}
}
#else
extern "C" {
std::uint64_t mm_trace_position = 0;
std::uint64_t mm_trace_next = UINT64_MAX;
}
namespace {
std::FILE* points = nullptr;
Number previous = 0;
bool first_point = true;
void next_point() {
  unsigned long long value;
  const int result = std::fscanf(points, "%llu", &value);
  if (result == EOF) {
    mm_trace_next = UINT64_MAX;
    return;
  }
  if (result != 1 || (!first_point && value <= previous) || value == UINT64_MAX)
    fail("invalid kernel boundary sequence");
  first_point = false;
  previous = value;
  mm_trace_next = value;
}
void write_point() {
  const Number cpu = clock_ns(CLOCK_PROCESS_CPUTIME_ID);
  const Number wall = clock_ns(CLOCK_MONOTONIC);
  if (std::fprintf(trace_file(), "%llu,%llu,%llu\n", printable(mm_trace_position), printable(cpu),
                   printable(wall)) < 0)
    fail("cannot write kernel trace");
}
}  // namespace
extern "C" void mm_trace_kernel_boundary() {
  write_point();
  next_point();
}
extern "C" void mm_trace_kernel_begin() {
  const char* path = std::getenv("MM_TRACE_POINTS");
  if (!path || !trace_file()) fail("kernel tracing needs points and output");
  points = std::fopen(path, "r");
  if (!points) fail("cannot read kernel boundaries");
  next_point();
  if (mm_trace_next != 0) fail("first boundary must be zero");
  mm_trace_kernel_boundary();
}
extern "C" void mm_trace_kernel_finish() {
  if (mm_trace_next != UINT64_MAX || previous != mm_trace_position)
    fail("proof length differs from boundary file");
  if (std::fclose(points) || std::fflush(trace_file())) fail("cannot finish kernel trace");
}
#endif
