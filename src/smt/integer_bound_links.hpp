#pragma once

#include <iterator>
#include <map>
#include <utility>

#include "core/ids.hpp"
#include "sat/clause.hpp"
#include "sat/lit.hpp"
#include "util/rational.hpp"

namespace primo::smt {

// Each signed literal represents term <= threshold. See "Binary clauses between
// neighbouring integer bounds" in docs/implementation/arithmetic/lia/branching.md.
using IntegerBoundKey = std::pair<core::TermId, util::Rational>;
struct IntegerBound {
  sat::Lit literal;
  bool eligible = true;
};
using IntegerBounds = std::map<IntegerBoundKey, IntegerBound>;

// Link the immediate neighbours of a newly inserted threshold. During the
// initial ordered pass each pair is visited once, at its right endpoint.
template <class Emit>
void link_integer_bound(const IntegerBounds& bounds, IntegerBounds::const_iterator current,
                        bool initial, Emit emit) {
  if (!current->second.eligible) return;
  const auto link = [&](auto left, auto right) {
    if (left->first.first == right->first.first) {
      emit(sat::Clause{sat::Lit{-left->second.literal.value}, right->second.literal});
    }
  };
  // Only setup can encounter gaps. Each skipped run is crossed at most once.
  auto left = current;
  while (left != bounds.begin()) {
    --left;
    if (left->first.first != current->first.first) break;
    if (left->second.eligible) {
      link(left, current);
      break;
    }
  }
  if (!initial) {
    const auto next = std::next(current);
    if (next != bounds.end() && next->second.eligible) link(current, next);
  }
}

}  // namespace primo::smt
