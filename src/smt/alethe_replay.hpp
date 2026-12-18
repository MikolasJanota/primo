#pragma once

#include <cstddef>
#include <functional>
#include <string>
#include <vector>

#include "smt/alethe_lrat.hpp"
#include "smt/alethe_problem.hpp"

namespace primo::smt {
// Within one prepared replay, local obligations share their first common clauses.
// Zero requests a fresh DIMACS body.
using AletheSolve = std::function<AletheLratSlice(const std::vector<std::vector<int>>&, std::size_t,
                                                  std::size_t common)>;

struct AletheReplayCounts {
  std::size_t local_sessions = 0;
  std::size_t loaded_clauses = 0;
  std::size_t local_queries = 0;
  std::size_t sliced_source_assertions = 0;
  std::size_t omitted_source_assertions = 0;
  std::size_t rendered_lemmas = 0;
  std::size_t justified_prepared_clauses = 0;
};

// Each result is a candidate. The caller checks it against the input snapshot.
std::string construct_alethe(const AletheProblem& problem, const core::TermManager& manager,
                             const AletheSolve& solve, bool prepared,
                             AletheReplayCounts* counts = nullptr, bool incremental = false);
}  // namespace primo::smt
