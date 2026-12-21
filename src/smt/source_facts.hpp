#pragma once

#include <array>
#include <cstddef>
#include <iosfwd>
#include <optional>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

#include "core/ids.hpp"
#include "util/rational.hpp"

namespace primo::core {
class TermManager;
}

namespace primo::smt {
struct SolvedConstantSubstitutionResult;
struct SolvedRealEquality;

// A query owns a graph. IDs in the prefix are one-based; source assertion
// ordinals are zero-based. Only reachable prefix facts are written.
// Conditional equality lemmas are a separate collection exported after core reduction.
class SourceFacts {
 public:
  explicit SourceFacts(bool native = false) : native_(native) {}
  // See "Conditional equality proofs from preprocessing" in the certificate notes.
  // No implication is an assertion. Consumers must justify every antecedent.
  struct EqualityImplication {
    std::vector<core::TermId> premises;
    core::TermId conclusion;
  };
  void enable_equality_implications() { record_implications_ = true; }
  bool recording_implications() const { return record_implications_; }
  void add_implication(std::vector<core::TermId> premises, core::TermId conclusion);
  const auto& implications() const { return implications_; }
  struct RewriteEquality {
    core::TermId formula;
    std::optional<std::size_t> fact;
  };
  struct AtomRewrite {
    core::TermId from;
    core::TermId to;
    std::vector<RewriteEquality> equalities;
  };
  const auto& atom_rewrites() const { return atom_rewrites_; }
  bool native() const { return native_; }
  struct ConditionalPivot {
    core::TermId variable, definition;
    std::vector<std::pair<core::TermId, util::Rational>> rows;
  };
  const auto& conditional_pivots() const { return conditional_pivots_; }
  void record_domain_clause(const core::TermManager& terms, core::TermId clause);
  const auto& domain_paths() const { return domain_paths_; }
  struct CasePath {
    core::TermId disjunction, branch;
    std::vector<core::TermId> nodes;
  };
  void add_case_path(CasePath path) { case_paths_.push_back(std::move(path)); }
  const auto& case_paths() const { return case_paths_; }
  using BoundSupport = std::vector<std::pair<core::TermId, bool>>;
  void add_bound(core::TermId term, const BoundSupport& support) {
    bounds_.emplace_back(term, support);
  }
  const auto& bounds() const { return bounds_; }
  std::size_t add_source(core::TermId term);
  void add_projection(core::TermId term, std::size_t root, std::string path);
  void record_solved(core::TermManager& terms, const std::vector<core::TermId>& before,
                     const SolvedConstantSubstitutionResult& after,
                     const std::vector<SolvedRealEquality>& witnesses);
  void record_normalization(core::TermId from, core::TermId to);
  void use_unit(core::TermId term, std::size_t clause);
  bool close(core::TermManager& terms);
  void record_bound_conflict(core::TermManager& terms,
                             const std::vector<std::pair<core::TermId, bool>>& support);
  const auto& bound_conflict() const { return bound_conflict_; }
  bool used() const { return !uses_.empty(); }
  bool write(std::ostream& out, const core::TermManager& terms) const;

  enum class Rule { Source, Linear, Substitute, Normalize, Close, Project };
  struct Fact {
    Rule rule;
    core::TermId conclusion;
    std::size_t source_index;
    std::vector<std::size_t> premises;
    std::vector<util::Rational> weights;
  };
  const Fact& fact(std::size_t id) const { return facts_.at(id); }
  // Indexed by assertion occurrence, independently of interleaved projections.
  std::vector<core::TermId> source_roots() const;
  const auto& uses() const { return uses_; }
  const std::string& projection_path(const Fact& fact) const {
    return paths_.at(fact.source_index);
  }

 private:
  std::size_t add(Fact fact);
  bool native_;
  bool record_implications_ = false;
  std::vector<EqualityImplication> implications_;
  std::vector<std::pair<core::TermId, BoundSupport>> bounds_;
  std::vector<std::array<core::TermId, 3>> domain_paths_;
  std::vector<CasePath> case_paths_;
  std::vector<ConditionalPivot> conditional_pivots_;
  std::vector<AtomRewrite> atom_rewrites_;
  std::vector<Fact> facts_;
  std::vector<std::string> paths_;
  std::vector<std::pair<core::TermId, bool>> bound_conflict_;
  std::unordered_map<core::TermId, std::size_t> by_term_;
  std::vector<std::pair<std::size_t, std::size_t>> uses_;
  std::size_t source_count_ = 0;
};
}  // namespace primo::smt
