#pragma once

#include <cstddef>
#include <functional>
#include <optional>
#include <utility>
#include <vector>

#include "core/ids.hpp"
#include "smt/alethe_source.hpp"
#include "smt/source_facts.hpp"
#include "util/rational.hpp"

namespace primo::core {
class TermManager;
}

namespace primo::smt {
struct AletheArithmeticLemma {
  std::vector<int> clause;
  std::vector<std::pair<core::TermId, bool>> facts;
  std::vector<util::Rational> weights;
};

// Retained for one invocation after the SAT backend and clausifier are gone.
// TermIds belong to the frontend and remain valid through the consumer call.
struct AletheProblem {
  AletheSource source;
  SourceFacts preprocessing;
  std::optional<std::size_t> closing_fact;
  std::vector<core::TermId> bindings;
  std::vector<std::pair<core::TermId, core::TermId>> definitions;
  std::vector<std::vector<int>> clauses;
  // Same variable numbering as clauses, in theory callback order.
  std::vector<std::vector<int>> uf_conflicts;
  std::vector<AletheArithmeticLemma> lemmas;
  std::size_t reused_witnesses = 0;
  bool prefer_prepared() const { return reused_witnesses > lemmas.size() / 2; }
};

using AletheConsumer = std::function<void(const AletheProblem&, const core::TermManager&)>;

}  // namespace primo::smt
