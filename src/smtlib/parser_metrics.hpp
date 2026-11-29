#pragma once

#include <cstddef>

#ifndef PRIMO_PARSER_METRICS
#define PRIMO_PARSER_METRICS 0
#endif

#if PRIMO_PARSER_METRICS
#include <algorithm>
#endif

namespace primo::smtlib {

// Original measurement contract in docs/papers/blazing-smtlib.md. Payload-byte
// counts describe explicit copies, not allocator-internal capacity growth.
struct ParserMetrics {
  std::size_t tokens = 0;
  std::size_t symbol_classifications = 0;
  std::size_t copied_bytes = 0;
  std::size_t syntax_nodes = 0;
  std::size_t syntax_copy_nodes = 0;
  std::size_t batches = 0;
  std::size_t borrowed_tokens = 0;
  std::size_t fallback_tokens = 0;
  std::size_t max_nesting = 0;
  std::size_t handler_atoms = 0;
  std::size_t handler_omitted_id_slots = 0;
  std::size_t direct_applications = 0;
  std::size_t parallel_let_scopes = 0;
  std::size_t opaque_terms = 0;
  std::size_t prepared_root_commits = 0;
  std::size_t stale_prepared_rejections = 0;
};
using ParserMetricField = std::size_t ParserMetrics::*;

#if PRIMO_PARSER_METRICS
namespace detail {
inline thread_local ParserMetrics* active_parser_metrics = nullptr;
}  // namespace detail
#endif

inline void count_parser_metric(ParserMetricField field, std::size_t amount = 1) {
#if PRIMO_PARSER_METRICS
  if (detail::active_parser_metrics != nullptr) detail::active_parser_metrics->*field += amount;
#else
  (void)field;
  (void)amount;
#endif
}

inline void max_parser_metric(ParserMetricField field, std::size_t value) {
#if PRIMO_PARSER_METRICS
  if (detail::active_parser_metrics != nullptr)
    detail::active_parser_metrics->*field = std::max(detail::active_parser_metrics->*field, value);
#else
  (void)field;
  (void)value;
#endif
}

// The caller owns the counter object. A nested scope restores the previous
// sink; no parser/session retains its address after the scope ends.
class ParserMetricsScope {
 public:
  explicit ParserMetricsScope(ParserMetrics& metrics) {
#if PRIMO_PARSER_METRICS
    previous_ = detail::active_parser_metrics;
    detail::active_parser_metrics = &metrics;
#else
    (void)metrics;
#endif
  }
  ~ParserMetricsScope() {
#if PRIMO_PARSER_METRICS
    detail::active_parser_metrics = previous_;
#endif
  }
  ParserMetricsScope(const ParserMetricsScope&) = delete;
  ParserMetricsScope& operator=(const ParserMetricsScope&) = delete;

 private:
#if PRIMO_PARSER_METRICS
  ParserMetrics* previous_ = nullptr;
#endif
};

}  // namespace primo::smtlib
