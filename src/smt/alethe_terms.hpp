#pragma once

#include <compare>
#include <map>
#include <optional>
#include <string>
#include <vector>

#include "core/ids.hpp"
#include "smt/alethe_problem.hpp"
#include "smt/solver_error.hpp"

namespace primo::smt {

// Query-local syntax DAG used to justify clauses. Unlike the solver term
// manager it preserves original operators, operand order and multiplicity.
struct AletheNode {
  std::string op;
  std::vector<int> children;
  bool real;
  auto operator<=>(const AletheNode&) const = default;
};

class AletheTermLimit final : public UnsupportedInput {
 public:
  AletheTermLimit() : UnsupportedInput("Alethe term limit") {}
};

class AletheTerms {
 public:
  explicit AletheTerms(const AletheSource& source);
  int lower(const smtlib::SExpr& root);
  int lower(const core::TermManager& terms, core::TermId root);
  void define(core::TermId auxiliary, int body);
  int intern(std::string op, std::vector<int> children, bool real);
  std::string literal(int id) const;
  int variable(int id) const;
  // Left fold -> equivalent Real product, pending a poly_simp proof.
  const std::map<int, int>& quotients() const { return quotients_; }
  std::optional<util::Rational> number(int id) const;
  std::string definitions(const std::string& proof) const;
  const AletheNode& node(int id) const { return nodes_.at(static_cast<std::size_t>(id)); }
  int size() const { return static_cast<int>(nodes_.size()); }
  const std::string& prefix() const { return prefix_; }
  const std::vector<std::string>& atoms() const { return refs_; }

 private:
  int rational(const util::Rational& value);
  std::map<AletheNode, int> ids_;
  std::vector<AletheNode> nodes_{{"", {}, false}};
  std::vector<std::string> refs_;
  std::vector<int> variables_{0};
  std::map<int, int> quotients_;
  std::map<std::string, bool> names_;
  // Borrowed from the immutable query for the lifetime of this replay.
  std::map<std::string, const smtlib::SExpr*> bodies_;
  std::map<std::string, int> expanded_;
  std::map<core::TermId, int> solver_ids_;
  std::map<int, util::Rational> numbers_;
  std::string prefix_ = "primo!e2e!";
};
}  // namespace primo::smt
